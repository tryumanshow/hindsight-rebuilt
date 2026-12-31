"""Keeps a neutral summary of every entity (§4.1.6, Eq. 6)."""

import uuid
from collections import deque
from collections.abc import Sequence

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import SUMMARY_UPDATE_FACTS, SummaryScope, SummarySettings
from hindsight_memory.core.contracts import Clock, Embedder, LanguageModel, Prompt, TokenCounter
from hindsight_memory.core.records import Entity, Fact, Network
from hindsight_memory.prompting.prompts import format_facts, observation_prompt
from hindsight_memory.prompting.schemas import ObservationExtractionResponse
from hindsight_memory.store.contract import OBSERVED_NETWORKS, MemoryStore, StaleEntity

__all__ = ["ObservationWriter"]


@checked
class ObservationWriter:
    """Rewrites the observations of entities whose facts changed. It never sees a behavioral profile."""

    def __init__(
        self,
        store: MemoryStore,
        model: LanguageModel,
        embedder: Embedder,
        clock: Clock,
        token_counter: TokenCounter | None = None,
        settings: SummarySettings | None = None,
    ) -> None:
        """Create a writer.

        Args:
            store: Holds the facts and the observations.
            model: Summarizes.
            embedder: Embeds the observations so they can be recalled.
            clock: Dates the observations.
            token_counter: Tells when facts are too long for one request. Without one they are never split.
            settings: Which facts are read, and how many tokens one request may take.

        """
        self._store = store
        self._model = model
        self._embedder = embedder
        self._clock = clock
        self._token_counter = token_counter
        self._settings = settings or SummarySettings()

    def refresh_entity(self, bank_id: str, entity: Entity, claimed: StaleEntity | None = None) -> list[Fact]:
        """Summarize the world and experience facts that mention an entity (Eq. 6).

        It reads all of them, unless the settings let it update the summary of a well-known entity from new facts.

        Args:
            bank_id: The bank.
            entity: The entity.
            claimed: Its claim. Without one it always reads every fact.

        Returns:
            The new observations. They replace the old ones, unless another worker was faster.

        """
        observations: list[Fact] = []
        if claimed and self._settings.scope is SummaryScope.NEW_FACTS:
            observations = self._find_long_summary(bank_id, entity)
        if claimed and observations:
            facts = self._store.list_facts(bank_id, claimed.unread_ids)
        else:
            facts = self._store.list_facts_about(bank_id, [entity.entity_id], OBSERVED_NETWORKS)
        unread = deque(facts)
        set_aside: list[Fact] = []
        while unread:
            part = self._take_part(entity, observations, unread)
            if not part:  # no fact fits beside this summary, so it is kept as it is and a new one begins
                set_aside += observations
                observations = []
                continue
            # What was observed so far stands for facts that are not in this part: an empty answer does not erase it.
            observations = self._summarize(entity, [*observations, *part]) or observations
        observations = [*set_aside, *observations]
        self._store.replace_observations(bank_id, entity.entity_id, observations, claimed.mentions if claimed else None)
        return observations

    def _find_long_summary(self, bank_id: str, entity: Entity) -> list[Fact]:
        """Read the summary so far of an entity with too many facts to read them all again."""
        about = [entity.entity_id]
        some = self._store.list_facts_about(bank_id, about, OBSERVED_NETWORKS, limit=SUMMARY_UPDATE_FACTS + 1)
        if len(some) <= SUMMARY_UPDATE_FACTS:
            return []
        return self._store.list_facts_about(bank_id, about, [Network.OBSERVATION])

    def _take_part(self, entity: Entity, observed: Sequence[Fact], unread: deque[Fact]) -> list[Fact]:
        """Take the next facts that fit into one request with what was observed so far, or none.

        A fact is never cut. One that is too long even without a summary gets a request of its own.
        """
        prompt = self._write_prompt(entity, observed)
        used = self._count_tokens(prompt.system) + self._count_tokens(prompt.user)
        part: list[Fact] = []
        while unread:
            used += self._count_tokens(format_facts([unread[0]]))
            if (part or observed) and used > self._settings.request_tokens:
                break
            part.append(unread.popleft())
        return part

    def _count_tokens(self, text: str) -> int:
        """Count the tokens of a text, or nothing when no counter was given."""
        return self._token_counter.count_tokens(text) if self._token_counter else 0

    def _write_prompt(self, entity: Entity, facts: Sequence[Fact]) -> Prompt:
        """Ask for the observations of an entity."""
        return observation_prompt(entity.name, facts, entity.entity_type)

    def _summarize(self, entity: Entity, facts: Sequence[Fact]) -> list[Fact]:
        """Summarize the given facts as observations of an entity."""
        texts: list[str] = []
        if facts:
            answer = self._model.write_structured(self._write_prompt(entity, facts), ObservationExtractionResponse)
            texts = [
                statement.observation.strip() for statement in answer.observations if statement.observation.strip()
            ]
        vectors = self._embedder.embed_texts(texts) if texts else []
        now = self._clock()
        return [
            Fact(
                fact_id=str(uuid.uuid4()),
                text=text,
                embedding=vector,
                network=Network.OBSERVATION,
                mentioned_at=now,
                entity_ids=(entity.entity_id,),
            )
            for text, vector in zip(texts, vectors, strict=True)
        ]

    def refresh_stale(self, bank_id: str) -> int:
        """Refresh entities until none is stale.

        Args:
            bank_id: The bank.

        Returns:
            How many entities were refreshed.

        """
        count = 0
        while self.refresh_next(bank_id):
            count += 1
        return count

    def refresh_next(self, bank_id: str) -> bool:
        """Refresh one stale entity.

        Args:
            bank_id: The bank.

        Returns:
            False when there was none left to refresh.

        """
        claimed = self.claim_next(bank_id)
        if claimed is not None:
            self.refresh_entity(bank_id, claimed.entity, claimed)
        return claimed is not None

    def claim_next(self, bank_id: str) -> StaleEntity | None:
        """Take one stale entity for `refresh_entity`.

        Args:
            bank_id: The bank.

        Returns:
            The entity, or None when there is none left. If its refresh fails, nobody else gets it until it is released
            or mentioned again, or the lease ends.

        """
        return next(iter(self._store.claim_stale_entities(bank_id, 1)), None)

    def release(self, bank_id: str, claimed: StaleEntity) -> None:
        """Give back an entity that could not be refreshed, so that anyone may take it.

        Args:
            bank_id: The bank.
            claimed: What `claim_next` returned.

        """
        self._store.release_stale_entity(bank_id, claimed.entity.entity_id, claimed.mentions)
