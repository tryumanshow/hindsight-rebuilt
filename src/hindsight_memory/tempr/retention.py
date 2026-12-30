"""The retain pipeline: extract, embed, resolve, link and store (§6.1, Eq. 31)."""

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

from hindsight_memory.core.checks import checked, require_unit_interval
from hindsight_memory.core.config import ENTITY_MATCH_THRESHOLD, UNRATED_OPINION_CONFIDENCE, WRITE_ATTEMPTS
from hindsight_memory.core.contracts import Embedder
from hindsight_memory.core.errors import InvalidArgumentError, RevisionConflictError, StoreError
from hindsight_memory.core.records import Entity, Fact, Link, Network
from hindsight_memory.graph.entity_resolution import KnownEntity, Mention, resolve_mention
from hindsight_memory.graph.links import causal_link
from hindsight_memory.store.contract import MemoryStore, OpinionRevision, ProfileRevision, SearchScope
from hindsight_memory.tempr.extraction import NarrativeFact, embedding_text

__all__ = ["FactRecorder", "PreparedFacts", "see_again"]


_REPEATS_READ: Final = 10  # [prod] the same words have nearly the same vector, so a repeat is among the nearest


@checked
@dataclass(frozen=True, slots=True)
class PreparedFacts:
    """Facts with their vectors, entities and causal links, ready to be stored."""

    facts: tuple[Fact, ...]
    entities: tuple[Entity, ...] = ()
    links: tuple[Link, ...] = ()
    transcript: str = ""  # the conversation they were taken from, when the bank is to keep it


