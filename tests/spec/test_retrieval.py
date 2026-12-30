"""Recall: what the caller sets, the four channels, fusion, reranking and the token budget."""

import math
import os
import uuid
from contextlib import contextmanager
from itertools import pairwise

import pytest
from helpers_retrieval import (
    BANK,
    DIMENSION,
    NOW,
    SEARCHES,
    FixedDateModel,
    FixedEmbedder,
    MeetingStore,
    StoreProbe,
    TableReranker,
    axis,
    day,
    extraction_model,
    fill_store,
    hide_everywhere,
    hours,
    leaning,
    make_fact,
    make_memory,
    make_options,
    make_profile,
    make_tools,
    recall,
    texts_of,
)
from hypothesis import given, settings
from hypothesis import strategies as st

JUNE = (day(2024, 6, 1, 0), day(2024, 6, 30, 23))


def is_june_2024(period):
    """Tell whether a range is June 2024, whichever way its last moment is written."""
    last_moments = day(2024, 6, 30, 23), day(2024, 7, 1, 0)
    return period.start == day(2024, 6, 1, 0) and last_moments[0] <= period.end <= last_moments[1]


# --- the pipeline ---


def test_each_channel_brings_its_own_fact():
    """Four facts, each found by one channel only, come back in the reranker's order.

    Figure 2 "applies Reciprocal Rank Fusion and cross-encoder reranking"
    §4.2 Recall "combines several complementary retrieval strategies"
    §4.2.2 "each capturing a different notion of relevance"
    Temporal Graph Retrieval "yields a diverse set of candidates"
    §6.1 "retrieves memories using multi-strategy search"
    §6.1 "four-way parallel retrieval (semantic, keyword, graph, temporal)"
    """
    semantic = make_fact("Alice enjoys long walks", axis(0), at=day(2024, 6, 3), entities=["Oslo"])
    keyword = make_fact("The zephyr engine overheated", axis(1), at=day(2024, 6, 8))
    graph = make_fact("Bob rents a flat", axis(2), at=day(2024, 6, 13), entities=["Oslo"])
    temporal = make_fact(
        "Carol opened her bakery", axis(3), at=day(2024, 6, 18), occurred=(day(2024, 6, 18), day(2024, 6, 18, 14))
    )
    unrelated = make_fact("Dave sold his boat", axis(4), at=day(2024, 6, 25))
    store = fill_store([semantic, keyword, graph, temporal, unrelated], entities=["Oslo"])
    only_by = {
        "search_by_similarity": semantic,
        "search_by_keywords": keyword,
        "search_by_period": temporal,
    }
    everything = {fact.text for fact in (semantic, keyword, graph, temporal, unrelated)}
    probe = StoreProbe(store, {search: everything - {fact.text} for search, fact in only_by.items()})
    reranker = TableReranker({graph.text: 0.9, temporal.text: 0.7, keyword.text: 0.5, semantic.text: 0.3})

    found = recall(probe, "zephyr news from June 2024", options=make_options(), tools=make_tools(reranker=reranker))

    assert texts_of(found) == [graph.text, temporal.text, keyword.text, semantic.text]


def test_channels_run_at_the_same_time():
    """No search ends before the others have begun.

    §4.2.2 "runs four retrieval channels in parallel"
    Temporal Graph Retrieval "Running these four channels in parallel"
    §4.2.2 "In parallel, we run a lexical channel"
    """
    fact = make_fact("Alice sailed", at=day(2024, 6, 3), occurred=(day(2024, 6, 3), day(2024, 6, 3)))
    store = MeetingStore(fill_store([fact]))

    found = recall(store, "sailed in June 2024", options=make_options())

    assert store.met == dict.fromkeys(SEARCHES, True)
    assert texts_of(found) == [fact.text]


def test_query_reaches_the_channels_as_vector_and_text():
    """§4.2.2 "the query with embedding" and its text."""
    probe = StoreProbe(fill_store([make_fact("Alice sailed")]))
    embedder = FixedEmbedder()

    recall(probe, "who sailed", options=make_options(), tools=make_tools(embedder=embedder))

    vectors = probe.arguments("search_by_similarity", 1, "embedding")
    assert embedder.texts
    assert set(embedder.texts) == {"who sailed"}
    assert vectors
    assert all(vector.shape == (DIMENSION,) and vector.tolist() == axis(0).tolist() for vector in vectors)
    assert set(probe.arguments("search_by_keywords", 1, "query")) == {"who sailed"}


