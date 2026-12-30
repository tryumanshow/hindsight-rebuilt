"""Recalls with the graph search and the blended scores of the authors' code."""

from collections.abc import Callable, Mapping, Sequence
from typing import override

from hindsight_memory.core.checks import checked
from hindsight_memory.core.records import DateRange, Fact, Link, RankedFact
from hindsight_memory.official.graph import spread_activation
from hindsight_memory.official.ranking import Candidate, blend_scores, rank_by_period
from hindsight_memory.tempr import retrieval
from hindsight_memory.tempr.retrieval import Search, fuse_channels

__all__ = ["OfficialRecaller"]


@checked
class OfficialRecaller(retrieval.Recaller):
    """Orders the fused facts by a blend of relevance, fused score, closeness in time and recency."""

    @override
    def _spread(
        self, entries: Mapping[str, float], list_links: Callable[[Sequence[str]], Sequence[Link]], limit: int
    ) -> dict[str, float]:
        return spread_activation(entries, list_links, limit, self._settings.graph)

    @override
    def _rank_period(self, facts: Sequence[Fact], period: DateRange, limit: int) -> list[RankedFact]:
        return rank_by_period(facts, period, limit)

    @override
    def _rerank(self, search: Search, rankings: Mapping[str, Sequence[RankedFact]]) -> list[RankedFact]:
        fused = fuse_channels(rankings)
        facts = [ranked.fact for ranked in fused]
        found_by_others = {
            ranked.fact.fact_id for name, ranking in rankings.items() if name != "temporal" for ranked in ranking
        }
        closeness = {
            ranked.fact.fact_id: ranked.score
            for ranked in rankings.get("temporal", ())
            if ranked.fact.fact_id not in found_by_others
        }
        candidates = [Candidate(ranked.fact, ranked.score, closeness.get(ranked.fact.fact_id)) for ranked in fused]
        scores = blend_scores(candidates, self._score_facts(search, facts), self._tools.clock())
        return sorted(map(RankedFact, facts, scores), key=lambda ranked: -ranked.score)
