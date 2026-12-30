"""Entity matching, links and spreading activation."""

import math
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from types import ModuleType

import numpy as np
import pytest

from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import CausalRelation, Entity, EntityType, Fact, Link, LinkKind, Network
from hindsight_memory.graph import activation
from hindsight_memory.graph.activation import link_multiplier, spread_activation
from hindsight_memory.graph.entity_resolution import (
    KnownEntity,
    Mention,
    name_similarity,
    resolve_mention,
    score_match,
)
from hindsight_memory.graph.links import causal_link, entity_links, semantic_links, temporal_links, temporal_weight
from hindsight_memory.official import graph as official

NOW = datetime(2024, 5, 1, tzinfo=UTC)
GRAPH = GraphSettings()


def known(name: str, days_ago: float = 0, companions: Sequence[str] = ()) -> KnownEntity:
    return KnownEntity(Entity(name, name, EntityType.PERSON, NOW - timedelta(days=days_ago)), frozenset(companions))


def mention(name: str, companions: Sequence[str] = ()) -> Mention:
    return Mention(name, EntityType.PERSON, NOW, frozenset(companions))


def fact(fact_id: str, hours: float = 0, vector: Sequence[float] = (1, 0), entities: Sequence[str] = ()) -> Fact:
    moment = NOW + timedelta(hours=hours)
    return Fact(fact_id, "t", np.array(vector, np.float32), Network.WORLD, moment, entity_ids=tuple(entities))


def test_name_similarity_is_normalized_levenshtein() -> None:
    assert name_similarity("Kitten", "sitting") == pytest.approx(1 - 3 / 7)
    assert name_similarity("ALICE", "alice") == 1.0
    assert name_similarity("ab", "cd") == 0.0


def test_score_weighs_name_companions_and_time() -> None:
    score = score_match(mention("Alicia", ["Bob", "Eve"]), known("Alice", days_ago=3.5, companions=["bob"]))
    assert score == pytest.approx(0.5 * (1 - 2 / 6) + 0.3 * 0.5 + 0.2 * 0.5)
    assert score_match(mention("ab"), known("cd", days_ago=70)) == 0.0


def test_the_best_entity_above_the_threshold_wins() -> None:
    bob = known("Robert Smith", companions=["Acme"])
    choices = [known("Roberta Smythe"), bob]
    assert resolve_mention(mention("Robert Smit", ["Acme"]), choices) is bob.entity
    assert resolve_mention(mention("Zoe"), choices) is None
    assert resolve_mention(mention("Zoe"), []) is None


def test_a_score_below_the_threshold_is_a_new_entity() -> None:
    assert resolve_mention(mention("abcd"), [known("abcx")]) is None  # 0.5 * 0.75 + 0.2
    assert resolve_mention(mention("abcdef", ["Acme"]), [known("abcdex", companions=["Acme"])]) is not None


def test_a_score_on_the_threshold_is_not_above_it() -> None:
    assert score_match(mention("Marie"), known("Maria")) == pytest.approx(0.6)  # 0.5 * 0.8 + 0.2, a bit more in binary
    assert resolve_mention(mention("Marie"), [known("Maria")]) is None


@pytest.mark.parametrize(
    ("name", "other", "companions"),
    [
        ("Customer 10041", "Customer 10042", ["Acme"]),
        ("Plan B 2", "Plan B", ["Acme"]),
    ],
)
def test_names_with_other_numbers_stay_apart(name: str, other: str, companions: list[str]) -> None:
    assert resolve_mention(mention(name, companions), [known(other, companions=companions)]) is None


def test_a_higher_threshold_asks_for_a_shared_companion() -> None:
    joan = known("Joan Smith")
    assert resolve_mention(mention("John Smith"), [joan]) is joan.entity  # 0.5 * 0.9 + 0.2
    assert resolve_mention(mention("John Smith"), [joan], threshold=0.7) is None
    beside = known("Joan Smith", companions=["Acme"])
    assert resolve_mention(mention("John Smith", ["Acme"]), [beside], threshold=0.7) is beside.entity


def test_a_weight_stays_between_0_and_1() -> None:
    for weight in (-0.1, 1.1, float("nan")):
        with pytest.raises(InvalidArgumentError, match="weight"):
            causal_link("a", "b", CausalRelation.CAUSES, weight)


def test_the_same_name_matches_however_old() -> None:
    old = known("Alice", days_ago=1000)
    assert resolve_mention(mention("aLICE"), [known("Alicf"), old]) is old.entity