@pytest.mark.parametrize(
    "networks",
    [("WORLD",), ("EXPERIENCE",), ("OPINION",), ("OBSERVATION",), ("WORLD", "OPINION"), None],
)
def test_only_the_target_networks_are_searched(networks):
    """§4.2.2 "all memory units in the target network". Left out, all four are targets."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.tempr.retrieval import ALL_NETWORKS

    every = ("WORLD", "EXPERIENCE", "OPINION", "OBSERVATION")
    probe = StoreProbe(fill_store([make_fact(f"sailing seen from {name}", network=name) for name in every]))

    found = recall(probe, "sailing", options=None if networks is None else make_options(networks=networks))

    expected = {Network[name] for name in networks or every}
    assert set(ALL_NETWORKS) == set(Network)
    assert {ranked.fact.network for ranked in found} == expected
    assert len(found) == len(expected)
    assert {scope.network for scope in probe.arguments("search_by_similarity", 0, "scope")} == expected


# --- what the caller sets ---


@settings(max_examples=30, deadline=None)
@given(
    lengths=st.lists(st.integers(1, 12), min_size=0, max_size=8),
    budget=st.integers(1, 60),
    data=st.data(),
)
def test_recall_is_the_longest_fitting_prefix(lengths, budget, data):
    """The result is the longest start of the relevance order that fits, and it is the bank's own.

    Recall "most relevant facts such that their combined token count"
    Eq. 7 "k is a token budget aligned"
    Eq. 8 "denotes the token count of fact"
    §6.1 "given a memory bank B, query Q, and token budget k"
    §6.1 "Pn where i=1 |fi | ≤ k"
    §5.6 Background Merging "the returned facts are ordered by relevance"
    """
    texts = [f"fact{index}x" + " sail" * (length - 1) for index, length in enumerate(lengths)]
    order = data.draw(st.permutations(range(len(texts))))
    scores = {f"fact{index}x": 1.0 - place / 10 for place, index in enumerate(order)}
    store = fill_store([make_fact(text) for text in texts])
    fill_store([make_fact("fact of another bank")], store=store, bank_id="other")

    found = recall(store, "sail", budget, options=make_options(), tools=make_tools(reranker=TableReranker(scores)))

    expected, used = [], 0
    for index in order:
        used += lengths[index]
        if used > budget:
            break
        expected.append(texts[index])
    assert texts_of(found) == expected
    assert sum(len(text.split()) for text in texts_of(found)) <= budget


@pytest.mark.parametrize(("budget", "count"), [(4, 0), (5, 1), (9, 1), (10, 2), (150, 30), (100_000, 40)])
def test_budget_and_not_a_top_k_decides_how_many(budget, count):
    """Forty facts of five words: the caller's budget alone sets the count.

    §4.2 Recall "retrieve variable amounts of relevant context"
    §4.2 Recall "expose a fixed top-k interface"
    §4.2.1 "specify how much context to retrieve"
    §4.2.1 Agent-Optimized Retrieval Interface "enough” memory for simple questions"
    """
    texts = [f"trip{index}x we sailed far away" for index in range(40)]
    tools = make_tools(reranker=TableReranker({f"trip{index}x": 1 - index / 100 for index in range(40)}))

    found = recall(fill_store([make_fact(text) for text in texts]), "sailed", budget, tools=tools)

    assert texts_of(found) == texts[:count]


@pytest.mark.parametrize("budget", [0, -1, 1.5, "10", None, math.nan, math.inf, True])
def test_token_budget_must_be_a_positive_integer(budget):
    """Eq. 7 "k is a token budget": the error names the argument."""
    from hindsight_memory.core.errors import InvalidArgumentError

    with make_memory(extraction_model()) as memory:
        memory.set_profile(BANK, make_profile())
        with pytest.raises(InvalidArgumentError, match="token_budget"):
            memory.recall(BANK, "sailing", budget)


@pytest.mark.parametrize("query", ["", None, 7])
def test_query_must_be_text(query):
    """§6.1 "given a memory bank B, query Q": the error names the argument."""
    from hindsight_memory.core.errors import InvalidArgumentError

    with make_memory(extraction_model()) as memory:
        memory.set_profile(BANK, make_profile())
        with pytest.raises(InvalidArgumentError, match="query"):
            memory.recall(BANK, query, 100)


def test_effort_levels_count_visited_facts():
    """§4.2.1 Decided: low 100, mid 300, high 1000 facts."""
    from hindsight_memory.core.config import Effort, Settings

    assert dict(Settings().visits) == {Effort.LOW: 100, Effort.MID: 300, Effort.HIGH: 1000}


@pytest.mark.parametrize(
    ("visits", "effort", "reaches_the_end"),
    [
        ({"LOW": 1, "MID": 50, "HIGH": 50}, "LOW", False),
        ({"LOW": 1, "MID": 50, "HIGH": 50}, "MID", True),
        ({"LOW": 1, "MID": 1, "HIGH": 50}, "HIGH", True),
        ({"LOW": 50, "MID": 1, "HIGH": 50}, None, False),
        ({"LOW": 1, "MID": 50, "HIGH": 1}, None, True),
    ],
)
def test_effort_caps_how_far_the_graph_is_followed(visits, effort, reaches_the_end):
    """The end of a chain is three links away. One visit cannot get there. Mid is the default.

    §4.2 Recall "caller can trade off latency and coverage"
    §4.2.1 "how much effort to spend finding it"
    §4.2.1 our decision
    §4.2.1 Agent-Optimized Retrieval Interface "spend more budget on broader, multi-hop recall"
    """
    from hindsight_memory.core.config import Effort, Settings

    chain = [
        make_fact("Alice sailed", axis(0), at=day(2024, 1, 1), entities=["Oslo"]),
        make_fact("Bob rents a flat", axis(1), at=day(2024, 2, 1), entities=["Oslo", "Piano"]),
        make_fact("Carol tunes strings", axis(2), at=day(2024, 3, 1), entities=["Piano", "Bakery"]),
        make_fact("Dave kneads dough", axis(3), at=day(2024, 4, 1), entities=["Bakery"]),
    ]
    far = {fact.text for fact in chain[1:]}
    probe = StoreProbe(fill_store(chain, entities=["Oslo", "Piano", "Bakery"]), hide_everywhere(far))
    budgets = Settings(visits={Effort[name]: count for name, count in visits.items()})

    found = recall(probe, "sailed", options=None if effort is None else make_options(effort), settings=budgets)

    assert chain[0].text in texts_of(found)
    assert (chain[-1].text in texts_of(found)) is reaches_the_end


# --- graph ---


def test_facts_two_hops_away_are_found_over_entity_and_time():
    """The first hop is a shared entity, the second an hour between two events.

    Front matter "exposes an agent-optimized retrieval interface"
    3.3 Component Architecture "multi-hop discovery over temporal and entityaware links"
    """
    start = make_fact("Alice sailed", axis(0), at=day(2024, 1, 1), entities=["Oslo"])
    middle = make_fact("Bob rents a flat", axis(1), at=day(2024, 3, 1, 10), entities=["Oslo"])
    end = make_fact("Carol tunes strings", axis(2), at=day(2024, 3, 1, 11))
    stray = make_fact("Dave kneads dough", axis(3), at=day(2024, 5, 1))
    far = {middle.text, end.text, stray.text}
    probe = StoreProbe(fill_store([start, middle, end, stray], entities=["Oslo"]), hide_everywhere(far))

    found = recall(probe, "sailed", options=make_options())

    assert set(texts_of(found)) == {start.text, middle.text, end.text}


@pytest.mark.parametrize("kind", ["entity", "time", "causal", "none"])
def test_indirectly_related_facts_come_through_each_kind_of_link(kind):
    """§4.2 Recall "directly and indirectly related memories (via entities, time, and causal links)"."""
    from hindsight_memory.core.records import CausalRelation
    from hindsight_memory.graph.links import causal_link

    shared = ["Oslo"] if kind == "entity" else []
    later = hours(1) if kind == "time" else hours(24 * 60)
    direct = make_fact("Alice sailed", axis(0), at=day(2024, 1, 1), entities=shared)
    indirect = make_fact("Bob rents a flat", axis(1), at=day(2024, 1, 1) + later, entities=shared)
    links = [causal_link(direct.fact_id, indirect.fact_id, CausalRelation.CAUSES)] if kind == "causal" else []
    store = fill_store([direct, indirect], entities=shared, links=links)

    found = recall(StoreProbe(store, hide_everywhere({indirect.text})), "sailed", options=make_options())

    expected = {direct.text} if kind == "none" else {direct.text, indirect.text}
    assert set(texts_of(found)) == expected


# --- time ---


@pytest.mark.parametrize("query", ["who sailed in June 2024", "who sailed"])
def test_time_channel_runs_only_for_a_question_about_time(query):
    """Temporal Graph Retrieval "When a temporal constraint is detected"; §4.2 Recall "graph structure and temporal metadata"."""
    probe = StoreProbe(fill_store([make_fact("Alice sailed", at=day(2024, 6, 3))]))

    recall(probe, query, options=make_options())

    periods = probe.arguments("search_by_period", 1, "period")
    if "June" in query:
        assert periods
        assert all(is_june_2024(period) for period in periods)
    else:
        assert periods == []


@pytest.mark.parametrize(
    ("asked_at", "expected"), [(day(2023, 3, 10), day(2023, 3, 9, 0)), (None, day(2024, 6, 11, 0))]
)
def test_relative_dates_count_from_when_the_question_was_asked(asked_at, expected):
    """Temporal Graph Retrieval "backed by a hybrid temporal parser". The clock serves when no moment is given."""
    probe = StoreProbe(fill_store([make_fact("Alice sailed")]))

    recall(probe, "who sailed yesterday", options=make_options(asked_at=asked_at))

    periods = probe.arguments("search_by_period", 1, "period")
    assert periods
    assert {period.start for period in periods} == {expected}


@pytest.mark.parametrize(
    ("query", "first", "last"),
    [
        ("What did Alice do yesterday?", day(2024, 6, 11, 0), day(2024, 6, 12, 0)),
        ("What did Alice do last weekend?", day(2024, 6, 8, 0), day(2024, 6, 10, 0)),
        ("What did Alice do in June 2024?", day(2024, 6, 1, 0), day(2024, 7, 1, 0)),
        ("What did Alice do in February 2024?", day(2024, 2, 1, 0), day(2024, 3, 1, 0)),
        ("What did Alice do on March 5, 2024?", day(2024, 3, 5, 0), day(2024, 3, 6, 0)),
        ("What did Alice do on 2024-03-05?", day(2024, 3, 5, 0), day(2024, 3, 6, 0)),
        ("ayer", day(2024, 6, 11, 0), day(2024, 6, 12, 0)),
        ("gestern", day(2024, 6, 11, 0), day(2024, 6, 12, 0)),
    ],
)
def test_rules_turn_expressions_into_ranges_without_the_model(query, first, last):
    """`last` is the first moment after the range. A range may end just before it.

    Temporal Graph Retrieval "normalize explicit and relative expressions"
    Temporal Graph Retrieval "cannot be resolved heuristically": these can, so no model is asked.
    """
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    model = FixedDateModel(None)

    period = DateRangeParser(fallback=model).find_range(query, NOW)

    assert period is not None
    assert period.start == first
    assert last - hours(1) <= period.end <= last
    assert model.queries == []


def test_the_model_gives_the_range_when_the_rules_cannot():
    """The model's range is what the time channel searches.

    Temporal Graph Retrieval "queries that cannot be resolved heuristically"
    Temporal Graph Retrieval "fall back to a lightweight sequence-to-sequence model"
    Temporal Graph Retrieval "into a concrete date range"
    """
    from hindsight_memory.core.records import DateRange

    model = FixedDateModel(DateRange(start=day(2023, 9, 1), end=day(2023, 9, 4)))
    probe = StoreProbe(fill_store([make_fact("Alice sailed")]))

    recall(probe, "who sailed during the harvest festival", options=make_options(), tools=make_tools(date_model=model))

    assert set(model.queries) == {"who sailed during the harvest festival"}
    periods = probe.arguments("search_by_period", 1, "period")
    assert periods
    assert all(period == model.answer for period in periods)


@pytest.mark.parametrize("has_model", [True, False])
def test_no_range_when_neither_rules_nor_model_find_one(has_model):
    """Temporal Graph Retrieval "we fall back to a lightweight" model, which may find nothing or be absent."""
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    parser = DateRangeParser(fallback=FixedDateModel(None) if has_model else None)

    assert parser.find_range("who sailed during the harvest festival", NOW) is None


def test_links_inside_a_period_stay_inside_it():
    """Temporal Graph Retrieval "Graph traversal is restricted to memories in Rtemp"."""
    from hindsight_memory.core.records import DateRange, Network
    from hindsight_memory.store.contract import SearchScope

    def on(text, vector, moment):
        return make_fact(text, vector, at=moment, occurred=(moment, moment), entities=["Oslo"])

    start = on("Alice sailed", axis(0), day(2024, 6, 3))
    inside = on("Bob rents a flat", axis(1), day(2024, 6, 20))
    outside = on("Carol tunes strings", axis(2), day(2024, 3, 1))
    store = fill_store([start, inside, outside], entities=["Oslo"])

    def neighbors(period):
        scope = SearchScope(bank_id=BANK, network=Network.WORLD, period=period)
        links = store.list_links(scope, [start.fact_id], 100)
        return {end for link in links for end in (link.source_id, link.target_id)} - {start.fact_id}

    assert neighbors(None) == {inside.fact_id, outside.fact_id}
    assert neighbors(DateRange(start=JUNE[0], end=JUNE[1])) == {inside.fact_id}


@pytest.mark.parametrize("query", ["who sailed in June 2024", "who sailed"])
def test_a_question_about_time_follows_links_within_its_period(query):
    """Temporal Graph Retrieval "events that actually occurred in the requested period"."""
    moments = day(2024, 6, 3), day(2024, 6, 20)
    facts = [
        make_fact(text, vector, at=moment, occurred=(moment, moment), entities=["Oslo"])
        for text, vector, moment in zip(["Alice sailed", "Bob rents"], [axis(0), axis(1)], moments, strict=True)
    ]
    probe = StoreProbe(fill_store(facts, entities=["Oslo"]))

    recall(probe, query, options=make_options())

    periods = [scope.period for scope in probe.arguments("list_links", 0, "scope")]
    assert periods
    if "June" in query:
        assert any(period is not None and is_june_2024(period) for period in periods)
    else:
        assert set(periods) == {None}


# --- the indexed searches, in process and in PostgreSQL ---


@pytest.fixture(params=["in_process", "postgres"])
def any_store(request):
    """Give an empty store of each kind. PostgreSQL gets a schema of its own."""
    if request.param == "in_process":
        from hindsight_memory.store.in_process import InProcessMemoryStore

        yield InProcessMemoryStore()
        return
    with own_schema() as pool:
        from hindsight_memory.store.postgres import PostgresMemoryStore

        yield PostgresMemoryStore(pool)


@contextmanager
def own_schema():
    """Open a pool on a migrated schema that nothing else uses."""
    dsn = os.environ.get("HINDSIGHT_TEST_DSN")
    if not dsn:
        pytest.skip("HINDSIGHT_TEST_DSN is not set")
    import psycopg
    from psycopg import sql
    from psycopg_pool import ConnectionPool

    from hindsight_memory.store.migrations import migrate

    name = f"spec_retrieval_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
    with ConnectionPool(dsn, kwargs={"options": f"-c search_path={name},public"}, open=True) as pool:
        migrate(pool, DIMENSION)
        yield pool


@pytest.mark.parametrize(("limit", "count"), [(1, 1), (2, 2), (4, 4), (50, 4)])
def test_nearest_facts_come_first_up_to_the_limit(any_store, limit, count):
    """§4.2.2 Four-Way Parallel Retrieval "efficiently retrieve the top-k memories by semantic score"."""
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.contract import SearchScope

    cosines = {"near": 0.9, "nearest": 1.0, "opposite": -0.5, "far": 0.1}
    fill_store([make_fact(text, leaning(cosine)) for text, cosine in cosines.items()], store=any_store)
    scope = SearchScope(bank_id=BANK, network=Network.WORLD, period=None)

    found = any_store.search_by_similarity(scope, axis(0), limit)

    assert texts_of(found) == ["nearest", "near", "far", "opposite"][:count]
    assert [ranked.score for ranked in found] == pytest.approx([1.0, 0.9, 0.1, -0.5][:count], abs=1e-5)


def test_keyword_search_finds_exact_words_and_ranks_by_bm25(any_store):
    """A shorter text with the same word ranks higher, and a rare word outweighs a common one.

    §4.2.2 "full-text search with BM25 ranking"
    """
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.contract import SearchScope

    texts = [
        "kubernetes harbor",
        "kubernetes harbor harbor harbor harbor harbor harbor",
        "zephyr harbor",
        "harbor lantern",
        "violet lantern",
    ]
    fill_store([make_fact(text) for text in texts], store=any_store)
    scope = SearchScope(bank_id=BANK, network=Network.WORLD, period=None)

    kubernetes = any_store.search_by_keywords(scope, "kubernetes", 10)
    mixed = any_store.search_by_keywords(scope, "zephyr harbor", 10)

    assert texts_of(kubernetes) == texts[:2]
    assert kubernetes[0].score > kubernetes[1].score > 0
    assert texts_of(mixed)[0] == "zephyr harbor"
    assert set(texts_of(mixed)) == set(texts[:4])
    assert texts_of(any_store.search_by_keywords(scope, "kubernetes", 1)) == texts[:1]
    assert any_store.search_by_keywords(scope, "submarine", 10) == []


@pytest.mark.parametrize("method", ["hnsw", "gin"])
def test_postgres_has_the_index(method):
    """§4.2.2 Four-Way Parallel Retrieval "HNSW-based pgvector index"; §4.2.2 "GIN index on the memory text"."""
    from hindsight_memory.store.postgres import PostgresMemoryStore

    with own_schema() as pool:
        assert PostgresMemoryStore(pool) is not None
        with pool.connection() as connection:
            rows = connection.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema()").fetchall()

    assert any(f"using {method} " in definition.lower() for (definition,) in rows)


# --- fusion ---


RANKINGS = st.lists(st.lists(st.sampled_from("abcdefgh"), unique=True, max_size=8), min_size=4, max_size=4)


@given(rankings=RANKINGS, rrf_k=st.integers(1, 200))
def test_score_is_the_sum_of_reciprocal_ranks(rankings, rrf_k):
    """Ranks count from 1 and an absent item has an infinite rank, which adds 1/inf = 0.

    §4.2.3 "denote its rank in list"
    Eq. 15 "The fused score is"
    §6.1 Decided: this k is `rrf_k`, not the token budget.
    """
    from hindsight_memory.ranking.fusion import fuse_rankings

    fused = fuse_rankings(rankings, rrf_k)

    expected = {
        item: sum(1 / (rrf_k + (ranking.index(item) + 1 if item in ranking else math.inf)) for ranking in rankings)
        for item in set().union(*rankings)
    }
    assert dict(fused) == pytest.approx(expected)
    assert len(fused) == len(expected)
    scores = [score for _, score in fused]
    assert all(earlier >= later - 1e-12 for earlier, later in pairwise(scores))


def test_four_lists_are_merged_with_k_60():
    """By hand: a is 1st, 2nd and 1st, b is 2nd, 1st and 1st, c is 3rd once.

    §4.2.3 "merges the four ranked lists using Reciprocal Rank Fusion"
    §4.2.3 "denote the ranked lists from the four channels"
    Eq. 15 "is a small constant (e.g., k = 60)"
    """
    from hindsight_memory.core.config import RRF_K
    from hindsight_memory.ranking.fusion import fuse_rankings

    fused = fuse_rankings([["a", "b", "c"], ["b", "a"], ["a"], []], RRF_K)

    assert RRF_K == 60
    assert [item for item, _ in fused] == ["a", "b", "c"]
    assert [score for _, score in fused] == pytest.approx([2 / 61 + 1 / 62, 1 / 61 + 1 / 62, 1 / 63])


@pytest.mark.parametrize("others", [[], [[]], [["x", "y"]], [["x"], ["y", "x"], []]])
def test_a_list_without_the_item_changes_nothing(others):
    """§4.2.3 Reciprocal Rank Fusion "that strategy simply contributes nothing rather than penalizing it"."""
    from hindsight_memory.ranking.fusion import fuse_rankings

    assert dict(fuse_rankings([["a"], *others], 60))["a"] == pytest.approx(1 / 61)


@pytest.mark.parametrize("rankings", [[], [[], [], [], []]])
def test_empty_lists_fuse_to_nothing(rankings):
    """§4.2.3 "the ranked lists from the four channels" can all be empty."""
    from hindsight_memory.ranking.fusion import fuse_rankings

    assert fuse_rankings(rankings, 60) == []


# --- reranking ---


@settings(max_examples=30, deadline=None)
@given(scores=st.lists(st.integers(-1000, 1000), unique=True, min_size=1, max_size=8))
def test_final_order_is_the_reranker_order_alone(scores):
    """Similarity runs against the reranker here and must not matter. Scores may be negative.

    Eq. 16 our decision, §6.1 our decision
    """
    texts = [f"fact{index}x sailed" for index in range(len(scores))]
    by_score = sorted(range(len(scores)), key=lambda index: -scores[index])
    vectors = {index: leaning(0.5 + place / 20) for place, index in enumerate(by_score)}
    store = fill_store([make_fact(text, vectors[index]) for index, text in enumerate(texts)])
    reranker = TableReranker({f"fact{index}x": score / 100 for index, score in enumerate(scores)})

    found = recall(store, "sailed", options=make_options(), tools=make_tools(reranker=reranker))

    assert texts_of(found) == [texts[index] for index in by_score]
    assert [ranked.score for ranked in found] == pytest.approx([scores[index] / 100 for index in by_score])


def test_every_fused_candidate_is_reranked_against_the_query():
    """§4.2.4 Decided: the candidates are all that fusion gave."""
    texts = [f"trip{index}x sailed" for index in range(60)]
    reranker = TableReranker()

    recall(fill_store([make_fact(text) for text in texts]), "who sailed", 2, tools=make_tools(reranker=reranker))

    assert set(reranker.queries) == {"who sailed"}
    assert len(reranker.texts) == len(texts)
    assert all(any(text in given_text for given_text in reranker.texts) for text in texts)


def test_reranker_reads_the_date_with_the_text():
    """§4.2.4 Decided: the date is written [Date: June 05, 2022 (2022-06-05)]."""
    moment = day(2022, 6, 5)
    fact = make_fact("Alice sailed", occurred=(moment, moment))
    reranker = TableReranker()

    found = recall(fill_store([fact]), "who sailed", options=make_options(), tools=make_tools(reranker=reranker))

    assert len(reranker.texts) == 1
    assert "[Date: June 05, 2022 (2022-06-05)]" in reranker.texts[0]
    assert fact.text in reranker.texts[0]
    assert texts_of(found) == ["Alice sailed"]


# --- the token budget ---


@pytest.mark.parametrize(
    ("lengths", "budget", "count"),
    [
        pytest.param([], 10, 0, id="nothing to pack"),
        pytest.param([3, 4, 5], 12, 3, id="exactly all"),
        pytest.param([3, 4, 5], 11, 2, id="one short of all"),
        pytest.param([3, 4, 5], 7, 2, id="exactly two"),
        pytest.param([3, 4, 5], 6, 1, id="one short of two"),
        pytest.param([9, 1, 1], 8, 0, id="first is too long"),
        pytest.param([3, 9, 1], 8, 1, id="a later one would fit"),
        pytest.param([3, 4, 5], 1000, 3, id="more than enough"),
    ],
)
def test_packing_stops_at_the_first_fact_that_does_not_fit(lengths, budget, count):
    """The lowest score comes first here: packing keeps the order it is given.

    §4.2.5 "enforces the caller’s token budget"
    Eq. 17 "until the cumulative token count reaches"
    §6.1 "greedily selecting the top-ranked facts until the budget"
    """
    from hindsight_memory.core.records import RankedFact
    from hindsight_memory.ranking.fusion import fit_token_budget
    from hindsight_memory.testing.fakes import WordCounter

    ranking = [
        RankedFact(fact=make_fact(f"fact{index}x" + " sail" * (length - 1)), score=float(index))
        for index, length in enumerate(lengths)
    ]

    packed = fit_token_budget(ranking, budget, WordCounter())

    assert [ranked.fact.fact_id for ranked in packed] == [ranked.fact.fact_id for ranked in ranking[:count]]
    assert [ranked.score for ranked in packed] == [float(index) for index in range(count)]


def test_an_empty_bank_recalls_nothing():
    """Recall "retrieves a variable-sized set of relevant memories", here of size zero."""
    assert recall(fill_store([]), "who sailed in June 2024", options=make_options()) == []
