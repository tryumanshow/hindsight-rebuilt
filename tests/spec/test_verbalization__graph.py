"""The links of the memory graph: entity, temporal, semantic and causal."""

import math

import pytest
from helpers_verbalization import (
    BANK,
    NOW,
    hours,
    make_fact,
    make_narrative,
    make_recorder,
    open_store,
)
from hypothesis import given, settings
from hypothesis import strategies as st

RELATIONS = ("causes", "caused_by", "enables", "prevents")
ENTITY_SETS = st.sets(st.sampled_from(["e1", "e2", "e3"])).map(sorted).map(tuple)


def linked_ids(links, fact_id):
    """List the facts at the other end of the links, whichever way they point."""
    return {link.target_id if link.source_id == fact_id else link.source_id for link in links}


def temporal_links_of(others, settings=None):
    """Link the fact "new" by time, after the paper."""
    from hindsight_memory.core.config import GraphSettings
    from hindsight_memory.graph.links import temporal_links

    return temporal_links(make_fact("new"), others, settings or GraphSettings())


def test_four_link_types():
    """Entity links and three other types, nothing else.

    3.4 Design Principles "has a type ℓ ∈ {temporal, semantic, entity, causal} and weight"
    Entity Link Structure "contains three other edge types"
    Entity Link Structure "fi , fj ∈ V are memory units, w ∈ [0, 1] is a weight, and ℓ is the link type"
    """
    from hindsight_memory.core.records import LinkKind

    assert {kind.value for kind in LinkKind} == {"temporal", "semantic", "entity", "causal"}


@settings(deadline=None, max_examples=40)
@given(own=ENTITY_SETS, rest=st.lists(ENTITY_SETS, max_size=6))
def test_entity_links_for_every_shared_entity(own, rest):
    """Each shared entity gives an edge of 1.0, and the way back from the other side (our decision).

    Entity Link Structure "induces edges of type entity between all memories"
    Eq. 3 "we create a bidirectional link"
    Entity Link Structure "be the set of directed edges"
    """
    from hindsight_memory.graph.links import entity_links

    others = [make_fact(f"f{index}", entity_ids=entities) for index, entities in enumerate(rest)]
    new = make_fact("new", entity_ids=own)
    there = entity_links(new, others)
    back = [link for other in others for link in entity_links(other, [new])]
    expected = sorted((other.fact_id, entity) for other in others for entity in set(own) & set(other.entity_ids))
    assert sorted((link.target_id, link.entity_id) for link in there) == expected
    assert sorted((link.source_id, link.entity_id) for link in back) == expected
    assert {link.source_id for link in there} | {link.target_id for link in back} <= {"new"}
    assert all((link.weight, link.kind, link.relation) == (1.0, "entity", None) for link in there + back)


def test_entity_links_have_no_cap():
    """All 60 memories of an entity are linked, not the latest 50 (our decision).

    Entity Link Structure "between all memories that mention it"
    """
    from hindsight_memory.graph.links import entity_links

    others = [make_fact(f"f{index}", entity_ids=("e1",)) for index in range(60)]
    links = entity_links(make_fact("new", entity_ids=("e1",)), others)
    assert linked_ids(links, "new") == {other.fact_id for other in others}


@settings(deadline=None, max_examples=60)
@given(gap=st.floats(0, 24), further=st.floats(0.01, 24), decay=st.floats(1, 100))
def test_temporal_weight_decays_exponentially(gap, further, decay):
    """The weight is exp(-gap / decay), so it is 1 at once and falls with distance (our decision).

    Eq. 4 "The weight decays as temporal distance increases"
    Eq. 4 "is the time difference between"
    Entity Link Structure "is a decay parameter"
    """
    from hindsight_memory.core.config import GraphSettings
    from hindsight_memory.graph.links import temporal_weight

    graph = GraphSettings(temporal_decay_hours=decay)
    near = temporal_weight(hours(gap), graph)
    far = temporal_weight(hours(gap + further), graph)
    assert near == pytest.approx(math.exp(-gap / decay), rel=1e-6)
    assert 0 < far < near <= 1


