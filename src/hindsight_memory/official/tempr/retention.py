"""Prepares and stores facts as the authors' code does."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from typing import Final, override

from hindsight_memory.core.checks import checked
from hindsight_memory.core.records import DateRange, Entity, Fact, Network
from hindsight_memory.graph.entity_resolution import KnownEntity, Mention
from hindsight_memory.official.config import DUPLICATE_HOURS, DUPLICATE_SIMILARITY
from hindsight_memory.official.graph import event_date, resolve_mention
from hindsight_memory.store.contract import OpinionRevision, SearchScope
from hindsight_memory.tempr import retention
from hindsight_memory.tempr.extraction import NarrativeFact
from hindsight_memory.tempr.retention import PreparedFacts, see_again

__all__ = ["OfficialFactRecorder"]


_COPIES_READ: Final = 10  # [prod] the same words have nearly the same vector, so a copy is among the nearest


@checked
class OfficialFactRecorder(retention.FactRecorder):
    """Leaves out near copies of recent facts, and stores an opinion again each time it is formed."""

    @override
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
            What `store_facts` takes, without near copies of recent facts. Opinions are all kept.

        Raises:
            InvalidArgumentError: A cause is not the position of one of the facts, or there is not one confidence each.
            BankNotFoundError: There is no such bank.

        """
        prepared = super().prepare_facts(bank_id, narratives, context, confidences)
        if confidences is not None:
            return prepared
        copies = {fact.fact_id for fact in prepared.facts if self._is_copy(bank_id, fact)}
        return replace(
            prepared,
            facts=tuple(fact for fact in prepared.facts if fact.fact_id not in copies),
            links=tuple(link for link in prepared.links if copies.isdisjoint({link.source_id, link.target_id})),
        )

    @override
    def _drop_repeats(self, opinions: Sequence[tuple[NarrativeFact, float]]) -> Sequence[tuple[NarrativeFact, float]]:
        return opinions

    @override
    def _weigh_causes(self, narrative: NarrativeFact) -> Sequence[float]:
        """Take the strengths the model gave."""
        return narrative.strengths or super()._weigh_causes(narrative)

    @override
    def _renew_repeats(self, bank_id: str, opinions: Sequence[Fact]) -> dict[str, OpinionRevision]:
        return {}

    @override
    def _first_confidence(self, narrative: NarrativeFact) -> float | None:
        """Hold an opinion that was found in a conversation as certain."""
        # [official] hindsight-api/hindsight_api/engine/retain/fact_storage.py@fcea8af
        return 1.0 if narrative.network is Network.OPINION else None

    def _is_copy(self, bank_id: str, fact: Fact) -> bool:
        """Tell whether the bank holds nearly the same fact from the same day."""
        window = timedelta(hours=DUPLICATE_HOURS)
        moment = event_date(fact)
        # [official] hindsight-api/hindsight_api/engine/retain/deduplication.py@fcea8af
        half_day = moment.replace(hour=moment.hour // 12 * 12, minute=0, second=0, microsecond=0)
        period = DateRange(half_day - window, half_day + window)
        return any(
            near.score > DUPLICATE_SIMILARITY and period.start <= event_date(near.fact) <= period.end
            for network in Network
            for near in self._store.search_by_similarity(
                SearchScope(bank_id, network, period), fact.embedding, limit=_COPIES_READ
            )
        )

    @override
    def _place(self, mention: Mention, known: dict[str, KnownEntity]) -> Entity:
        """Find the entity of a mention among those stored before the write, or make a new one."""
        return see_again(resolve_mention(mention, known.values(), self._entity_match_threshold), mention)