def test_official_only_considers_names_that_contain_one_another() -> None:
    near = known("Jon Smith", companions=["Acme"])
    assert resolve_mention(mention("John Smith", ["Acme"]), [near]) is near.entity
    assert official.resolve_mention(mention("John Smith", ["Acme"]), [near]) is None
    assert official.resolve_mention(mention("Jon Smit", ["Acme"]), [near]) is near.entity


def test_names_that_one_fact_lists_side_by_side_are_two_things() -> None:
    first = known("Joan Smith", companions=["Acme"])
    assert resolve_mention(mention("John Smith", ["Acme"]), [first]) is first.entity
    assert resolve_mention(mention("John Smith", ["Acme", "joan smith"]), [first]) is None
    seen_together = known("Joan Smith", companions=["Acme", "John Smith"])
    assert resolve_mention(mention("John Smith", ["Acme"]), [seen_together]) is None
    assert resolve_mention(mention("JOAN SMITH", ["Joan Smith"]), [first]) is first.entity


@pytest.mark.parametrize(
    ("name", "other", "is_match"),
    [
        ("Opal", "Iris", False),
        ("Harbor Trust", "National Rowing Association", False),
        ("Ann", "Hannah Berg", False),  # the letters are in it, the word is not
        ("Alice", "Alice Johnson", True),
        ("Alice Johnson", "alice", True),
        ("Jon Smith", "John Smyth", True),
        ("?!", "...", False),
    ],
)
def test_the_same_company_never_joins_unlike_names(name: str, other: str, is_match: bool) -> None:
    choice = known(other, companions=["Acme"])
    assert resolve_mention(mention(name, ["Acme"]), [choice]) is (choice.entity if is_match else None)
    assert resolve_mention(mention(name, ["Acme"]), [choice], threshold=0) is (choice.entity if is_match else None)


def test_every_shared_entity_makes_a_link_of_weight_one() -> None:
    first = fact("a", entities=["x", "y"])
    others = [first, fact("b", entities=["x"]), fact("c", entities=["y", "x"]), fact("d")]
    links = entity_links(first, others)
    assert {(link.target_id, link.entity_id) for link in links} == {("b", "x"), ("c", "x"), ("c", "y")}
    assert {(link.source_id, link.weight, link.kind) for link in links} == {("a", 1.0, LinkKind.ENTITY)}


@pytest.mark.parametrize(("hours", "linked"), [(60, range(10, 60)), (-1, range(50)), (29.5, range(60))])
def test_official_links_the_fifty_nearest_on_each_side(hours: float, linked: range) -> None:
    others = [fact(str(n), hours=n, entities=["x"]) for n in range(60)]
    source = fact("a", hours=hours, entities=["x"])
    assert {link.target_id for link in official.entity_links(source, others)} == {str(n) for n in linked}
    assert len(entity_links(source, others)) == 60


@pytest.mark.parametrize(
    ("hours", "paper", "released"),
    [(0, 1, 1), (-12, math.exp(-0.5), 0.5), (24, math.exp(-1), 0.3), (48, math.exp(-2), 0)],
)
def test_temporal_weight(hours: float, paper: float, released: float) -> None:
    gap = timedelta(hours=hours)
    assert temporal_weight(gap, GRAPH) == pytest.approx(paper)
    assert official.temporal_weight(gap, GRAPH) == pytest.approx(released)


def test_facts_close_in_time_are_linked() -> None:
    links = temporal_links(fact("a"), [fact("a"), fact("b", 12), fact("c", 25)], GRAPH)
    assert [(link.target_id, link.kind) for link in links] == [("b", LinkKind.TEMPORAL)]
    many = [fact(str(n), hours=n) for n in range(20)]
    closest = official.temporal_links(fact("a"), many, GRAPH)
    assert [link.target_id for link in closest] == [str(n) for n in range(10)]


def test_similar_facts_are_linked_from_the_threshold_on() -> None:
    others = [fact("a"), fact("same", vector=(2, 0)), fact("edge", vector=(0.6, 0.8)), fact("zero", vector=(0, 0))]
    links = semantic_links(fact("a"), others, threshold=0.6 - 1e-6)
    assert [(link.target_id, round(link.weight, 6)) for link in links] == [("same", 1.0), ("edge", 0.6)]
    assert [link.target_id for link in semantic_links(fact("a"), others, threshold=0.61)] == ["same"]
    assert semantic_links(fact("a"), [], 0.5) == []


def test_official_keeps_the_five_most_similar() -> None:
    others = [fact(str(n), vector=(1, n / 10)) for n in range(8)]
    assert [link.target_id for link in official.semantic_links(fact("a"), others, 0.7)] == list("01234")


