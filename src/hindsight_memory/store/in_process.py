"""Keeps banks in memory. Exact, for tests and small banks."""

import threading
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.config import OBSERVATION_LEASE_SECONDS, GraphSettings
from hindsight_memory.core.errors import BankNotFoundError, InvalidArgumentError, RevisionConflictError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import DateRange, Embedding, Entity, Fact, Link, Network, RankedFact
from hindsight_memory.graph.entity_resolution import KnownEntity
from hindsight_memory.ranking.channels import rank_by_keywords, rank_by_period, rank_by_similarity
from hindsight_memory.store.contract import (
    OBSERVED_NETWORKS,
    BankCopy,
    OpinionRevision,
    ProfileRevision,
    SearchScope,
    StaleEntity,
)
from hindsight_memory.store.link_rules import LinkRules

__all__ = ["InProcessMemoryStore"]


@dataclass(slots=True)
class _Freshness:
    """Whether an entity's observations are up to date. Every fact that mentions it counts one up."""

    mentions: int = 0
    observed: int = 0
    claimed: int = 0
    leased_until: float = 0.0

    def can_be_claimed(self, now: float) -> bool:
        """Tell whether the observations are out of date and no worker is on it."""
        return self.mentions > self.observed and (self.mentions > self.claimed or self.leased_until <= now)

    def claim(self, now: float) -> None:
        """Start a lease that covers the mentions so far."""
        self.claimed = self.mentions
        self.leased_until = now + OBSERVATION_LEASE_SECONDS


@dataclass(slots=True)
class _Bank:
    """The contents of one bank."""

    profile: BankProfile
    facts: dict[str, Fact] = field(default_factory=dict)
    entities: dict[str, Entity] = field(default_factory=dict)
    entity_ids: dict[str, str] = field(default_factory=dict)
    causal: defaultdict[str, list[Link]] = field(default_factory=lambda: defaultdict(list))
    freshness: defaultdict[str, _Freshness] = field(default_factory=lambda: defaultdict(_Freshness))
    transcripts: dict[str, str] = field(default_factory=dict)

    def check_new_facts(self, facts: Sequence[Fact], entities: Sequence[Entity], links: Sequence[Link]) -> None:
        """Refuse a write that could only be done in part."""
        ids = Counter(fact.fact_id for fact in facts)
        if len(ids) < len(facts) or ids.keys() & self.facts.keys():
            raise InvalidArgumentError("facts must have ids that are not in the bank yet")
        shapes = {fact.embedding.shape for fact in facts}
        shapes |= {fact.embedding.shape for fact in list(self.facts.values())[:1]}
        if len(shapes) > 1:
            raise InvalidArgumentError(f"facts must have embeddings of one size, not {sorted(shapes)}")
        known_entities = self.entities.keys() | {entity.entity_id for entity in entities}
        if any(not known_entities >= set(fact.entity_ids) for fact in facts):
            raise InvalidArgumentError("facts must only mention entities that are given or already stored")
        known_facts = self.facts.keys() | ids.keys()
        if any(not known_facts >= {link.source_id, link.target_id} for link in links):
            raise InvalidArgumentError("links must connect facts that are given or already stored")

    def merge_entity(self, entity: Entity) -> str:
        """Store an entity, or note that a known one of the same name was seen again."""
        entity_id = self.entity_ids.setdefault(entity.name.casefold(), entity.entity_id)
        known = self.entities.get(entity_id, entity)
        self.entities[entity_id] = replace(known, last_seen=max(known.last_seen, entity.last_seen))
        return entity_id

    def mark_mentioned(self, facts: Iterable[Fact]) -> set[str]:
        """Make the entities of world and experience facts stale. Observations summarize only those."""
        mentioned = Counter(
            entity_id for fact in facts if fact.network in OBSERVED_NETWORKS for entity_id in fact.entity_ids
        )
        for entity_id, count in mentioned.items():
            self.freshness[entity_id].mentions += count
        return set(mentioned)

    def list_unread(self, entity_id: str) -> tuple[str, ...]:
        """List the facts about a stale entity that came after its last summary, in the order they were stored."""
        about = [
            fact.fact_id
            for fact in self.facts.values()
            if fact.network in OBSERVED_NETWORKS and entity_id in fact.entity_ids
        ]
        freshness = self.freshness[entity_id]
        return tuple(about[freshness.observed - freshness.mentions :])

    def is_current(self, revision: OpinionRevision | ProfileRevision) -> bool:
        """Tell whether what a revision starts from is still there."""
        before = revision.before
        if isinstance(before, BankProfile):
            return self.profile == before
        stored = self.facts.get(before.fact_id)
        return stored is not None and (stored.text, stored.confidence) == (before.text, before.confidence)

    def revise(self, revision: OpinionRevision | ProfileRevision) -> None:
        """Replace the profile, or an opinion but not how often it was read."""
        if isinstance(revision, ProfileRevision):
            self.profile = revision.after
            return
        fact_id = revision.before.fact_id
        self.facts[fact_id] = _freeze(replace(revision.after, access_count=self.facts[fact_id].access_count))

    def list_observations(self, entity_ids: Iterable[str]) -> list[str]:
        """List the ids of the observations about any of the entities."""
        wanted = frozenset(entity_ids)
        return [
            fact.fact_id
            for fact in self.facts.values()
            if fact.network is Network.OBSERVATION and wanted.intersection(fact.entity_ids)
        ]

    def remove_facts(self, fact_ids: Iterable[str]) -> None:
        """Drop facts and every causal link that touches them."""
        gone = frozenset(fact_ids)
        self.facts = {fact_id: fact for fact_id, fact in self.facts.items() if fact_id not in gone}
        for source_id in list(self.causal):
            kept = [link for link in self.causal[source_id] if not gone & {source_id, link.target_id}]
            if kept:
                self.causal[source_id] = kept
            else:
                del self.causal[source_id]


