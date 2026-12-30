"""Both stores keep the same contract."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
import store_fixtures
from psycopg_pool import ConnectionPool

from hindsight_memory.core.errors import BankNotFoundError, InvalidArgumentError, StoreError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.core.records import CausalRelation, DateRange, Entity, EntityType, Fact, Link, LinkKind, Network
from hindsight_memory.graph.links import causal_link
from hindsight_memory.official import stores as official
from hindsight_memory.store.contract import MemoryStore, SearchScope
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.migrations import drop_schema, migrate
from hindsight_memory.store.postgres import PostgresMemoryStore

pool = store_fixtures.pool
store = store_fixtures.store

NOW = datetime(2024, 5, 1, tzinfo=UTC)
WORLD = SearchScope("b", Network.WORLD)
PROFILE = BankProfile("Ann", Disposition(5, 1, 2, 0.4), "I bake.")


def fact(fact_id: str, vector: Sequence[float] = (1, 0, 0, 0), hours: float = 0, text: str = "a fact") -> Fact:
    moment = NOW + timedelta(hours=hours)
    return Fact(fact_id, text, np.array(vector, np.float32), Network.WORLD, moment)


def entity(entity_id: str, name: str | None = None) -> Entity:
    return Entity(entity_id, name or entity_id, EntityType.PERSON, NOW)


def about(fact_id: str, *entity_ids: str, network: Network = Network.WORLD) -> Fact:
    confidence = 0.5 if network is Network.OPINION else None
    return replace(fact(fact_id), entity_ids=entity_ids, network=network, confidence=confidence)


def filled(
    store: MemoryStore, *facts: Fact, entities: Sequence[Entity] = (), links: Sequence[Link] = ()
) -> MemoryStore:
    store.save_profile("b", PROFILE)
    store.add_facts("b", facts, entities, links)
    return store


def same(left: Fact, right: Fact) -> bool:
    return np.array_equal(left.embedding, right.embedding) and all(
        getattr(left, name) == getattr(right, name) for name in Fact.__slots__ if name != "embedding"
    )


def test_a_bank_keeps_its_profile(store: MemoryStore) -> None:
    assert store.save_profile("b", PROFILE)
    assert store.get_profile("b") == PROFILE
    changed = replace(PROFILE, background="I cook.")
    assert not store.save_profile("b", changed, expected=changed)
    assert store.get_profile("b") == PROFILE
    assert store.save_profile("b", changed, expected=PROFILE)
    assert store.get_profile("b") == changed
    assert not store.save_profile("new", PROFILE, expected=PROFILE)


def test_a_missing_bank_is_an_error_everywhere(store: MemoryStore) -> None:
    calls = [
        lambda: store.get_profile("x"),
        lambda: store.add_facts("x", [fact("1")], [], []),
        lambda: store.count_access("x", ["1"]),
        lambda: store.delete_facts("x", ["1"]),
        lambda: store.claim_stale_entities("x", 1),
        lambda: store.search_by_similarity(SearchScope("x", Network.WORLD), fact("1").embedding, 1),
        lambda: store.list_page("x", "", 1),
    ]
    for call in calls:
        with pytest.raises(BankNotFoundError, match="'x'"):
            call()
    assert not store.delete_bank("x")


def test_facts_come_back_as_they_were_stored(store: MemoryStore) -> None:
    original = replace(
        fact("1", (0.1, 0.2, 0.3, 0.4)),
        network=Network.OPINION,
        confidence=0.35,
        occurred=DateRange(NOW, NOW + timedelta(days=2)),
        context="chat",
        access_count=3,
        entity_ids=("e2", "e1"),
    )
    filled(store, original, entities=[entity("e1"), entity("e2")])
    assert same(store.list_facts("b", ["none", "1"])[0], original)


@pytest.mark.parametrize(
    ("facts", "links"),
    [
        ([fact("2"), fact("2")], []),
        ([fact("2"), fact("1")], []),
        ([fact("2"), about("3", "nobody")], []),
        ([fact("2"), fact("3", (1, 0))], []),
        ([fact("2")], [causal_link("2", "none", CausalRelation.CAUSES)]),
    ],
)
def test_a_refused_write_leaves_nothing(store: MemoryStore, facts: list[Fact], links: list[Link]) -> None:
    filled(store, fact("1"))
    with pytest.raises(InvalidArgumentError):
        store.add_facts("b", facts, [entity("e")], links)
    assert [each.fact_id for each in store.list_page("b", "", 9)] == ["1"]
    assert store.list_entities("b") == []


def test_the_ids_decide_between_facts_that_are_equally_similar(store: MemoryStore) -> None:
    filled(store, *(fact(f"{number:02}") for number in reversed(range(30))))
    found = store.search_by_similarity(WORLD, np.array([1, 0, 0, 0], np.float32), 5)
    assert [ranked.fact.fact_id for ranked in found] == ["00", "01", "02", "03", "04"]


@pytest.mark.parametrize("limit", [0, -1])
def test_every_search_refuses_a_limit_below_one(store: MemoryStore, limit: int) -> None:
    filled(store, fact("1"))
    scope = SearchScope("b", Network.WORLD)
    searches: list[Callable[[], object]] = [
        lambda: store.search_by_similarity(scope, fact("1").embedding, limit),
        lambda: store.search_by_keywords(scope, "x", limit),
        lambda: store.search_by_period(scope, DateRange(NOW, NOW), limit),
    ]
    for search in searches:
        with pytest.raises(InvalidArgumentError, match="limit"):
            search()


def test_an_entity_name_exists_once(store: MemoryStore) -> None:
    filled(store, about("1", "e1"), entities=[entity("e1", "Alice")])
    later = replace(entity("e2", "ALICE"), last_seen=NOW + timedelta(days=1))
    assert store.add_facts("b", [about("2", "e2")], [later], []) == {"e2": "e1"}
    assert store.list_facts("b", ["2"])[0].entity_ids == ("e1",)
    (known,) = store.list_entities("b")
    assert (known.entity.name, known.entity.last_seen) == ("Alice", later.last_seen)


def test_entities_know_their_companions(store: MemoryStore) -> None:
    filled(store, about("1", "a", "b"), about("2", "b", "c"), entities=[entity(name) for name in "abcd"])
    companions = {known.entity.entity_id: known.companions for known in store.list_entities("b")}
    assert companions == {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}, "d": frozenset()}


def test_mentioned_entities_are_stale_until_observed(store: MemoryStore) -> None:
    filled(store, about("1", "a"), about("2", "o", network=Network.OPINION), entities=[entity("a"), entity("o")])
    (first,) = store.claim_stale_entities("b", 9)
    assert (first.entity.entity_id, store.claim_stale_entities("b", 9)) == ("a", [])
    store.add_facts("b", [about("3", "a")], [], [])
    (second,) = store.claim_stale_entities("b", 9)
    assert store.replace_observations("b", "a", [about("s1", "a", network=Network.OBSERVATION)], first.mentions)
    assert store.replace_observations("b", "a", [about("s2", "a", network=Network.OBSERVATION)], second.mentions)
    assert store.claim_stale_entities("b", 9) == []
    assert [each.fact_id for each in store.list_facts_about("b", ["a"], [Network.OBSERVATION])] == ["s2"]


def test_an_opinion_changes_only_if_nobody_else_changed_it(store: MemoryStore) -> None:
    before = about("1", "a", network=Network.OPINION)
    filled(store, before, entities=[entity("a")])
    store.count_access("b", ["1"])
    after = replace(before, text="new", confidence=0.6, embedding=np.array([0, 1, 0, 0], np.float32))
    assert store.revise_opinion("b", before, after)
    assert not store.revise_opinion("b", before, replace(after, confidence=0.1))
    assert same(store.list_facts("b", ["1"])[0], replace(after, access_count=1))
    assert not store.revise_opinion("b", replace(before, fact_id="none"), after)


def test_deleting_facts_removes_links_and_makes_entities_stale(store: MemoryStore) -> None:
    links = [causal_link("1", "2", CausalRelation.CAUSES), causal_link("3", "1", CausalRelation.ENABLES)]
    filled(store, about("1", "a"), fact("2"), fact("3"), entities=[entity("a")], links=links)
    (stale,) = store.claim_stale_entities("b", 9)
    store.replace_observations("b", "a", [], stale.mentions)
    assert store.list_causal_links("b", ["3", "1"]) == [links[1], links[0]]
    assert store.delete_facts("b", ["1", "none", "1"]) == 1
    assert store.list_causal_links("b", ["1", "2", "3"]) == []
    assert [each.entity.entity_id for each in store.claim_stale_entities("b", 9)] == ["a"]
    assert store.delete_bank("b")
    assert not store.delete_bank("b")


def test_similarity_search_ranks_and_filters(store: MemoryStore) -> None:
    other = replace(fact("other"), network=Network.EXPERIENCE)
    filled(store, fact("far", (0, 1, 0, 0)), fact("near", (1, 0.1, 0, 0)), fact("same"), other)
    found = store.search_by_similarity(WORLD, fact("q").embedding, 2)
    assert [ranked.fact.fact_id for ranked in found] == ["same", "near"]
    assert found[0].score == pytest.approx(1.0)


def test_period_search_needs_an_overlap(store: MemoryStore) -> None:
    dated = [
        replace(fact(str(day)), occurred=DateRange(NOW + timedelta(days=day), NOW + timedelta(days=day)))
        for day in range(5)
    ]
    filled(store, fact("undated"), *dated)
    period = DateRange(NOW, NOW + timedelta(days=2))
    assert [r.fact.fact_id for r in store.search_by_period(WORLD, period, 2)] == ["1", "0"]
    scoped = replace(WORLD, period=period)
    assert {r.fact.fact_id for r in store.search_by_similarity(scoped, fact("q").embedding, 9)} == {"0", "1", "2"}


def test_pages_cover_the_bank_once(store: MemoryStore) -> None:
    ids = ["B", "a", "Z", "c", "é"]
    filled(store, *(fact(each) for each in ids))
    seen, last = [], ""
    while page := store.list_page("b", last, 2):
        seen += [each.fact_id for each in page]
        last = seen[-1]
    assert seen == sorted(ids)


def random_bank(seed: int) -> tuple[list[Fact], list[Entity], list[Link]]:
    """Make a bank with every kind of link."""
    rng = np.random.default_rng(seed)
    words = ["tea", "bread", "rain", "train", "music", "Paris", "work"]
    entities = [entity(f"e{index}") for index in range(4)]
    facts = []
    for index in range(40):
        moment = NOW + timedelta(hours=float(rng.uniform(0, 96)))
        facts.append(
            Fact(
                f"f{index:02}",
                " ".join(rng.choice(words, size=rng.integers(2, 9))),
                rng.normal(size=4).astype(np.float32),
                Network.WORLD if rng.random() < 0.7 else Network.EXPERIENCE,
                NOW + timedelta(minutes=index),
                occurred=DateRange(moment, moment + timedelta(hours=5)) if rng.random() < 0.6 else None,
                entity_ids=tuple(f"e{each}" for each in rng.permutation(4)[: rng.integers(0, 3)]),
            )
        )
    pairs = rng.integers(0, 40, size=(15, 2))
    links = [causal_link(f"f{a:02}", f"f{b:02}", CausalRelation.CAUSES) for a, b in pairs if a != b]
    return facts, entities, links


@pytest.mark.parametrize(
    "kinds",
    [
        (InProcessMemoryStore, PostgresMemoryStore),
        (official.OfficialInProcessMemoryStore, official.OfficialPostgresMemoryStore),
    ],
    ids=["paper", "official"],
)
@pytest.mark.parametrize("seed", range(3))
def test_both_stores_answer_alike(
    pool: ConnectionPool, seed: int, kinds: tuple[type[InProcessMemoryStore], type[PostgresMemoryStore]]
) -> None:
    facts, entities, links = random_bank(seed)
    exact, durable = kinds[0](), kinds[1](pool)
    for each in (exact, durable):
        filled(each, *facts, entities=entities, links=links)
    period = DateRange(NOW + timedelta(hours=20), NOW + timedelta(hours=60))

    def answers(store: MemoryStore, scope: SearchScope) -> list[list[tuple[str, float]]]:
        found = [
            store.search_by_similarity(scope, facts[0].embedding, 7),
            store.search_by_keywords(scope, "Tea in Paris, tea and rain", 40),
            store.search_by_period(scope, period, 6),
        ]
        return [[(r.fact.fact_id, pytest.approx(r.score, abs=1e-5)) for r in ranked] for ranked in found]

    def linked(
        store: MemoryStore, scope: SearchScope, limit: int
    ) -> list[tuple[str, str, LinkKind, str | None, float]]:
        found = store.list_links(scope, [each.fact_id for each in facts], limit)
        rows = [(x.source_id, x.target_id, x.kind, x.entity_id or "", x.weight) for x in found]
        return [(*row[:4], pytest.approx(row[4], abs=1e-5)) for row in sorted(rows)]

    for scope in (WORLD, replace(WORLD, period=period), SearchScope("b", Network.EXPERIENCE)):
        assert answers(exact, scope) == answers(durable, scope)
        for limit in (3, 40):
            assert linked(exact, scope, limit) == linked(durable, scope, limit)


def test_concurrent_writers_lose_nothing(store: MemoryStore) -> None:
    filled(store, fact("start"), about("opinion", network=Network.OPINION))
    opinion = store.list_facts("b", ["opinion"])[0]

    def write(worker: int) -> bool:
        names = [entity(f"{worker}-{name}", name) for name in (("x", "y") if worker % 2 else ("y", "x"))]
        store.add_facts("b", [about(f"f{worker}", *(each.entity_id for each in names))], names, [])
        store.count_access("b", ["start"])
        return store.revise_opinion("b", opinion, replace(opinion, confidence=worker / 100))

    with ThreadPoolExecutor(8) as workers:
        assert sum(workers.map(write, range(24))) == 1
    assert len(store.list_page("b", "", 99)) == 26
    assert len(store.list_entities("b")) == 2
    assert store.list_facts("b", ["start"])[0].access_count == 24


def test_one_worker_gets_each_stale_entity(store: MemoryStore) -> None:
    names = [f"e{index}" for index in range(20)]
    filled(store, about("1", *names), entities=[entity(name) for name in names])
    with ThreadPoolExecutor(8) as workers:
        claimed = [
            each.entity.entity_id
            for batch in workers.map(lambda _: store.claim_stale_entities("b", 3), range(8))
            for each in batch
        ]
    assert sorted(claimed) == sorted(names)


def test_migrating_again_changes_nothing(pool: ConnectionPool) -> None:
    filled(PostgresMemoryStore(pool), fact("1"))  # must hand its connection back unchanged
    with ThreadPoolExecutor(4) as workers:
        assert set(workers.map(lambda _: migrate(pool, 4), range(4))) == {3}
    assert len(PostgresMemoryStore(pool).list_page("b", "", 9)) == 1
    with pytest.raises(StoreError, match="4 components, not 5"):
        migrate(pool, 5)


def test_the_schema_can_be_removed_and_made_again(pool: ConnectionPool) -> None:
    store = filled(PostgresMemoryStore(pool), fact("1"))
    drop_schema(pool)
    drop_schema(pool)
    with pytest.raises(StoreError):
        store.get_profile("b")
    migrate(pool, 5)  # another size is fine now
    with pytest.raises(BankNotFoundError):
        store.get_profile("b")


def test_a_claim_counts_the_facts_that_mention_an_entity(store: MemoryStore) -> None:
    filled(store, about("1", "a"), about("2", "a"), entities=[entity("a")])
    store.add_facts("b", [about("3", "a")], [], [])
    assert [each.mentions for each in store.claim_stale_entities("b", 9)] == [3]


def test_a_lost_database_is_a_store_error(pool: ConnectionPool) -> None:
    store = PostgresMemoryStore(pool)
    with pool.connection() as connection:
        connection.execute("DROP TABLE banks CASCADE")
    with pytest.raises(StoreError):
        store.get_profile("b")


def test_equal_scores_rank_by_id_whatever_the_order_of_arrival(store: MemoryStore) -> None:
    moment = datetime(2024, 5, 1, tzinfo=UTC)
    period = DateRange(moment, moment)
    facts = [replace(about(fact_id), text="same words", occurred=period) for fact_id in ("c", "a", "b")]
    filled(store, *facts)
    scope = SearchScope("b", facts[0].network)
    for found in (store.search_by_keywords(scope, "words", 3), store.search_by_period(scope, period, 3)):
        assert [ranked.fact.fact_id for ranked in found] == ["a", "b", "c"]
