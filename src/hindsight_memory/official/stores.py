"""Both stores with the search and link rules of the authors' code."""

from collections.abc import Sequence
from typing import Final, LiteralString, override

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.records import DateRange, Embedding, Fact, Link, RankedFact
from hindsight_memory.official.config import ENTITY_LINKS, MIN_SIMILARITY, SEMANTIC_LINKS, TEMPORAL_LINKS, WORD_SCORE
from hindsight_memory.official.graph import entity_links, link_multiplier, semantic_links, temporal_links
from hindsight_memory.official.ranking import (
    is_in_period,
    rank_by_keywords,
    rank_by_period,
    rank_by_similarity,
    searched_words,
)
from hindsight_memory.store import in_process, link_rules, postgres
from hindsight_memory.store.contract import SearchScope

__all__ = ["OfficialInProcessMemoryStore", "OfficialLinkRules", "OfficialPostgresMemoryStore"]


# What ts_rank_cd amounts to.
_WORD_SCORE: Final[LiteralString] = "hits.count * %(per_word)s::double precision"
_IS_OLDER: Final[LiteralString] = '(f.mentioned_at, f.fact_id COLLATE "C") < (s.mentioned_at, s.fact_id COLLATE "C")'
_IS_SAME_BATCH: Final[LiteralString] = "(f.batch_id <> '' AND f.batch_id = s.batch_id)"


@checked
class OfficialLinkRules(link_rules.LinkRules):
    """Which links exist and how much activation they carry."""

    __slots__ = ()

    @override
    def derive_links(self, source: Fact, others: Sequence[Fact]) -> list[Link]:
        """Find the entity, temporal and semantic links of a fact, few of each kind.

        Args:
            source: The source of the links.
            others: The facts of the bank. The limits count those out of scope too.

        Returns:
            The links.

        """
        return [
            *entity_links(source, others),
            *temporal_links(source, others, self.graph),
            *semantic_links(source, others, self.graph.semantic_threshold),
        ]

    @override
    def multiplier(self, link: Link) -> float:
        """Return how strongly a kind of link carries activation.

        Args:
            link: The link.

        Returns:
            The factor.

        """
        return link_multiplier(link)


def _is_in_scope(scope: SearchScope, fact: Fact) -> bool:
    """Tell whether a search may return a fact. One that was mentioned in the period may be returned too."""
    return fact.network is scope.network and (scope.period is None or is_in_period(fact, scope.period))


@checked
class OfficialInProcessMemoryStore(in_process.InProcessMemoryStore):
    """A store that lives and dies with the process."""

    @override
    def search_by_similarity(self, scope: SearchScope, embedding: Embedding, limit: int) -> list[RankedFact]:
        """Find the facts most similar to a vector, but none below a floor.

        Args:
            scope: Where to look.
            embedding: The vector.
            limit: The most facts to return.

        Returns:
            The best facts with their cosine similarity.

        """
        return rank_by_similarity(embedding, self._list_scope(scope), limit)

    @override
    def search_by_keywords(self, scope: SearchScope, query: str, limit: int) -> list[RankedFact]:
        """Find the facts that share words with a query.

        Args:
            scope: Where to look.
            query: The query.
            limit: The most facts to return.

        Returns:
            The best facts by the number of matching words.

        """
        return rank_by_keywords(query, self._list_scope(scope), limit)

    @override
    def search_by_period(self, scope: SearchScope, period: DateRange, limit: int) -> list[RankedFact]:
        """Find the facts that happened or were mentioned in a period.

        Args:
            scope: Where to look.
            period: The period.
            limit: The most facts to return.

        Returns:
            The facts with their temporal score.

        """
        return rank_by_period(self._list_scope(scope), period, limit)

    @override
    def _make_rules(self, graph: GraphSettings) -> OfficialLinkRules:
        return OfficialLinkRules(graph)

    @override
    def _is_in_scope(self, scope: SearchScope, fact: Fact) -> bool:
        return _is_in_scope(scope, fact)

    @override
    def _list_link_targets(self, scope: SearchScope, facts: Sequence[Fact]) -> Sequence[Fact]:
        return facts


@checked
class OfficialPostgresMemoryStore(postgres.PostgresMemoryStore):
    """A durable store that several processes can use at once."""

    @override
    def _make_rules(self, graph: GraphSettings) -> OfficialLinkRules:
        return OfficialLinkRules(graph)

    @override
    def _is_in_scope(self, scope: SearchScope, fact: Fact) -> bool:
        return _is_in_scope(scope, fact)

    @override
    def _list_words(self, fact: Fact) -> list[str]:
        return searched_words(fact)

    @override
    def _rank_period(self, facts: Sequence[Fact], period: DateRange, limit: int) -> list[RankedFact]:
        return rank_by_period(facts, period, limit)

    @override
    def _word_score(self) -> tuple[LiteralString, dict[str, float]]:
        return _WORD_SCORE, {"per_word": WORD_SCORE}

    @override
    def _similarity_filter(self, scope: SearchScope) -> LiteralString:
        near = f"1 - (f.embedding <=> %(embedding)s::real[]::vector) >= {MIN_SIMILARITY}"
        return f"{self._scope_filter(scope)} AND {near}"

    @override
    def _period_filter(self, prefix: LiteralString = "") -> LiteralString:
        occurred = super()._period_filter(prefix)
        return f"({occurred} OR f.mentioned_at BETWEEN %({prefix}start)s AND %({prefix}end)s)"

    @override
    def _link_limits(self, limit: int) -> dict[str, int]:
        return {"by_entity": ENTITY_LINKS, "by_time": TEMPORAL_LINKS, "by_meaning": SEMANTIC_LINKS}

    @override
    def _link_candidates(self, scope: SearchScope) -> LiteralString:
        """Search the whole bank, older and newer facts apart (`graph`)."""
        within: LiteralString = "f.bank_id = %(bank_id)s"
        older = postgres.SHARED.format(
            within=f"{within} AND {_IS_OLDER}", order='f.mentioned_at DESC, f.fact_id COLLATE "C" DESC'
        )
        newer = postgres.SHARED.format(
            within=f"{within} AND NOT {_IS_OLDER}", order='f.mentioned_at, f.fact_id COLLATE "C"'
        )
        before = postgres.SIMILAR.format(
            within=f"{within} AND f.mentioned_at <= s.mentioned_at AND NOT {_IS_SAME_BATCH}"
        )
        together = postgres.SIMILAR.format(within=f"{within} AND {_IS_SAME_BATCH}")
        return postgres.CANDIDATES.format(
            within=within,
            shared=f"{older} UNION {newer}",
            similar=f"{before} UNION {together}",
            time="coalesce(f.occurred_start, f.mentioned_at)",
            source_time="coalesce(s.occurred_start, s.mentioned_at)",
        )