@checked
class InProcessMemoryStore:
    """A store that lives and dies with the process. Safe to share between threads."""

    def __init__(self, graph: GraphSettings | None = None) -> None:
        """Create an empty store.

        Args:
            graph: How temporal and semantic links are weighted.

        """
        self._rules = self._make_rules(graph or GraphSettings())
        self._banks: dict[str, _Bank] = {}
        self._lock = threading.RLock()

    def save_profile(self, bank_id: str, profile: BankProfile, expected: BankProfile | None = None) -> bool:
        """Create the bank or replace its profile.

        Args:
            bank_id: The bank.
            profile: The new profile.
            expected: Replace only a profile that still equals this one.

        Returns:
            False when the stored profile is not the expected one. Nothing is written then.

        """
        with self._lock:
            bank = self._banks.get(bank_id)
            if expected is not None and (bank is None or bank.profile != expected):
                return False
            if bank:
                bank.profile = profile
            else:
                self._banks[bank_id] = _Bank(profile)
            return True

    def create_bank(self, bank_id: str, copy: BankCopy) -> bool:
        """Create a bank with everything in it, in one step.

        Args:
            bank_id: The name of the new bank.
            copy: What it holds.

        Returns:
            False when there already is such a bank. Nothing is written then.

        """
        with self._lock:
            if bank_id in self._banks:
                return False
            bank = _Bank(copy.profile)
            bank.check_new_facts(copy.facts, copy.entities, copy.causal_links)
            for entity in copy.entities:
                bank.merge_entity(entity)
            bank.facts = {fact.fact_id: _freeze(fact) for fact in copy.facts}
            for link in copy.causal_links:
                bank.causal[link.source_id].append(link)
            bank.mark_mentioned(copy.facts)
            for entity_id, freshness in bank.freshness.items():
                freshness.observed = 0 if entity_id in copy.stale_entity_ids else freshness.mentions
            for entity_id in copy.stale_entity_ids - bank.freshness.keys():  # its last fact is gone, its summary is not
                bank.freshness[entity_id].mentions = 1
            bank.transcripts = dict(copy.transcripts)
            self._banks[bank_id] = bank
            return True

    def get_profile(self, bank_id: str) -> BankProfile:
        """Read a profile.

        Args:
            bank_id: The bank.

        Returns:
            The profile.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        with self._lock:
            return self._get_bank(bank_id).profile

    def add_facts(
        self,
        bank_id: str,
        facts: Sequence[Fact],
        entities: Sequence[Entity],
        links: Sequence[Link],
        revisions: Sequence[OpinionRevision | ProfileRevision] = (),
        transcript: str = "",
    ) -> dict[str, str]:
        """Store facts with their entities, causal links and what they change in the bank, all or nothing.

        Mentioned entities become stale.

        Args:
            bank_id: The bank.
            facts: The facts.
            entities: Entities the facts mention, new or seen again.
            links: The causal links. The other kinds follow from the facts.
            revisions: Opinions that the facts change, and perhaps the profile.
            transcript: The conversation the facts were taken from, kept under their batch id. Not kept when empty.

        Returns:
            The entity id actually used for each given one: another process may have created the name first.

        Raises:
            BankNotFoundError: There is no such bank.
            RevisionConflictError: Somebody else changed an opinion or the profile first. Nothing is written then.

        """
        with self._lock:
            bank = self._get_bank(bank_id)
            bank.check_new_facts(facts, entities, links)
            if not all(bank.is_current(revision) for revision in revisions):
                raise RevisionConflictError("the bank was changed while a revision was worked out")
            for revision in revisions:
                bank.revise(revision)
            used_ids = {entity.entity_id: bank.merge_entity(entity) for entity in entities}
            for fact in facts:
                entity_ids = tuple(dict.fromkeys(used_ids.get(entity_id, entity_id) for entity_id in fact.entity_ids))
                bank.facts[fact.fact_id] = _freeze(replace(fact, entity_ids=entity_ids))
            bank.mark_mentioned(bank.facts[fact.fact_id] for fact in facts)
            for link in links:
                bank.causal[link.source_id].append(link)
            if transcript:
                bank.transcripts |= {fact.batch_id: transcript for fact in facts}
            return used_ids

    def replace_observations(
        self, bank_id: str, entity_id: str, observations: Sequence[Fact], claimed: int | None = None
    ) -> bool:
        """Swap an entity's observations for new ones in one step. It stays stale if it was mentioned meanwhile.

        Args:
            bank_id: The bank.
            entity_id: The entity.
            observations: The new observations.
            claimed: The `mentions` of the claim they were made for. Without it the entity stays as stale as it was.

        Returns:
            False when somebody else has observed as much since the claim. Nothing is written then.

        Raises:
            InvalidArgumentError: `claimed` is below 1.

        """
        if claimed is not None:
            require_positive("claimed", claimed)
        with self._lock:
            bank = self._get_bank(bank_id)
            freshness = bank.freshness[entity_id]
            if claimed is not None:
                if claimed <= freshness.observed:
                    return False
                freshness.observed = claimed
            bank.remove_facts(bank.list_observations([entity_id]))
            bank.facts |= {fact.fact_id: _freeze(fact) for fact in observations}
            return True

    def revise_opinion(self, bank_id: str, before: Fact, after: Fact) -> bool:
        """Replace an opinion only if nobody changed it since it was read.

        Args:
            bank_id: The bank.
            before: The opinion as it was read.
            after: The same opinion with a new confidence, and perhaps a new text.

        Returns:
            False when the stored opinion is no longer `before`. Nothing is written then.

        """
        with self._lock:
            bank = self._get_bank(bank_id)
            revision = OpinionRevision(before, after)
            is_current = bank.is_current(revision)
            if is_current:
                bank.revise(revision)
            return is_current

    def count_access(self, bank_id: str, fact_ids: Sequence[str]) -> None:
        """Add one to the access count of facts that a recall returned.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        """
        with self._lock:
            facts = self._get_bank(bank_id).facts
            for fact_id in set(fact_ids) & facts.keys():
                facts[fact_id] = replace(facts[fact_id], access_count=facts[fact_id].access_count + 1)

    def delete_facts(self, bank_id: str, fact_ids: Sequence[str]) -> int:
        """Forget facts, their links, the observations made from them and the conversations they were taken from.

        Entities they mentioned become stale.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        Returns:
            How many facts existed.

        """
        with self._lock:
            bank = self._get_bank(bank_id)
            known = [bank.facts[fact_id] for fact_id in dict.fromkeys(fact_ids) if fact_id in bank.facts]
            changed = bank.mark_mentioned(known)
            for entity_id in changed:  # whoever is summarizing it now has read what is gone
                bank.freshness[entity_id].observed = bank.freshness[entity_id].mentions - 1
            bank.remove_facts([*(fact.fact_id for fact in known), *bank.list_observations(changed)])
            for fact in known:
                bank.transcripts.pop(fact.batch_id, None)
            return len(known)

    def delete_bank(self, bank_id: str) -> bool:
        """Forget a bank and everything in it.

        Args:
            bank_id: The bank.

        Returns:
            Whether it existed.

        """
        with self._lock:
            return self._banks.pop(bank_id, None) is not None

    def claim_stale_entities(self, bank_id: str, limit: int) -> list[StaleEntity]:
        """Lease entities whose observations are out of date, until they are mentioned again or the lease ends.

        Args:
            bank_id: The bank.
            limit: The most entities to take.

        Returns:
            The leased entities. They stay stale until their observations are replaced, so a crash loses nothing.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        with self._lock:
            bank = self._get_bank(bank_id)
            now = time.monotonic()
            free = [entity_id for entity_id, freshness in bank.freshness.items() if freshness.can_be_claimed(now)][
                :limit
            ]
            for entity_id in free:
                bank.freshness[entity_id].claim(now)
            return [
                StaleEntity(bank.entities[entity_id], bank.freshness[entity_id].mentions, bank.list_unread(entity_id))
                for entity_id in free
            ]

    def release_stale_entity(self, bank_id: str, entity_id: str, claimed: int) -> None:
        """End a lease early, because the refresh failed. Without this nobody could take the entity until it ends.

        Args:
            bank_id: The bank.
            entity_id: The entity.
            claimed: The `mentions` of the claim. A newer claim keeps its lease.

        Raises:
            InvalidArgumentError: `claimed` is below 1.

        """
        require_positive("claimed", claimed)
        with self._lock:
            freshness = self._get_bank(bank_id).freshness.get(entity_id)
            if freshness is not None and freshness.claimed == claimed:
                freshness.leased_until = 0.0

    def search_by_similarity(self, scope: SearchScope, embedding: Embedding, limit: int) -> list[RankedFact]:
        """Find the facts most similar to a vector.

        Args:
            scope: Where to look.
            embedding: The vector.
            limit: The most facts to return.

        Returns:
            The best facts with their cosine similarity.

        """
        return rank_by_similarity(embedding, self._list_scope(scope), limit)

    def search_by_keywords(self, scope: SearchScope, query: str, limit: int) -> list[RankedFact]:
        """Find the facts that share words with a query.

        Args:
            scope: Where to look.
            query: The query.
            limit: The most facts to return.

        Returns:
            The best facts with their BM25 score.

        """
        return rank_by_keywords(query, self._list_scope(scope), limit)

    def search_by_period(self, scope: SearchScope, period: DateRange, limit: int) -> list[RankedFact]:
        """Find the facts that happened in a period.

        Args:
            scope: Where to look.
            period: The period.
            limit: The most facts to return.

        Returns:
            The overlapping facts with their temporal score.

        """
        return rank_by_period(self._list_scope(scope), period, limit)

    def list_links(self, scope: SearchScope, fact_ids: Sequence[str], limit: int) -> list[Link]:
        """List the links of all four kinds that leave the given facts.

        Args:
            scope: Where the other end of a link must be.
            fact_ids: The facts to start from.
            limit: The most linked facts for each given one, those that carry the most activation first.

        Returns:
            Every link to those facts.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        with self._lock:
            bank = self._get_bank(scope.bank_id)
            others = [bank.facts[fact_id] for fact_id in sorted(bank.facts)]
            causal = {fact_id: tuple(bank.causal[fact_id]) for fact_id in fact_ids if fact_id in bank.causal}
            sources = [bank.facts[fact_id] for fact_id in dict.fromkeys(fact_ids) if fact_id in bank.facts]
        targets = self._list_link_targets(scope, others)
        return [
            link
            for source in sources
            for link in self._rules.strongest_links(
                source, targets, causal.get(source.fact_id, ()), limit, lambda fact: self._is_in_scope(scope, fact)
            )
        ]

    def list_transcripts(self, bank_id: str, batch_ids: Sequence[str]) -> dict[str, str]:
        """Read the conversations that were kept with their facts.

        Args:
            bank_id: The bank.
            batch_ids: The batch ids of the facts.

        Returns:
            The conversations that were kept, by batch id.

        """
        with self._lock:
            kept = self._get_bank(bank_id).transcripts
            return {batch_id: kept[batch_id] for batch_id in batch_ids if batch_id in kept}

    def list_causal_links(self, bank_id: str, fact_ids: Sequence[str]) -> list[Link]:
        """Read the stored causal links that leave the given facts.

        Args:
            bank_id: The bank.
            fact_ids: The facts to start from.

        Returns:
            Every causal link of those facts.

        """
        with self._lock:
            causal = self._get_bank(bank_id).causal
            return [link for fact_id in dict.fromkeys(fact_ids) if fact_id in causal for link in causal[fact_id]]

    def list_facts(self, bank_id: str, fact_ids: Sequence[str]) -> list[Fact]:
        """Read facts by id.

        Args:
            bank_id: The bank.
            fact_ids: The ids.

        Returns:
            The facts that exist, in the order of the ids.

        """
        with self._lock:
            facts = self._get_bank(bank_id).facts
            return [facts[fact_id] for fact_id in fact_ids if fact_id in facts]

    def list_facts_about(
        self, bank_id: str, entity_ids: Sequence[str], networks: Sequence[Network], limit: int | None = None
    ) -> list[Fact]:
        """Read the facts that mention one of the entities.

        Args:
            bank_id: The bank.
            entity_ids: The entities.
            networks: The networks to read from.
            limit: Read only this many, those stored last. All of them when left out.

        Returns:
            The facts, oldest first.

        """
        if limit is not None:
            require_positive("limit", limit)
        wanted = frozenset(entity_ids)
        with self._lock:
            facts = self._get_bank(bank_id).facts.values()
            about = [fact for fact in facts if fact.network in networks and wanted.intersection(fact.entity_ids)]
        newest = about if limit is None else about[-limit:]
        return sorted(newest, key=lambda fact: (fact.mentioned_at, fact.fact_id))

    def list_entities(self, bank_id: str) -> list[KnownEntity]:
        """Read the bank's entities with the names they appear beside.

        Args:
            bank_id: The bank.

        Returns:
            Every canonical entity.

        """
        with self._lock:
            bank = self._get_bank(bank_id)
            companions: defaultdict[str, set[str]] = defaultdict(set)
            for fact in bank.facts.values():
                for entity_id in fact.entity_ids:
                    companions[entity_id].update(
                        bank.entities[other].name for other in fact.entity_ids if other != entity_id
                    )
            return [KnownEntity(entity, frozenset(companions[entity.entity_id])) for entity in bank.entities.values()]

    def list_page(self, bank_id: str, after_id: str, limit: int) -> list[Fact]:
        """Read a bank page by page.

        Args:
            bank_id: The bank.
            after_id: The last id of the page before, empty for the first page.
            limit: The size of a page.

        Returns:
            The next facts in order of id.

        Raises:
            InvalidArgumentError: The limit is below 1.

        """
        require_positive("limit", limit)
        with self._lock:
            facts = self._get_bank(bank_id).facts
            return [facts[fact_id] for fact_id in sorted(facts) if fact_id > after_id][:limit]

    def copy_bank(self, bank_id: str) -> BankCopy:
        """Read a whole bank as it is at one moment, whatever is written meanwhile.

        Args:
            bank_id: The bank.

        Returns:
            Everything in the bank, facts in the order they were stored.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        with self._lock:
            bank = self._get_bank(bank_id)
            return BankCopy(
                profile=bank.profile,
                entities=tuple(bank.entities.values()),
                facts=tuple(bank.facts.values()),
                causal_links=tuple(link for links in bank.causal.values() for link in links),
                stale_entity_ids=frozenset(
                    entity_id
                    for entity_id, freshness in bank.freshness.items()
                    if freshness.mentions > freshness.observed
                ),
                transcripts=dict(bank.transcripts),
            )

    def _get_bank(self, bank_id: str) -> _Bank:
        """Find a bank. The caller holds the lock."""
        if bank_id not in self._banks:
            raise BankNotFoundError(f"there is no bank {bank_id!r}")
        return self._banks[bank_id]

    def _make_rules(self, graph: GraphSettings) -> LinkRules:
        """Choose how links follow from facts."""
        return LinkRules(graph)

    def _is_in_scope(self, scope: SearchScope, fact: Fact) -> bool:
        """Tell whether a search may return a fact."""
        return scope.contains(fact)

    def _list_link_targets(self, scope: SearchScope, facts: Sequence[Fact]) -> Sequence[Fact]:
        """List the facts that links are counted over."""
        return [fact for fact in facts if self._is_in_scope(scope, fact)]

    def _list_scope(self, scope: SearchScope) -> list[Fact]:
        """Copy the facts in scope in order of id, so that equal scores rank the same in a loaded copy of the bank."""
        with self._lock:
            facts = list(self._get_bank(scope.bank_id).facts.values())
        in_scope = (fact for fact in facts if self._is_in_scope(scope, fact))
        return sorted(in_scope, key=lambda fact: fact.fact_id)


def _freeze(fact: Fact) -> Fact:
    """Keep a private copy of the vector that nobody can write to."""
    embedding = fact.embedding.copy()
    embedding.setflags(write=False)
    return replace(fact, embedding=embedding)
