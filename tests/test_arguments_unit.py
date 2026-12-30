"""An argument out of range is refused by its name, and by every store alike."""

from collections.abc import Callable
from datetime import UTC, datetime
from types import ModuleType

import numpy as np
import pytest
import store_fixtures

from hindsight_memory.adapters.local_models import TranslatingDateRangeModel
from hindsight_memory.core.config import Fidelity, GraphSettings
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import CausalRelation, DateRange, Entity, EntityType, Fact, Network
from hindsight_memory.engine.background import ObservationRefresher
from hindsight_memory.graph import activation, entity_resolution, links
from hindsight_memory.graph.entity_resolution import KnownEntity, Mention
from hindsight_memory.official import graph as official_graph
from hindsight_memory.official.ranking import Candidate, blend_scores
from hindsight_memory.official.stores import OfficialInProcessMemoryStore, OfficialPostgresMemoryStore
from hindsight_memory.official.tempr.retention import OfficialFactRecorder
from hindsight_memory.ranking.fusion import cut_to_tokens
from hindsight_memory.store.contract import MemoryStore, SearchScope
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.link_rules import LinkRules
from hindsight_memory.store.postgres import PostgresMemoryStore
from hindsight_memory.tempr.extraction import NarrativeFact
from hindsight_memory.tempr.observations import ObservationWriter
from hindsight_memory.tempr.retention import FactRecorder
from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.periods import month_period

pool = store_fixtures.pool

NOW = datetime(2024, 5, 1, tzinfo=UTC)
WITHOUT_ZONE = datetime(2024, 5, 1)
WORLD = SearchScope("b", Network.WORLD)
VECTOR = np.array([1, 0, 0, 0], np.float32)
ANN = Entity("ann", "Ann", EntityType.PERSON, NOW)
MENTION = Mention("Anna", EntityType.PERSON, NOW)
FACTS = [Fact(name, "Ann sails", VECTOR, Network.WORLD, NOW, entity_ids=("ann",)) for name in ("1", "2", "3")]
STORES: dict[tuple[str, Fidelity], Callable[..., MemoryStore]] = {
    ("in_process", Fidelity.PAPER): InProcessMemoryStore,
    ("in_process", Fidelity.OFFICIAL): OfficialInProcessMemoryStore,
    ("postgres", Fidelity.PAPER): PostgresMemoryStore,
    ("postgres", Fidelity.OFFICIAL): OfficialPostgresMemoryStore,
}


@pytest.fixture(params=STORES, ids="-".join)
def store(request: pytest.FixtureRequest) -> MemoryStore:
    """Give every store in turn, with three facts about one entity."""
    where = [request.getfixturevalue("pool")] if request.param[0] == "postgres" else []
    opened = STORES[request.param](*where)
    opened.save_profile("b", BankProfile("Ann"))
    opened.add_facts("b", FACTS, [ANN], [])
    return opened


STORE_CALLS: dict[str, Callable[[MemoryStore, int], object]] = {
    "claim_stale_entities": lambda store, limit: store.claim_stale_entities("b", limit),
    "search_by_similarity": lambda store, limit: store.search_by_similarity(WORLD, VECTOR, limit),
    "search_by_keywords": lambda store, limit: store.search_by_keywords(WORLD, "Ann", limit),
    "search_by_period": lambda store, limit: store.search_by_period(WORLD, DateRange(NOW, NOW), limit),
    "list_links": lambda store, limit: store.list_links(WORLD, ["1"], limit),
    "list_facts_about": lambda store, limit: store.list_facts_about("b", ["ann"], [Network.WORLD], limit),
    "list_page": lambda store, limit: store.list_page("b", "", limit),
}


@pytest.mark.parametrize("limit", [0, -1])
@pytest.mark.parametrize("name", STORE_CALLS)
def test_every_store_refuses_a_limit_below_one(store: MemoryStore, name: str, limit: int) -> None:
    with pytest.raises(InvalidArgumentError, match=f"^limit must be at least 1, not {limit}$"):
        STORE_CALLS[name](store, limit)


@pytest.mark.parametrize("claimed", [0, -1])
def test_every_store_refuses_a_claim_that_was_never_made(store: MemoryStore, claimed: int) -> None:
    with pytest.raises(InvalidArgumentError, match=f"^claimed must be at least 1, not {claimed}$"):
        store.replace_observations("b", "ann", [], claimed)


def test_the_smallest_limit_works_in_every_store(store: MemoryStore) -> None:
    (stale,) = store.claim_stale_entities("b", 1)
    assert store.replace_observations("b", "ann", [], stale.mentions)
    assert [each.fact_id for each in store.list_page("b", "", 1)] == ["1"]
    assert len({link.target_id for link in store.list_links(WORLD, ["1"], 1)}) == 1


