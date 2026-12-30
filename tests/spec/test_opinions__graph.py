"""Spreading activation over the memory graph (sections 3.4, 4.1.4, 4.2.2)."""

import math
from datetime import timedelta

import pytest
from helpers_opinions import (
    BANK,
    NOW,
    at_similarity,
    make_entity,
    make_fact,
    make_store,
    make_tools,
    vector,
)
from hypothesis import given
from hypothesis import strategies as st

STRENGTH = st.floats(0.5, 1.0)
KINDS = {
    "causes": 2.0,
    "caused_by": 2.0,
    "enables": 1.5,
    "prevents": 1.5,
    "entity": 1.5,
    "semantic": 1.0,
    "temporal": 1.0,
}


def _link(source, target, kind, weight=1.0):
    """Build a link. A causal kind is named by its relation."""
    from hindsight_memory.core.records import CausalRelation, Link, LinkKind

    is_causal = kind in {"causes", "caused_by", "enables", "prevents"}
    return Link(
        source_id=source,
        target_id=target,
        kind=LinkKind.CAUSAL if is_causal else LinkKind[kind.upper()],
        weight=weight,
        entity_id="e" if kind == "entity" else None,
        relation=CausalRelation[kind.upper()] if is_causal else None,
    )


def _spread(entries, links, limit=1000, **graph):
    from hindsight_memory.core.config import GraphSettings
    from hindsight_memory.graph.activation import spread_activation

    def outgoing(fact_ids):
        return [link for link in links if link.source_id in fact_ids]

    return spread_activation(entries, outgoing, limit, GraphSettings(**graph))


def _multiplier(kind):
    from hindsight_memory.graph.activation import link_multiplier

    return link_multiplier(_link("a", "b", kind))


@pytest.mark.parametrize("relation", ["causes", "caused_by", "enables", "prevents"])
def test_causal_links_are_upweighted(relation):
    """Entity Link Structure "upweighted during traversal to favor explanatory connections", values from our decision."""
    assert _multiplier(relation) == pytest.approx(KINDS[relation])
    reached = _spread({"a": 0.5}, [_link("a", "why", relation), _link("a", "like", "semantic")])
    assert reached["why"] > reached["like"]


def test_entity_multiplier():
    """§4.2.2 Four-Way Parallel Retrieval "Causal and entity edges have" a multiplier above 1, 1.5 by our decision."""
    assert _multiplier("entity") == pytest.approx(1.5)


@pytest.mark.parametrize("kind", ["semantic", "temporal"])
def test_other_links_are_not_upweighted(kind):
    """§4.2.2 "weak semantic or long-range temporal edges have" at most 1, 1.0 by our decision."""
    assert _multiplier(kind) == pytest.approx(1.0)


@pytest.mark.parametrize("decay", [0.8, 0.5])
def test_decay_applies_at_every_step(decay):
    """Eq. 12 "is a decay factor and", 0.8 unless set, by our decision."""
    chosen = {} if decay == 0.8 else {"decay": decay}
    reached = _spread({"a": 1.0}, [_link("a", "b", "semantic"), _link("b", "c", "semantic")], **chosen)
    assert reached["b"] == pytest.approx(decay)
    assert reached["c"] == pytest.approx(decay**2)


@given(entries=st.dictionaries(st.sampled_from("abcdef"), st.floats(0.0, 1.0), max_size=6))
def test_entry_points_start_at_their_semantic_score(entries):
    """§4.2.2 "for entry points"."""
    reached = _spread(entries, [])
    assert reached == pytest.approx(entries)


@given(
    entries=st.dictionaries(st.integers(0, 4), STRENGTH, max_size=5),
    pairs=st.lists(st.tuples(st.integers(0, 9), st.integers(0, 9)), max_size=20),
)
def test_facts_out_of_reach_stay_at_zero(entries, pairs):
    """§4.2.2 "and A(f, 0) = 0 otherwise"."""
    links = [_link(f"f{source}", f"f{target}", "semantic") for source, target in pairs if source != target]
    reachable = {f"f{entry}" for entry in entries}
    for _ in range(10):
        reachable |= {link.target_id for link in links if link.source_id in reachable}
    reached = _spread({f"f{entry}": score for entry, score in entries.items()}, links)
    assert {fact for fact, activation in reached.items() if activation > 0.0} <= reachable
    assert all(reached.get(f"f{i}", 0.0) == 0.0 for i in range(10) if f"f{i}" not in reachable)