def test_causal_links_weigh_one_and_need_two_facts() -> None:
    assert causal_link("a", "b", CausalRelation.ENABLES) == Link(
        "a", "b", LinkKind.CAUSAL, 1.0, relation=CausalRelation.ENABLES
    )
    with pytest.raises(InvalidArgumentError, match="target_id"):
        causal_link("a", "a", CausalRelation.CAUSES)


def link(source: str, target: str, weight: float = 1.0, kind: LinkKind = LinkKind.SEMANTIC, **more: object) -> Link:
    return Link(source, target, kind, weight, **more)  # type: ignore[arg-type]


def walker(*links: Link):  # type: ignore[no-untyped-def]
    return lambda sources: [each for each in links if each.source_id in sources]


@pytest.mark.parametrize(
    ("kind", "relation", "paper", "released"),
    [
        (LinkKind.CAUSAL, CausalRelation.CAUSES, 2.0, 2.0),
        (LinkKind.CAUSAL, CausalRelation.CAUSED_BY, 2.0, 2.0),
        (LinkKind.CAUSAL, CausalRelation.ENABLES, 1.5, 1.5),
        (LinkKind.CAUSAL, CausalRelation.PREVENTS, 1.5, 1.5),
        (LinkKind.ENTITY, None, 1.5, 1.0),
        (LinkKind.SEMANTIC, None, 1.0, 1.0),
        (LinkKind.TEMPORAL, None, 1.0, 1.0),
    ],
)
def test_multipliers(kind: LinkKind, relation: CausalRelation | None, paper: float, released: float) -> None:
    edge = link("a", "b", kind=kind, relation=relation)
    assert (link_multiplier(edge), official.link_multiplier(edge)) == (paper, released)


def test_the_strongest_incoming_path_wins() -> None:
    edges = walker(link("a", "c", 0.5), link("b", "c", 0.9), link("c", "d"))
    reached = spread_activation({"a": 1.0, "b": 0.8}, edges, 10, GRAPH)
    assert reached == pytest.approx({"a": 1.0, "b": 0.8, "c": 0.8 * 0.9 * 0.8, "d": 0.8 * 0.9 * 0.8 * 0.8})
    assert list(reached) == ["a", "b", "c", "d"]


def test_official_takes_the_first_path_in_the_queue() -> None:
    edges = walker(link("a", "c", 0.95), link("b", "c", 0.9), link("a", "d", 0.94), link("d", "c", 1.0))
    reached = official.spread_activation({"b": 0.6, "a": 0.5}, edges, 10, GRAPH)
    assert reached["c"] == pytest.approx(0.5 * 0.95 * 0.8)
    assert spread_activation({"b": 0.6, "a": 0.5}, edges, 10, GRAPH)["c"] == pytest.approx(0.6 * 0.9 * 0.8)


def test_every_fact_is_visited_once_even_in_a_growing_cycle() -> None:
    edges = walker(
        link("a", "b", kind=LinkKind.CAUSAL, relation=CausalRelation.CAUSES),
        link("b", "a", kind=LinkKind.CAUSAL, relation=CausalRelation.CAUSED_BY),
    )
    for module in (activation, official):
        assert module.spread_activation({"a": 0.5}, edges, 100, GRAPH) == pytest.approx({"a": 0.5, "b": 0.8})


def test_weak_paths_stop() -> None:
    edges = walker(link("a", "b", 0.125), link("b", "c"))
    for module in (activation, official):
        assert module.spread_activation({"a": 1.0}, edges, 9, GRAPH) == {"a": 1.0}  # 0.1 is not above 0.1


def test_a_weak_entry_is_a_result_but_does_not_spread() -> None:
    edges = walker(link("a", "b", kind=LinkKind.CAUSAL, relation=CausalRelation.CAUSES))
    assert spread_activation({"a": 0.1}, edges, 9, GRAPH) == {"a": 0.1}


@pytest.mark.parametrize("module", [activation, official])
def test_no_more_facts_than_the_budget(module: ModuleType) -> None:
    asked: list[str] = []

    def chain(sources: Sequence[str]) -> list[Link]:
        asked.extend(sources)
        return [link("a", "b", 0.9), link("a", "c", 1.0)] if "a" in sources else []

    assert list(module.spread_activation({"a": 1.0}, chain, 2, GRAPH)) == ["a", "c"]
    assert asked == ["a"] or module is official
    assert module.spread_activation({}, chain, 2, GRAPH) == {}