@pytest.mark.parametrize("module", [activation, official_graph])
def test_a_walk_visits_at_least_one_fact(module: ModuleType) -> None:
    with pytest.raises(InvalidArgumentError, match="visit_limit"):
        module.spread_activation({"1": 1.0}, lambda _: [], 0, GraphSettings())


@pytest.mark.parametrize("threshold", [-0.1, 1.1])
@pytest.mark.parametrize(
    "call",
    [
        lambda threshold: links.semantic_links(FACTS[0], FACTS, threshold),
        lambda threshold: official_graph.semantic_links(FACTS[0], FACTS, threshold),
        lambda threshold: entity_resolution.resolve_mention(MENTION, [KnownEntity(ANN)], threshold),
        lambda threshold: official_graph.resolve_mention(MENTION, [KnownEntity(ANN)], threshold),
        lambda threshold: FactRecorder(InProcessMemoryStore(), WordEmbedder(4), threshold),
        lambda threshold: OfficialFactRecorder(InProcessMemoryStore(), WordEmbedder(4), threshold),
    ],
)
def test_a_threshold_is_between_0_and_1(call: Callable[[float], object], threshold: float) -> None:
    with pytest.raises(InvalidArgumentError, match="threshold must be between 0 and 1"):
        call(threshold)


@pytest.mark.parametrize(
    ("name", "call"),
    [
        ("last_seen", lambda: Entity("ann", "Ann", EntityType.PERSON, WITHOUT_ZONE)),
        ("seen_at", lambda: Mention("Ann", EntityType.PERSON, WITHOUT_ZONE)),
        ("now", lambda: blend_scores([Candidate(FACTS[0], 0.1)], [1.0], WITHOUT_ZONE)),
        ("now", lambda: object.__new__(TranslatingDateRangeModel).predict_range("yesterday", WITHOUT_ZONE)),
    ],
)
def test_a_time_without_a_zone_is_named(name: str, call: Callable[[], object]) -> None:
    with pytest.raises(InvalidArgumentError, match=f"^{name} must have a time zone$"):
        call()


@pytest.mark.parametrize(
    ("name", "call"),
    [
        ("name_score", lambda: entity_resolution.weigh_match(1.1, MENTION, KnownEntity(ANN))),
        ("limit", lambda: LinkRules(GraphSettings()).strongest_links(FACTS[0], FACTS, [], 0, lambda _: True)),
        ("token_budget", lambda: cut_to_tokens("one two three", -1, WordCounter())),
        ("month", lambda: month_period(2024, 0)),
        ("month", lambda: month_period(2024, 13)),
        ("year", lambda: month_period(0, 1)),
        ("year", lambda: month_period(10_000, 1)),
    ],
)
def test_a_number_out_of_range_is_named(name: str, call: Callable[[], object]) -> None:
    with pytest.raises(InvalidArgumentError, match=f"^{name} must "):
        call()


@pytest.mark.parametrize("timeout_s", [-1.0, float("inf")])
def test_a_wait_that_no_thread_can_make_is_refused(timeout_s: float) -> None:
    store = InProcessMemoryStore()
    refresher = ObservationRefresher(ObservationWriter(store, ScriptedLanguageModel(), WordEmbedder(4), lambda: NOW))
    with pytest.raises(InvalidArgumentError, match="timeout_s"):
        refresher.wait_until_idle(timeout_s)
    assert refresher.wait_until_idle(0)


@pytest.mark.parametrize("position", [-1, 2])
@pytest.mark.parametrize("kind", [FactRecorder, OfficialFactRecorder])
def test_a_cause_is_the_position_of_a_fact(kind: type[FactRecorder], position: int) -> None:
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Ann"))
    effect = NarrativeFact("Ann is wet", Network.WORLD, NOW, causes=((position, CausalRelation.CAUSED_BY),))
    with pytest.raises(InvalidArgumentError, match="causes"):
        kind(store, WordEmbedder(4)).record_facts("b", [effect, NarrativeFact("It rains", Network.WORLD, NOW)])
    assert store.list_page("b", "", 9) == []


@pytest.mark.parametrize("confidences", [[], [0.5], [0.5, 0.5, 0.5]])
def test_every_opinion_has_its_own_confidence(confidences: list[float]) -> None:
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Ann"))
    opinions = [NarrativeFact(text, Network.OPINION, NOW) for text in ("Sailing is fun", "Rain is dull")]
    with pytest.raises(InvalidArgumentError, match="confidences must have 2 numbers"):
        FactRecorder(store, WordEmbedder(4)).prepare_facts("b", opinions, "", confidences)
