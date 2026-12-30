"""The recall pipeline: four channels, fusion, reranking and the token budget (§4.2, Eq. 7-17)."""

import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Final

from hindsight_memory.core.checks import checked, require_aware, require_positive, require_text
from hindsight_memory.core.config import RRF_K, Effort, Settings
from hindsight_memory.core.contracts import Clock, DateRangeReader, Embedder, Reranker, TokenCounter
from hindsight_memory.core.errors import MemoryClosedError, ModelResponseError, StoreError
from hindsight_memory.core.records import DateRange, Embedding, Fact, Link, Network, RankedFact
from hindsight_memory.graph.activation import spread_activation
from hindsight_memory.ranking.channels import rank_by_period
from hindsight_memory.ranking.fusion import cut_to_tokens, fit_token_budget, fuse_rankings
from hindsight_memory.store.contract import MemoryStore, SearchScope

__all__ = ["ALL_NETWORKS", "RecallOptions", "RecallTools", "Recaller", "Recollection", "fuse_channels"]


_CHANNELS: Final = 4  # [std] one thread for each of the four channels of §4.2.2

logger = logging.getLogger(__name__)


ALL_NETWORKS: Final = (Network.WORLD, Network.EXPERIENCE, Network.OPINION, Network.OBSERVATION)


@checked
@dataclass(frozen=True, slots=True)
class RecallOptions:
    """How far to search and where. Everything has a default."""

    effort: Effort = Effort.MID
    networks: tuple[Network, ...] = ALL_NETWORKS
    asked_at: datetime | None = None


@checked
@dataclass(frozen=True, slots=True)
class RecallTools:
    """The replaceable parts of recall."""

    embedder: Embedder
    reranker: Reranker
    token_counter: TokenCounter
    date_ranges: DateRangeReader
    clock: Clock
    embedding_model: str = ""  # its name and version, which a database then keeps to


@checked
@dataclass(frozen=True, slots=True)
class Recollection:
    """What an answer is written from: recalled facts and, if the settings ask for them, whole conversations."""

    facts: tuple[RankedFact, ...]
    transcripts: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Search:
    """What every channel of one recall looks for, and how many facts each may return."""

    query: str
    embedding: Embedding
    limit: int