@checked
class FactRecorder:
    """Gives narrative facts their vectors, entities and links, and stores them."""

    def __init__(
        self,
        store: MemoryStore,
        embedder: Embedder,
        entity_match_threshold: float = ENTITY_MATCH_THRESHOLD,
    ) -> None:
        """Create a recorder.

        Args:
            store: Where the facts go.
            embedder: Embeds the facts.
            entity_match_threshold: How alike a mention and a known entity must be, from 0 to 1.

        Raises:
            InvalidArgumentError: The threshold is outside [0, 1].

        """
        require_unit_interval("entity_match_threshold", entity_match_threshold)
        self._store = store
        self._embedder = embedder
        self._entity_match_threshold = entity_match_threshold

    def record_facts(self, bank_id: str, narrative_facts: Sequence[NarrativeFact], context: str = "") -> list[Fact]:
        """Store facts all or nothing.

        Args:
            bank_id: The bank.
            narrative_facts: The facts of one conversation.
            context: Where they come from, kept with each fact.

        Returns:
            The stored facts, in the same order.

        Raises:
            InvalidArgumentError: A cause is not the position of one of the facts.
            BankNotFoundError: There is no such bank.

        """
        return self.store_facts(bank_id, self.prepare_facts(bank_id, narrative_facts, context))

    def record_opinion(self, bank_id: str, opinion: NarrativeFact, confidence: float, context: str = "") -> Fact:
        """Store one opinion with how strongly it is held.

        Args:
            bank_id: The bank.
            opinion: The opinion.
            confidence: From 0 to 1.
            context: What it was formed about.

        Returns:
            The stored opinion.

        Raises:
            InvalidArgumentError: The confidence is outside [0, 1].
            BankNotFoundError: There is no such bank.

        """
        (stored,) = self.record_opinions(bank_id, [(opinion, confidence)], context)
        return stored

    def record_opinions(
        self, bank_id: str, opinions: Sequence[tuple[NarrativeFact, float]], context: str = ""
    ) -> list[Fact]:
        """Store opinions all or nothing. One that is already held in the same words is renewed, not held twice.

        A renewed opinion keeps the confidence that evidence has given it since (Eq. 26).

        Args:
            bank_id: The bank.
            opinions: The opinions, each with its confidence from 0 to 1.
            context: What they were formed about.

        Returns:
            The opinions as they are now stored, in the same order, each once.

        Raises:
            InvalidArgumentError: A confidence is outside [0, 1].
            BankNotFoundError: There is no such bank.
            StoreError: The opinions kept changing meanwhile.

        """
        for _, confidence in opinions:
            require_unit_interval("confidence", confidence)
        opinions = self._drop_repeats(opinions)
        known = self._store.list_entities(bank_id)
        narratives = [
            replace(each, network=Network.OPINION, mentions=_add_known_names(each, known)) for each, _ in opinions
        ]
        prepared = self.prepare_facts(bank_id, narratives, context, [confidence for _, confidence in opinions])
        for _ in range(WRITE_ATTEMPTS):
            renewed = self._renew_repeats(bank_id, prepared.facts)
            new = tuple(fact for fact in prepared.facts if fact.fact_id not in renewed)
            try:
                stored = self.store_facts(bank_id, replace(prepared, facts=new), list(renewed.values()))
            except RevisionConflictError:
                continue
            now = {fact.fact_id: fact for fact in stored} | {key: each.after for key, each in renewed.items()}
            return [now[fact.fact_id] for fact in prepared.facts]
        raise StoreError(f"the opinions of bank {bank_id} kept changing while new ones were being stored")

    def prepare_facts(
        self,
        bank_id: str,
        narratives: Sequence[NarrativeFact],
        context: str = "",
        confidences: Sequence[float] | None = None,
    ) -> PreparedFacts:
        """Embed facts and find their entities and links, without storing anything.

        Args:
            bank_id: The bank.
            narratives: The facts.
            context: Where they come from, kept with each fact.
            confidences: How strongly each is held, when they are opinions formed in an answer.

        Returns:
            What `store_facts` takes.

        Raises:
            InvalidArgumentError: A cause is not the position of one of the facts, or there is not one confidence each.
            BankNotFoundError: There is no such bank.

        """
        if confidences is not None and len(confidences) != len(narratives):
            raise InvalidArgumentError(f"confidences must have {len(narratives)} numbers, one per fact")
        if any(not 0 <= target < len(narratives) for narrative in narratives for target, _ in narrative.causes):
            raise InvalidArgumentError(f"causes must be positions among the {len(narratives)} facts")
        known = {each.entity.entity_id: each for each in self._store.list_entities(bank_id)}
        if not narratives:
            return PreparedFacts(())
        vectors = self._embedder.embed_texts([embedding_text(narrative) for narrative in narratives])
        entities: dict[str, Entity] = {}
        batch_id = str(uuid.uuid4())
        facts = []
        for position, (narrative, vector) in enumerate(zip(narratives, vectors, strict=True)):
            seen = [self._place(mention, known) for mention in narrative.mentions]
            entities |= {entity.entity_id: entity for entity in seen}
            facts.append(
                Fact(
                    fact_id=str(uuid.uuid4()),
                    text=narrative.text,
                    embedding=vector,
                    network=narrative.network,
                    mentioned_at=narrative.mentioned_at,
                    occurred=narrative.occurred,
                    confidence=confidences[position] if confidences is not None else self._first_confidence(narrative),
                    context=context,
                    entity_ids=tuple(dict.fromkeys(entity.entity_id for entity in seen)),
                    batch_id=batch_id,
                )
            )
        links = [
            causal_link(fact.fact_id, facts[target].fact_id, relation, strength)
            for fact, narrative in zip(facts, narratives, strict=True)
            for (target, relation), strength in zip(narrative.causes, self._weigh_causes(narrative), strict=True)
        ]
        return PreparedFacts(tuple(facts), tuple(entities.values()), tuple(links))

    def store_facts(
        self, bank_id: str, prepared: PreparedFacts, revisions: Sequence[OpinionRevision | ProfileRevision] = ()
    ) -> list[Fact]:
        """Store prepared facts together with what they change in the bank, all or nothing.

        Args:
            bank_id: The bank.
            prepared: What `prepare_facts` returned.
            revisions: Opinions that the facts change, and perhaps the profile.

        Returns:
            The stored facts, in the same order.

        Raises:
            BankNotFoundError: There is no such bank.
            RevisionConflictError: Somebody else changed an opinion or the profile first. Nothing is stored then.

        """
        if not prepared.facts and not revisions:
            return []
        entities = prepared.entities if prepared.facts else ()
        used_ids = self._store.add_facts(
            bank_id, prepared.facts, entities, prepared.links, revisions, prepared.transcript
        )
        return [
            replace(fact, entity_ids=tuple(dict.fromkeys(used_ids[entity_id] for entity_id in fact.entity_ids)))
            for fact in prepared.facts
        ]

    def _drop_repeats(self, opinions: Sequence[tuple[NarrativeFact, float]]) -> Sequence[tuple[NarrativeFact, float]]:
        """Keep the first of the opinions in the same words."""
        return list({each.text.casefold(): (each, score) for each, score in reversed(opinions)}.values())[::-1]

    def _weigh_causes(self, narrative: NarrativeFact) -> Sequence[float]:
        """Give every causal link its weight, 1.0 in the paper."""
        return [1.0] * len(narrative.causes)

    def _renew_repeats(self, bank_id: str, opinions: Sequence[Fact]) -> dict[str, OpinionRevision]:
        """Find the opinions that the bank already holds in the same words."""
        scope = SearchScope(bank_id, Network.OPINION)
        renewed = {}
        for opinion in opinions:
            for ranked in self._store.search_by_similarity(scope, opinion.embedding, limit=_REPEATS_READ):
                held = ranked.fact
                if held.text.casefold() == opinion.text.casefold():
                    after = replace(held, mentioned_at=opinion.mentioned_at)
                    if held.occurred is None:  # then its vector carries the day it was mentioned
                        after = replace(after, embedding=opinion.embedding)
                    renewed[opinion.fact_id] = OpinionRevision(held, after)
                    break
        return renewed

    def _first_confidence(self, narrative: NarrativeFact) -> float | None:
        """Give an opinion that was found in a conversation a confidence to start from."""
        return UNRATED_OPINION_CONFIDENCE if narrative.network is Network.OPINION else None

    def _place(self, mention: Mention, known: dict[str, KnownEntity]) -> Entity:
        """Find the entity of a mention, or make a new one. Later mentions of the same write see both."""
        found = resolve_mention(mention, known.values(), self._entity_match_threshold)
        entity = see_again(found, mention)
        before = known[entity.entity_id].companions if found else frozenset()
        known[entity.entity_id] = KnownEntity(entity, before | mention.companions)
        return entity


@checked
def see_again(found: Entity | None, mention: Mention) -> Entity:
    """Note when an entity was seen last, or make a new one of the mention.

    Args:
        found: The entity of the mention, None when it is new.
        mention: The mention.

    Returns:
        The entity as it is after the mention.

    """
    entity = found or Entity(str(uuid.uuid4()), mention.name, mention.entity_type, mention.seen_at)
    return replace(entity, last_seen=max(entity.last_seen, mention.seen_at))


def _add_known_names(opinion: NarrativeFact, known: Sequence[KnownEntity]) -> tuple[Mention, ...]:
    """Add the entities of the bank that an opinion names as whole words to those it came with."""
    given = {mention.name.casefold() for mention in opinion.mentions}
    named = [
        each.entity
        for each in known
        if each.entity.name.casefold() not in given
        # "US" is not "us"
        and re.search(
            rf"(?<!\w){re.escape(each.entity.name)}(?!\w)",
            opinion.text,
            re.NOFLAG if each.entity.name.isupper() else re.IGNORECASE,
        )
    ]
    return (*opinion.mentions, *(Mention(each.name, each.entity_type, opinion.mentioned_at) for each in named))