@given(paths=st.lists(st.tuples(STRENGTH, STRENGTH, st.sampled_from(sorted(KINDS))), min_size=1, max_size=5))
def test_strongest_incoming_path_wins(paths):
    """Eq. 12 "At each step, activation propagates along edges"."""
    entries = {f"entry {i}": score for i, (score, _, _) in enumerate(paths)}
    links = [_link(f"entry {i}", "target", kind, weight) for i, (_, weight, kind) in enumerate(paths)]
    expected = max(score * weight * 0.8 * KINDS[kind] for score, weight, kind in paths)
    assert _spread(entries, links)["target"] == pytest.approx(expected)
    assert _spread(entries, links[::-1])["target"] == pytest.approx(expected)


def test_breadth_first_visits_each_fact_once():
    """A longer path cannot change a fact already reached, and a cycle ends.

    §4.2.2 "breadth-first search with activation propagation", stopping by our decision.
    """
    links = [
        _link("a", "near", "semantic"),
        _link("a", "middle", "causes"),
        _link("middle", "near", "causes"),
        _link("near", "a", "causes"),
    ]
    reached = _spread({"a": 0.9}, links)
    assert reached == pytest.approx({"a": 0.9, "near": 0.72, "middle": 1.44})


@pytest.mark.parametrize(("score", "spreads"), [(0.1, False), (0.05, False), (0.2, True)])
def test_weak_activation_does_not_spread(score, spreads):
    """§4.2.2 "search with activation propagation" ends at 0.1 or less, by our decision."""
    reached = _spread({"a": score}, [_link("a", "b", "causes")])
    assert reached.get("b", 0.0) == pytest.approx(score * 1.6 if spreads else 0.0)


def test_long_chain_fades_out():
    """0.8 to the 10th is above 0.1 and to the 11th below it, so fact 12 is never reached.

    §4.2.2 "breadth-first search with activation propagation", stopping by our decision.
    """
    links = [_link(f"f{i}", f"f{i + 1}", "semantic") for i in range(20)]
    reached = _spread({"f0": 1.0}, links)
    assert reached["f10"] == pytest.approx(0.8**10)
    assert reached.get("f12", 0.0) == 0.0


@pytest.mark.parametrize("limit", [1, 3, 11, 50])
def test_visit_limit_caps_the_search(limit):
    """§4.2.2 "breadth-first search" visits the nearest facts and no more than the caller allows."""
    # §4.2.2 "Beginning with the top semantic hits as entry points"
    links = [_link(f"f{i}", f"f{i + 1}", "entity") for i in range(10)]
    reached = _spread({"f0": 1.0}, links, limit)
    assert len(reached) <= limit
    assert reached["f0"] == pytest.approx(1.0)


def _recorded_recall(facts, links=(), entities=(), semantic_hits=None):
    """Recall over world facts with the query at `vector(1.0)`.

    Returns the recalled texts and the ids whose links were read. `semantic_hits` cuts the direct hits
    to that many, and then keywords find nothing.
    """
    from hindsight_memory.core.config import Effort, Settings
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.in_process import InProcessMemoryStore
    from hindsight_memory.tempr.retrieval import Recaller, RecallOptions

    class QueryEmbedder:
        dimension = len(vector())

        def embed_texts(self, texts):
            return [vector(1.0) for _ in texts]

    class RecordingStore(InProcessMemoryStore):
        def search_by_similarity(self, scope, embedding, limit):
            hits = super().search_by_similarity(scope, embedding, limit)
            return hits if semantic_hits is None else hits[:semantic_hits]

        def search_by_keywords(self, scope, query, limit):
            return super().search_by_keywords(scope, query, limit) if semantic_hits is None else []

        def list_links(self, scope, fact_ids, limit):
            read.update(fact_ids)
            return super().list_links(scope, fact_ids, limit)

    read = set()
    store = RecordingStore()
    store.save_profile(BANK, make_store().get_profile(BANK))
    store.add_facts(BANK, list(facts), list(entities), list(links))
    recaller = Recaller(store, make_tools(QueryEmbedder()), Settings())
    try:
        options = RecallOptions(effort=Effort.MID, networks=(Network.WORLD,), asked_at=None)
        return [hit.fact.text for hit in recaller.recall(BANK, "Tell me more", 1000, options)], read
    finally:
        recaller.close()