@checked
class Recaller:
    """Finds the facts most relevant to a query that fit a token budget."""

    def __init__(self, store: MemoryStore, tools: RecallTools, settings: Settings) -> None:
        """Create a recaller.

        Args:
            store: Where the facts are.
            tools: The models and parsers.
            settings: Limits and graph settings.

        """
        self._store = store
        self._tools = tools
        self._settings = settings
        # Room for every channel of every network, so that one recall never waits for itself.
        self._threads = ThreadPoolExecutor(_CHANNELS * len(ALL_NETWORKS), thread_name_prefix="recall")
        self._is_closed = False

    def recall(
        self, bank_id: str, query: str, token_budget: int, options: RecallOptions | None = None
    ) -> list[RankedFact]:
        """Search the four channels at the same time and return the best facts.

        Args:
            bank_id: The bank.
            query: What to look for.
            token_budget: The most tokens the returned texts may have together.
            options: Effort, networks and the moment the question was asked, now when left out.

        Returns:
            Facts in order of relevance whose texts fit the token budget together.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The query is blank, the budget is below 1 or `asked_at` has no time zone.
            MemoryClosedError: It was closed before the search started.

        """
        options = RecallOptions() if options is None else options
        require_text("query", query)
        require_positive("token_budget", token_budget)
        asked_at = self._tools.clock() if options.asked_at is None else require_aware("asked_at", options.asked_at)
        self._store.get_profile(bank_id)
        (embedding,) = self._tools.embedder.embed_texts([query])
        search = Search(query, embedding, self._settings.visits[options.effort])
        period = self._tools.date_ranges.find_range(query, asked_at)
        rankings = _merge_networks(self._start_channels(bank_id, options.networks, search, period))
        found = fit_token_budget(self._rerank(search, rankings), token_budget, self._tools.token_counter)
        try:
            self._store.count_access(bank_id, [ranked.fact.fact_id for ranked in found])
        except StoreError:  # a missed count is no reason to lose the answer
            logger.exception("could not count the recalled facts of bank %s", bank_id)
        return found

    def list_answer_networks(self, networks: Sequence[Network]) -> tuple[Network, ...]:
        """Choose where to look for an answer. Summaries with a budget of their own are not looked for as facts.

        Args:
            networks: The networks that the caller asks for.

        Returns:
            The networks to give to `recall`.

        """
        has_own_summaries = self._settings.extra_context.summary_tokens > 0
        return tuple(each for each in networks if not (has_own_summaries and each is Network.OBSERVATION))

    def add_context(self, bank_id: str, facts: Sequence[RankedFact]) -> Recollection:
        """Add what the settings let an answer read besides the recalled facts.

        Args:
            bank_id: The bank.
            facts: The recalled facts, best first.

        Returns:
            The facts, followed by the summaries of the entities they mention, and the conversations they come from.
            What belongs to a better fact comes first, and each part stays within its own limit.

        """
        limits = self._settings.extra_context
        summaries = self._read_summaries(bank_id, facts, limits.summary_tokens) if limits.summary_tokens else []
        transcripts = (
            self._read_transcripts(bank_id, facts, limits.transcript_tokens) if limits.transcript_tokens else []
        )
        return Recollection((*facts, *summaries), tuple(transcripts))

    def close(self) -> None:
        """Finish the searches that have started and stop the threads that run them."""
        self._is_closed = True
        self._threads.shutdown()

    def _read_summaries(self, bank_id: str, facts: Sequence[RankedFact], token_budget: int) -> list[RankedFact]:
        """Read the summaries of the entities that the facts mention, each with the score of the first such fact."""
        scores: dict[str, float] = {}
        for ranked in facts:
            for entity_id in ranked.fact.entity_ids:
                scores.setdefault(entity_id, ranked.score)
        order = {entity_id: position for position, entity_id in enumerate(scores)}
        known = {ranked.fact.fact_id for ranked in facts}
        summaries = [
            (min((entity_id for entity_id in summary.entity_ids if entity_id in order), key=order.__getitem__), summary)
            for summary in self._store.list_facts_about(bank_id, list(scores), [Network.OBSERVATION])
            if summary.fact_id not in known
        ]
        summaries.sort(key=lambda pair: order[pair[0]])
        ranking = [RankedFact(summary, scores[entity_id]) for entity_id, summary in summaries]
        return fit_token_budget(ranking, token_budget, self._tools.token_counter)

    def _read_transcripts(self, bank_id: str, facts: Sequence[RankedFact], token_budget: int) -> list[str]:
        """Read the conversations of the facts with their dates. The one that does not fit is cut, the rest left out."""
        held_at = {ranked.fact.batch_id: ranked.fact.mentioned_at for ranked in reversed(facts)}
        batch_ids = list(dict.fromkeys(ranked.fact.batch_id for ranked in facts))
        kept = self._store.list_transcripts(bank_id, batch_ids)
        shown: list[str] = []
        left = token_budget
        for batch_id in batch_ids:
            if batch_id not in kept:
                continue
            # The paper does not say how to show one. Without its date "yesterday" would mean nothing.  [ours]
            text = f"Conversation of {held_at[batch_id]:%A, %B %d, %Y}:\n{kept[batch_id]}"
            part = cut_to_tokens(text, left, self._tools.token_counter)
            if part:
                shown.append(part)
            left -= self._tools.token_counter.count_tokens(part)
            if part != text or left <= 0:
                break
        return shown

    def _start_channels(
        self, bank_id: str, networks: Iterable[Network], search: Search, period: DateRange | None
    ) -> dict[str, list[Future[list[RankedFact]]]]:
        """Start every channel in every network."""
        channels: dict[str, Callable[[SearchScope], list[RankedFact]]] = {
            "semantic": lambda scope: self._store.search_by_similarity(scope, search.embedding, search.limit),
            "keyword": lambda scope: self._store.search_by_keywords(scope, search.query, search.limit),
            "graph": lambda scope: self._search_graph(scope, search),
        }
        if period is not None:
            channels["temporal"] = lambda scope: self._search_period(scope, period, search)
        scopes = [SearchScope(bank_id, network) for network in dict.fromkeys(networks)]
        try:
            return {
                name: [self._threads.submit(channel, scope) for scope in scopes] for name, channel in channels.items()
            }
        except RuntimeError as error:  # what a thread pool raises after its shutdown
            if self._is_closed:
                raise MemoryClosedError("the memory was closed before the search started") from error
            raise

    def _search_graph(self, scope: SearchScope, search: Search) -> list[RankedFact]:
        """Follow links from the facts most similar to the query (Eq. 12)."""
        graph = self._settings.graph
        entries = {
            ranked.fact.fact_id: ranked.score
            for ranked in self._store.search_by_similarity(scope, search.embedding, limit=graph.entry_count)
            if ranked.score >= graph.entry_similarity
        }
        activations = self._spread(
            entries, lambda fact_ids: self._store.list_links(scope, fact_ids, search.limit), search.limit
        )
        facts = self._store.list_facts(scope.bank_id, list(activations))
        return [RankedFact(fact, activations[fact.fact_id]) for fact in facts]

    def _search_period(self, scope: SearchScope, period: DateRange, search: Search) -> list[RankedFact]:
        """Rank what happened in a period, with what the graph reaches inside it (Eq. 13-14)."""
        overlapping = self._store.search_by_period(scope, period, search.limit)
        reached = self._search_graph(replace(scope, period=period), search)
        # Facts reached over the graph come first, so they win where the temporal scores are equal.
        facts = {ranked.fact.fact_id: ranked.fact for ranked in [*reached, *overlapping]}
        return self._rank_period(list(facts.values()), period, search.limit)

    def _spread(
        self, entries: Mapping[str, float], list_links: Callable[[Sequence[str]], Sequence[Link]], limit: int
    ) -> dict[str, float]:
        """Carry activation along the links."""
        return spread_activation(entries, list_links, limit, self._settings.graph)

    def _rank_period(self, facts: Sequence[Fact], period: DateRange, limit: int) -> list[RankedFact]:
        """Rank the facts of a period by their distance to its middle."""
        return rank_by_period(facts, period, limit)

    def _rerank(self, search: Search, rankings: Mapping[str, Sequence[RankedFact]]) -> list[RankedFact]:
        """Fuse the channels (Eq. 15), then order by how well the cross-encoder says a fact answers (Eq. 16)."""
        fused = fuse_channels(rankings)
        scores = self._score_facts(search, [ranked.fact for ranked in fused])
        return sorted(
            (RankedFact(ranked.fact, score) for ranked, score in zip(fused, scores, strict=True)),
            key=lambda ranked: -ranked.score,
        )

    def _score_facts(self, search: Search, facts: Sequence[Fact]) -> Sequence[float]:
        """Ask the cross-encoder how well each fact answers the query."""
        if not facts:
            return []
        scores = self._tools.reranker.score_texts(search.query, [_rerank_text(fact) for fact in facts])
        if len(scores) != len(facts):
            raise ModelResponseError(f"the reranker gave {len(scores)} scores for {len(facts)} facts")
        return scores