@pytest.mark.parametrize(("gap", "weight"), [(0, 1.0), (12, math.exp(-0.5)), (24, math.exp(-1))])
@pytest.mark.parametrize("sign", [1, -1])
def test_close_memories_are_linked(gap, weight, sign):
    """Up to 24 hours before or after, with a decay of 24 hours (our decision, our decision).

    Eq. 4 "The weight decays as temporal distance increases"
    Eq. 4 "The weight decays as temporal distance increases"
    """
    links = temporal_links_of([make_fact("old", mentioned_at=NOW + sign * hours(gap))])
    assert linked_ids(links, "new") == {"old"}
    for link in links:
        assert link.weight == pytest.approx(weight)
        assert (link.kind, link.entity_id, link.relation) == ("temporal", None, None)


@pytest.mark.parametrize("gap", [24.01, -24.01, 1000])
def test_distant_memories_are_not_linked(gap):
    """Just past 24 hours there is no link (our decision). Entity Link Structure "if they are close in time"."""
    assert temporal_links_of([make_fact("old", mentioned_at=NOW - hours(gap))]) == []


def test_no_other_memory_means_no_link():
    """The first memory has nobody to link to. Entity Link Structure "For any two memories"."""
    assert temporal_links_of([]) == []


def test_window_and_decay_are_separate_settings():
    """A wider window links more and leaves the decay alone (our decision)."""
    from hindsight_memory.core.config import GraphSettings

    graph = GraphSettings(temporal_window_hours=48, temporal_decay_hours=12)
    links = temporal_links_of([make_fact("old", mentioned_at=NOW - hours(36))], graph)
    assert linked_ids(links, "new") == {"old"}
    assert links[0].weight == pytest.approx(math.exp(-3))


def test_temporal_links_have_no_cap():
    """All 15 close memories are linked, not the nearest ten (our decision)."""
    others = [make_fact(f"f{index}", mentioned_at=NOW - hours(index)) for index in range(15)]
    assert linked_ids(temporal_links_of(others), "new") == {other.fact_id for other in others}


@settings(deadline=None, max_examples=60)
@given(angle=st.floats(0, math.pi), length=st.floats(0.1, 10), threshold=st.floats(0.05, 0.95))
def test_semantic_weight_is_the_cosine(angle, length, threshold):
    """At or above the threshold the weight is the cosine, whatever the lengths, else no link.

    Eq. 5 "semantic link if their cosine similarity exceeds a threshold"
    """
    from hypothesis import assume

    from hindsight_memory.graph.links import semantic_links

    cosine = math.cos(angle)
    assume(abs(cosine - threshold) > 1e-4)
    other = make_fact("old", (length * cosine, length * math.sin(angle)))
    links = semantic_links(make_fact("new"), [other], threshold)
    assert linked_ids(links, "new") == ({"old"} if cosine > threshold else set())
    for link in links:
        assert link.weight == pytest.approx(cosine, abs=1e-5)
        assert (link.kind, link.entity_id, link.relation) == ("semantic", None, None)


@pytest.mark.parametrize(("threshold", "is_linked"), [(0.4999, True), (0.5, True), (0.5001, False)])
def test_similarity_equal_to_the_threshold_links(threshold, is_linked):
    """The border itself is linked, as in Eq. 5 (our decision)."""
    from hindsight_memory.graph.links import semantic_links

    links = semantic_links(make_fact("new", (1, 0, 0, 0)), [make_fact("old", (1, 1, 1, 1))], threshold)
    assert bool(links) is is_linked


def test_default_threshold():
    """The default threshold is 0.7 (our decision)."""
    from hindsight_memory.core.config import GraphSettings

    assert GraphSettings().semantic_threshold == 0.7


def test_semantic_links_have_no_cap():
    """All eight similar memories are linked, not the top five (our decision)."""
    from hindsight_memory.graph.links import semantic_links

    others = [make_fact(f"f{index}", (1, index / 100)) for index in range(8)]
    links = semantic_links(make_fact("new"), others, 0.7)
    assert linked_ids(links, "new") == {other.fact_id for other in others}
    assert semantic_links(make_fact("new"), [], 0.7) == []