@pytest.mark.parametrize(
    ("embeddings", "entry_count"),
    [
        ([at_similarity(0.80 - 0.02 * i, i + 1) for i in range(8)], 5),
        ([at_similarity(0.8, 4), at_similarity(0.6, 5), vector(0.5, 0.5, 0.5, 0.5), at_similarity(0.4, 6)], 3),
        ([at_similarity(0.4, 1), at_similarity(0.3, 2)], 0),
    ],
    ids=["top five", "similar enough", "none"],
)
def test_entry_points_are_the_top_semantic_hits(embeddings, entry_count):
    """No two facts are linked, so the search reads the links of its entry points only.

    §4.2.2 "Beginning with the top semantic hits as entry points", 5 of them from 0.5 up by our decision.
    """
    facts = [
        make_fact(f"Fact {i}", embedding, mentioned_at=NOW - timedelta(days=10 * i))
        for i, embedding in enumerate(embeddings)
    ]
    _, read = _recorded_recall(facts)
    assert read == {fact.fact_id for fact in facts[:entry_count]}


def _connected(kind):
    """Build a fact near the query, one far from it that `kind` connects, and one that nothing connects."""
    from hindsight_memory.core.records import CausalRelation
    from hindsight_memory.graph.links import causal_link

    oslo = make_entity("Oslo")
    ids = (oslo.entity_id,) if kind == "entity" else ()
    gap = timedelta(hours=12) if kind == "temporal" else timedelta(days=30)
    near = make_fact("Near", vector(1.0), entity_ids=ids)
    far = make_fact("Far", vector(0.0, 1.0), entity_ids=ids, mentioned_at=NOW - gap)
    alone = make_fact("Alone", vector(0.0, 0.0, 1.0), mentioned_at=NOW - timedelta(days=90))
    links = [causal_link(near.fact_id, far.fact_id, CausalRelation.CAUSES)] if kind == "causal" else []
    return [near, far, alone], links, [oslo] if ids else []


@pytest.mark.parametrize("kind", ["entity", "temporal", "causal"])
def test_graph_finds_what_similarity_misses(kind):
    """Direct search returns the near fact alone. The connected one comes through the graph.

    Entity Link Structure "enable graph traversal to surface indirectly related facts".
    §4.2.2 "The third channel exploits the memory graph".
    §4.2.2 Four-Way Parallel Retrieval "not obviously similar to the query text but are connected through shared entities".
    """
    facts, links, entities = _connected(kind)
    found, _ = _recorded_recall(facts, links, entities, semantic_hits=1)
    assert sorted(found) == ["Far", "Near"]


def test_activation_crosses_every_kind_of_link():
    """Four hops, one of each kind, from a stored graph.

    3.4 Design Principles "multi-hop discovery of indirectly related information".
    """
    from hindsight_memory.core.config import GraphSettings
    from hindsight_memory.core.records import CausalRelation, Network
    from hindsight_memory.graph.activation import spread_activation
    from hindsight_memory.graph.links import causal_link
    from hindsight_memory.store.contract import SearchScope

    oslo = make_entity("Oslo")
    ids = (oslo.entity_id,)
    start = make_fact("Start", vector(1.0), entity_ids=ids)
    shared = make_fact("Shared", vector(0.0, 1.0), entity_ids=ids, mentioned_at=NOW - timedelta(days=10))
    effect = make_fact("Effect", vector(0.0, 0.0, 1.0), mentioned_at=NOW - timedelta(days=20))
    nearby = make_fact("Nearby", vector(0.0, 0.0, 0.0, 1.0), mentioned_at=NOW - timedelta(days=20, hours=12))
    alike = make_fact("Alike", vector(0.0, 0.0, 0.0, 0.8, 0.6), mentioned_at=NOW - timedelta(days=40))
    cause = causal_link(shared.fact_id, effect.fact_id, CausalRelation.CAUSES)
    store = make_store([start, shared, effect, nearby, alike], [oslo], [cause])
    scope = SearchScope(BANK, Network.WORLD, None)
    reached = spread_activation(
        {start.fact_id: 0.5},
        lambda fact_ids: store.list_links(scope, fact_ids, 1000),
        1000,
        GraphSettings(),
    )
    by_entity = 0.5 * 0.8 * 1.5
    by_cause = by_entity * 0.8 * 2.0
    by_time = by_cause * 0.8 * math.exp(-12 / 24)
    by_meaning = by_time * 0.8 * 0.8
    expected = [0.5, by_entity, by_cause, by_time, by_meaning]
    facts = [start, shared, effect, nearby, alike]
    assert [reached[fact.fact_id] for fact in facts] == pytest.approx(expected, rel=1e-5)