@checked
def fuse_channels(rankings: Mapping[str, Sequence[RankedFact]]) -> list[RankedFact]:
    """Fuse the rankings of the channels by reciprocal rank (Eq. 15).

    Args:
        rankings: The facts that each channel found, best first.

    Returns:
        Every fact once with its fused score, best first.

    """
    facts = {ranked.fact.fact_id: ranked.fact for ranking in reversed(list(rankings.values())) for ranked in ranking}
    fused = fuse_rankings([[ranked.fact.fact_id for ranked in ranking] for ranking in rankings.values()], RRF_K)
    return [RankedFact(facts[fact_id], score) for fact_id, score in fused]


def _merge_networks(channels: Mapping[str, Iterable[Future[list[RankedFact]]]]) -> dict[str, list[RankedFact]]:
    """Rank what each channel found across the networks."""
    return {
        name: sorted((ranked for network in channel for ranked in network.result()), key=lambda one: -one.score)
        for name, channel in channels.items()
    }


def _rerank_text(fact: Fact) -> str:
    """Write a fact for the cross-encoder, with its context and its date in words and digits (§4.2.4)."""
    text = f"{fact.context}: {fact.text}" if fact.context else fact.text
    if fact.occurred is None:
        return text
    return f"[Date: {fact.occurred.start:%B %d, %Y} ({fact.occurred.start:%Y-%m-%d})] {text}"