def test_four_causal_relations():
    """The relations are the paper's four.

    Entity Link Structure "and type ℓ ∈ {causes, caused_by, enables, prevents}"
    """
    from hindsight_memory.core.records import CausalRelation

    assert {relation.value for relation in CausalRelation} == set(RELATIONS)


@pytest.mark.parametrize("relation", RELATIONS)
def test_causal_link(relation):
    """A causal link keeps its direction and relation and always weighs 1.0 (our decision).

    Entity Link Structure "be the set of directed edges"
    Entity Link Structure "fi , fj ∈ V are memory units, w ∈ [0, 1] is a weight, and ℓ is the link type"
    Entity Link Structure "and type ℓ ∈ {causes, caused_by, enables, prevents}"
    """
    from hindsight_memory.core.records import CausalRelation
    from hindsight_memory.graph.links import causal_link

    link = causal_link("rain", "flood", CausalRelation(relation))
    assert (link.source_id, link.target_id) == ("rain", "flood")
    assert (link.weight, link.kind, link.relation, link.entity_id) == (1.0, "causal", relation, None)


@pytest.mark.parametrize("relation", RELATIONS)
def test_recorded_cause_joins_the_graph(relation):
    """A cause found by the model becomes an edge between the two stored facts.

    Recall "attaching it to the shared memory graph"
    Entity Link Structure "causal relationships identified by the LLM"
    Entity Link Structure "we create a causal link with"
    """
    from hindsight_memory.core.records import CausalRelation, Network
    from hindsight_memory.store.contract import SearchScope

    store = open_store()
    first = make_narrative("The river flooded")
    second = make_narrative("Heavy rain fell", causes=((0, CausalRelation(relation)),))
    flood, rain = make_recorder(store).record_facts(BANK, [first, second])
    links = store.list_links(SearchScope(BANK, Network.WORLD, None), [rain.fact_id], 100)
    causal = {(link.source_id, link.target_id, link.relation, link.weight) for link in links if link.kind == "causal"}
    assert causal == {(rain.fact_id, flood.fact_id, relation, 1.0)}


@settings(deadline=None, max_examples=25)
@given(
    units=st.lists(
        st.tuples(st.integers(0, 60), st.sampled_from(["tea", "tea time", "chess"]), st.booleans()),
        min_size=1,
        max_size=5,
    )
)
def test_edges_join_stored_units(units):
    """Every edge has two stored ends, one of the four types and a weight from 0 to 1.

    3.4 Design Principles "the set of weighted edges between them"
    3.4 Design Principles "has a type ℓ ∈ {temporal, semantic, entity, causal} and weight"
    Entity Link Structure "fi , fj ∈ V are memory units, w ∈ [0, 1] is a weight, and ℓ is the link type"
    """
    from hindsight_memory.core.records import LinkKind, Network
    from hindsight_memory.store.contract import SearchScope

    store = open_store()
    narratives = [
        make_narrative(f"{text} {index}", people=["Alice"] if about else [], mentioned_at=NOW - hours(age))
        for index, (age, text, about) in enumerate(units)
    ]
    facts = make_recorder(store).record_facts(BANK, narratives)
    ids = {fact.fact_id for fact in facts}
    links = store.list_links(SearchScope(BANK, Network.WORLD, None), sorted(ids), 1000)
    for link in links:
        assert {link.source_id, link.target_id} <= ids
        assert link.source_id != link.target_id
        assert link.kind in set(LinkKind)
        assert 0 <= link.weight <= 1
    about_alice = {fact.fact_id for fact, unit in zip(facts, units, strict=True) if unit[2]}
    by_entity = {frozenset((link.source_id, link.target_id)) for link in links if link.kind == "entity"}
    assert by_entity == {frozenset((left, right)) for left in about_alice for right in about_alice if left != right}
