"""What is left of a bank when something fails, or happens at the same time."""

import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event, Thread

import numpy as np
import pytest
import store_fixtures
import test_memory_unit
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from test_memory_unit import HELPS, NOW, extract, observe, say
from test_memory_unit import Open as OpenMemory
from test_observations_unit import writer
from test_store_unit import PROFILE, about, entity, fact, filled

from hindsight_memory.core.config import (
    SUMMARY_TOKENS,
    UNRATED_OPINION_CONFIDENCE,
    Effort,
    Fidelity,
    GraphSettings,
    OpinionSettings,
    Settings,
    SummaryScope,
    SummarySettings,
)
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import (
    BankNotFoundError,
    InvalidArgumentError,
    ModelResponseError,
    ModelUnavailableError,
    RevisionConflictError,
    StoreError,
)
from hindsight_memory.core.records import CausalRelation, Fact, Link, LinkKind, Network
from hindsight_memory.official.tempr.observations import OfficialObservationWriter
from hindsight_memory.prompting.schemas import (
    AssessmentResponse,
    ExtractedFact,
    FactExtractionResponse,
    FormedOpinion,
    ObservationExtractionResponse,
    OpinionExtractionResponse,
)
from hindsight_memory.store.bank_files import load_bank, save_bank
from hindsight_memory.store.contract import MemoryStore, OpinionRevision, ProfileRevision, SearchScope
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.store.migrations import migrate
from hindsight_memory.store.postgres import PostgresMemoryStore
from hindsight_memory.tempr.retrieval import RecallOptions
from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordCounter

pool = store_fixtures.pool
store = store_fixtures.store
open_memory = test_memory_unit.open_memory


def fail(_: Prompt) -> AssessmentResponse:
    raise ModelResponseError("no answer")


def test_a_retain_that_fails_leaves_nothing_and_can_be_repeated(open_memory: OpenMemory) -> None:
    open_memory().reflect("b", "What about Alice?")
    memory = open_memory(assess=fail)
    before = memory.store.list_page("b", "", 99)
    profile = memory.get_profile("b")
    with pytest.raises(ModelResponseError):
        memory.retain("b", say("hello"), background="You sail")
    assert [each.fact_id for each in memory.store.list_page("b", "", 99)] == [each.fact_id for each in before]
    assert memory.get_profile("b") == profile
    outcome = open_memory().retain("b", say("hello"), background="You sail")
    assert len(outcome.facts) == 1
    assert memory.get_profile("b").background == "An answer."


def test_a_retain_follows_an_opinion_that_changes_meanwhile(open_memory: OpenMemory, store: MemoryStore) -> None:
    open_memory().reflect("b", "What about Alice?")
    open_memory().retain("b", say("hello"))
    changes = iter([0.3])

    def assess(_: Prompt) -> AssessmentResponse:
        for confidence in changes:
            (opinion,) = [each for each in store.list_page("b", "", 99) if each.network is Network.OPINION]
            assert store.revise_opinion("b", opinion, replace(opinion, confidence=confidence))
        return HELPS

    (revised,) = open_memory(assess=assess).retain("b", say("something kind")).revised_opinions
    assert revised.confidence == pytest.approx(0.3 + OpinionSettings().step)


def test_a_write_from_an_old_state_stores_nothing(store: MemoryStore) -> None:
    opinion = about("o", network=Network.OPINION)
    filled(store, opinion)
    revisions: list[OpinionRevision | ProfileRevision] = [
        OpinionRevision(replace(opinion, confidence=0.1), replace(opinion, confidence=0.2)),
        ProfileRevision(replace(PROFILE, background="old"), replace(PROFILE, background="new")),
    ]
    for revision in revisions:
        current = OpinionRevision(opinion, replace(opinion, confidence=0.9))
        with pytest.raises(RevisionConflictError):
            store.add_facts("b", [fact("1")], [], [], [revision, *([] if revision is revisions[0] else [current])])
    assert [(each.fact_id, each.confidence) for each in store.list_page("b", "", 9)] == [("o", 0.5)]
    assert store.get_profile("b") == PROFILE


def test_the_same_opinion_is_held_once(open_memory: OpenMemory) -> None:
    memory = open_memory()
    first, second = (
        memory.reflect("b", "What about Alice?", options=RecallOptions(asked_at=asked_at)).new_opinions[0]
        for asked_at in (NOW, datetime(2024, 6, 1, tzinfo=UTC))
    )
    (held,) = memory.list_opinions("b")
    assert first.fact_id == second.fact_id == held.fact_id
    assert held.mentioned_at == datetime(2024, 6, 1, tzinfo=UTC)


def test_an_answer_outlives_its_opinions(open_memory: OpenMemory, caplog: pytest.LogCaptureFixture) -> None:
    def refuse(_: Prompt) -> OpinionExtractionResponse:
        raise ModelResponseError("no answer")

    with caplog.at_level(logging.CRITICAL):
        reflection = open_memory(form=refuse).reflect("b", "What about Alice?")
    assert (reflection.answer, reflection.new_opinions, reflection.has_lost_opinions) == ("An answer.", (), True)


def test_a_missed_count_does_not_cost_the_answer(open_memory: OpenMemory, monkeypatch: pytest.MonkeyPatch) -> None:
    def lose(*_: object) -> None:
        raise StoreError("gone")

    memory = open_memory()
    memory.retain("b", say("hello"))
    monkeypatch.setattr(memory.store, "count_access", lose)
    assert memory.recall("b", "Alice", 100)


def test_what_is_forgotten_leaves_the_summaries(open_memory: OpenMemory, store: MemoryStore) -> None:
    memory = open_memory()
    (first,) = memory.retain("b", say("hello")).facts
    assert memory.wait_for_observations(30, "b")
    assert store.list_facts_about("b", first.entity_ids, [Network.OBSERVATION])
    assert memory.delete_facts("b", [first.fact_id]) == 1
    assert memory.wait_for_observations(30, "b")
    assert store.list_page("b", "", 9) == []


def test_only_the_bank_asked_for_is_waited_for(open_memory: OpenMemory) -> None:
    may_go_on = Event()

    def wait(prompt: Prompt) -> ObservationExtractionResponse:
        may_go_on.wait(30)
        return observe(prompt)

    memory = open_memory(observe=wait)
    memory.retain("b", say("hello"))
    assert memory.wait_for_observations(0.01, "another")
    assert not memory.wait_for_observations(0.01, "b")
    may_go_on.set()
    assert memory.wait_for_observations(30, "b")


def test_a_model_out_of_reach_is_asked_once(open_memory: OpenMemory, store: MemoryStore) -> None:
    asked = []

    def refuse(prompt: Prompt) -> ObservationExtractionResponse:
        asked.append(prompt)
        raise ModelUnavailableError("no quota")

    memory = open_memory(observe=refuse)
    store.add_facts("b", [about("1", "x", "y", "z")], [entity("x"), entity("y"), entity("z")], [])
    memory.retain("b", say("hello"))
    assert not memory.wait_for_observations(30, "b")
    assert len(asked) == 1


def test_a_deleted_bank_is_no_failed_refresh(open_memory: OpenMemory, store: MemoryStore) -> None:
    def delete(prompt: Prompt) -> ObservationExtractionResponse:
        store.delete_bank("b")
        return observe(prompt)

    memory = open_memory(observe=delete)
    memory.retain("b", say("hello"))
    assert memory.wait_for_observations(30, "b")


def test_a_summary_without_a_lease_does_not_count_as_fresh(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])
    store.replace_observations("b", "a", [])
    assert [each.entity.entity_id for each in store.claim_stale_entities("b", 9)] == ["a"]


def test_a_late_summary_does_not_replace_a_newer_one(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])
    (late,) = store.claim_stale_entities("b", 9)
    store.add_facts("b", [about("2", "a")], [], [])
    (newer,) = store.claim_stale_entities("b", 9)
    assert store.replace_observations("b", "a", [about("new", "a", network=Network.OBSERVATION)], newer.mentions)
    assert not store.replace_observations("b", "a", [about("old", "a", network=Network.OBSERVATION)], late.mentions)
    assert [each.fact_id for each in store.list_facts_about("b", ["a"], [Network.OBSERVATION])] == ["new"]
    assert store.claim_stale_entities("b", 9) == []


def test_a_new_mention_is_summarized_although_the_last_summary_failed(open_memory: OpenMemory) -> None:
    prompts: list[Prompt] = []

    def fail_once(prompt: Prompt) -> ObservationExtractionResponse:
        prompts.append(prompt)
        if len(prompts) == 1:
            raise ModelResponseError("no")
        return ObservationExtractionResponse()

    memory = open_memory(observe=fail_once)
    memory.retain("b", say("hello"))
    assert not memory.wait_for_observations(30, "b")
    memory.retain("b", say("hello"))
    assert memory.wait_for_observations(30, "b")


def test_a_summary_that_failed_is_written_after_a_restart(open_memory: OpenMemory, store: MemoryStore) -> None:
    before = open_memory(observe=fail)
    before.retain("b", say("hello"))
    assert not before.wait_for_observations(30, "b")
    before.close()
    after = open_memory()
    after.recall("b", "What about Alice?", 100)
    assert after.wait_for_observations(30, "b")
    assert [each.text for each in store.list_page("b", "", 99) if each.network is Network.OBSERVATION] == [
        "Alice talks"
    ]


def test_a_released_lease_can_be_taken_again_but_not_a_newer_one(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])
    (late,) = store.claim_stale_entities("b", 9)
    assert store.claim_stale_entities("b", 9) == []
    store.release_stale_entity("b", "a", late.mentions)
    assert [each.mentions for each in store.claim_stale_entities("b", 9)] == [late.mentions]
    store.add_facts("b", [about("2", "a")], [], [])
    assert len(store.claim_stale_entities("b", 9)) == 1
    store.release_stale_entity("b", "a", late.mentions)
    assert store.claim_stale_entities("b", 9) == []


def about_a(number: int, days_ago: int = 0) -> Fact:
    said = replace(fact(f"{number:04}", text=f"fact {number:04}"), entity_ids=("a",))
    return replace(said, mentioned_at=NOW - timedelta(days=days_ago))


def summed_up(
    store: MemoryStore, scope: SummaryScope = SummaryScope.NEW_FACTS, request_tokens: int = SUMMARY_TOKENS
) -> tuple[OfficialObservationWriter, ScriptedLanguageModel]:
    said = ObservationExtractionResponse.model_validate({"observations": [{"observation": "sums it up"}]})
    return writer(store, said, SummarySettings(scope, request_tokens))


def facts_read(model: ScriptedLanguageModel) -> list[list[int]]:
    return [[int(number) for number in re.findall(r"fact (\d{4})", prompt.user)] for prompt in model.prompts]


def test_a_long_summary_reads_every_new_fact_and_what_was_summed_up(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(150)), entities=[entity("a")])
    refresher, model = summed_up(store)
    assert refresher.refresh_stale("b") == 1
    store.add_facts("b", [about_a(number, days_ago=number) for number in range(150, 280)], [], [])
    store.add_facts("b", [about_a(280, days_ago=999)], [], [])
    assert refresher.refresh_stale("b") == 1
    assert [sorted(numbers) for numbers in facts_read(model)] == [[*range(150)], [*range(150, 281)]]
    assert "sums it up" in model.prompts[1].user


def test_every_fact_is_read_again_however_many_there_are(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(250)), entities=[entity("a")])
    refresher, model = summed_up(store, SummaryScope.EVERY_FACT)
    assert refresher.refresh_stale("b") == 1
    store.add_facts("b", [about_a(250)], [], [])
    assert refresher.refresh_stale("b") == 1
    assert facts_read(model) == [[*range(250)], [*range(251)]]
    assert "sums it up" not in model.prompts[1].user


@pytest.mark.parametrize("scope", list(SummaryScope))
def test_facts_beyond_one_request_are_summed_up_in_parts(store: MemoryStore, scope: SummaryScope) -> None:
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    refresher, model = summed_up(store, scope, request_tokens=600)
    assert refresher.refresh_stale("b") == 1
    parts = facts_read(model)
    assert [number for part in parts for number in part] == [*range(120)]
    assert len(parts) > 2
    assert ["sums it up" in prompt.user for prompt in model.prompts] == [False] + [True] * (len(parts) - 1)
    assert len(store.list_facts_about("b", ["a"], [Network.OBSERVATION])) == 1


def test_no_request_outgrows_its_limit_by_the_summary_it_carries(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    long = ObservationExtractionResponse.model_validate({"observations": [{"observation": "sums it up " * 60}]})
    refresher, model = writer(store, long, SummarySettings(request_tokens=800))
    assert refresher.refresh_stale("b") == 1
    sizes = [WordCounter().count_tokens(f"{prompt.system} {prompt.user}") for prompt in model.prompts]
    assert len(sizes) > 2
    assert max(sizes) <= 800
    assert [number for part in facts_read(model) for number in part] == [*range(120)]


@pytest.mark.parametrize("scope", list(SummaryScope))
def test_a_summary_that_leaves_no_room_for_a_fact_is_set_aside(store: MemoryStore, scope: SummaryScope) -> None:
    """Every fact fits into a request, but not beside this summary. Nothing is lost and no request is too long."""
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    long = ObservationExtractionResponse.model_validate({"observations": [{"observation": "sums it up " * 200}]})
    refresher, model = writer(store, long, SummarySettings(scope, request_tokens=600))
    assert refresher.refresh_stale("b") == 1
    store.add_facts("b", [about_a(120)], [], [])
    before = len(model.prompts)
    assert refresher.refresh_stale("b") == 1
    sizes = [WordCounter().count_tokens(f"{prompt.system} {prompt.user}") for prompt in model.prompts]
    assert max(sizes) <= 600
    assert [number for part in facts_read(model)[:before] for number in part] == [*range(120)]
    assert facts_read(model)[-1][-1] == 120
    assert len(store.list_facts_about("b", ["a"], [Network.OBSERVATION])) > 2


def test_a_long_summary_without_new_facts_asks_nothing(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    refresher, model = summed_up(store)
    refresher.refresh_stale("b")
    store.add_facts("b", [about_a(120)], [], [])
    claimed = refresher.claim_next("b")
    assert claimed is not None
    refresher.refresh_entity("b", claimed.entity, replace(claimed, unread_ids=()))
    assert len(model.prompts) == 1
    assert [each.text for each in store.list_facts_about("b", ["a"], [Network.OBSERVATION])] == ["sums it up"]


def test_a_fact_longer_than_a_request_is_read_whole(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(3)), entities=[entity("a")])
    refresher, model = summed_up(store, SummaryScope.EVERY_FACT, request_tokens=1)
    assert refresher.refresh_stale("b") == 1
    assert facts_read(model) == [[0], [1], [2]]


def test_facts_stored_during_a_long_summary_come_next(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    refresher, model = summed_up(store)
    refresher.refresh_stale("b")
    store.add_facts("b", [about_a(120)], [], [])
    claimed = refresher.claim_next("b")
    assert claimed is not None
    store.add_facts("b", [about_a(121), about_a(122)], [], [])
    refresher.refresh_entity("b", claimed.entity, claimed)
    assert refresher.refresh_stale("b") == 1
    assert facts_read(model)[1:] == [[120], [121, 122]]


def test_a_long_summary_starts_over_after_a_fact_is_deleted(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    refresher, model = summed_up(store)
    refresher.refresh_stale("b")
    store.delete_facts("b", ["0007"])
    store.add_facts("b", [about_a(120)], [], [])
    refresher.refresh_stale("b")
    assert facts_read(model)[1] == [number for number in range(121) if number != 7]


@pytest.mark.parametrize("is_stale", [True, False])
def test_a_loaded_bank_leaves_no_fact_out_of_a_long_summary(store: MemoryStore, tmp_path: Path, is_stale: bool) -> None:
    filled(store, *map(about_a, range(120)), entities=[entity("a")])
    refresher, model = summed_up(store)
    refresher.refresh_stale("b")
    if is_stale:
        store.add_facts("b", [about_a(120)], [], [])
    save_bank(store, "b", tmp_path / "bank")
    load_bank(store, "again", tmp_path / "bank")
    assert refresher.refresh_stale("again") == is_stale
    store.add_facts("again", [about_a(121)], [], [])
    assert refresher.refresh_stale("again") == 1
    assert facts_read(model)[-1] == [121]
    assert not is_stale or 120 in facts_read(model)[1]


def test_writers_at_once_lose_no_fact_of_a_long_summary(store: MemoryStore) -> None:
    filled(store, *map(about_a, range(101)), entities=[entity("a")])
    refresher, model = summed_up(store)
    refresher.refresh_stale("b")
    with ThreadPoolExecutor(8) as threads:
        writes = [threads.submit(store.add_facts, "b", [about_a(number)], [], []) for number in range(101, 201)]
        while not all(write.done() for write in writes):
            refresher.refresh_stale("b")
    refresher.refresh_stale("b")
    assert {number for numbers in facts_read(model)[1:] for number in numbers} == set(range(101, 201))


def test_a_loaded_bank_remembers_which_facts_came_last(store: MemoryStore, tmp_path: Path) -> None:
    filled(store, about("c", "a"), about("a", "a"), entities=[entity("a")])
    store.add_facts("b", [about("b", "a")], [], [])
    save_bank(store, "b", tmp_path / "bank")
    load_bank(store, "again", tmp_path / "bank")
    read = [store.list_facts_about("again", ["a"], [Network.WORLD], limit) for limit in (1, 2)]
    assert [[each.fact_id for each in facts] for facts in read] == [["b"], ["a", "b"]]


def test_banks_loaded_at_the_same_time_get_in_no_ones_way(tmp_path: Path, store: MemoryStore) -> None:
    path = tmp_path / "bank"
    save_bank(filled(InProcessMemoryStore(), fact("1"), about("2", "a"), entities=[entity("a")]), "b", path)

    def load(_: int) -> bool:
        try:
            return load_bank(store, "copy", path) == 2
        except InvalidArgumentError:
            return False

    with ThreadPoolExecutor(6) as threads:
        assert sum(threads.map(load, range(6))) == 1
    assert len(store.list_page("copy", "", 9)) == 2


def test_a_bank_saved_while_it_grows_can_be_loaded(tmp_path: Path, store: MemoryStore) -> None:
    filled(store, about("0", "e0"), entities=[entity("e0")])
    is_done = Event()

    def grow() -> None:
        number = 0
        while not is_done.is_set() and number < 400:
            number += 1
            store.add_facts("b", [about(f"{number}", f"e{number}")], [entity(f"e{number}")], [])

    growing = Thread(target=grow)
    growing.start()
    try:
        for turn in range(5):
            count = save_bank(store, "b", tmp_path / "bank")
            assert load_bank(InProcessMemoryStore(), f"copy{turn}", tmp_path / "bank") == count
    finally:
        is_done.set()
        growing.join()


def test_a_fact_forgotten_during_a_search_has_no_links(store: MemoryStore) -> None:
    filled(store, fact("1"), fact("2"))
    assert {link.target_id for link in store.list_links(SearchScope("b", Network.WORLD), ["gone", "1"], 9)} == {"2"}


def test_a_small_bank_is_found_beside_a_large_one(pool: ConnectionPool) -> None:
    large = PostgresMemoryStore(pool)
    filled(large, *(fact(f"{number}", (1, number / 1000, 0, 0)) for number in range(400)))
    large.save_profile("small", PROFILE)
    large.add_facts("small", [fact("far", (0, 0, 0, 1)), fact("farther", (-1, 0, 0, 0))], [], [])
    options = f"{pool.kwargs['options']} -c hnsw.max_scan_tuples=1 -c enable_sort=off -c enable_seqscan=off"
    options += " -c enable_bitmapscan=off -c enable_incremental_sort=off"
    with ConnectionPool(pool.conninfo, kwargs={"options": options}, open=True, min_size=1, max_size=1) as hurried:
        found = PostgresMemoryStore(hurried).search_by_similarity(
            SearchScope("small", Network.WORLD), np.array([1, 0, 0, 0], np.float32), 5
        )
    assert [each.fact.fact_id for each in found] == ["far", "farther"]


def test_a_question_brings_its_date_along(open_memory: OpenMemory) -> None:
    prompts: list[Prompt] = []

    def answer(prompt: Prompt) -> str:
        prompts.append(prompt)
        return "An answer."

    memory = open_memory(text=answer)
    memory.reflect("b", "What was new last week?", options=RecallOptions(asked_at=NOW))
    assert "What was new last week?\n(asked on Wednesday, May 01, 2024)" in prompts[0].user


@pytest.mark.parametrize(
    "make",
    [
        lambda: GraphSettings(decay=1.0),
        lambda: GraphSettings(temporal_decay_hours=0.0),
        lambda: GraphSettings(semantic_threshold=-0.1),
        lambda: GraphSettings(entry_count=0),
        lambda: OpinionSettings(step=0.0),
        lambda: OpinionSettings(similarity_threshold=1.5),
        lambda: Settings(entity_match_threshold=1.1),
        lambda: Settings(visits={}),
        lambda: Settings(visits=dict.fromkeys(Effort, 0)),
    ],
)
def test_a_setting_out_of_range_is_refused(make: Callable[[], object]) -> None:
    with pytest.raises(InvalidArgumentError):
        make()


def test_a_copy_of_a_missing_bank_is_an_error(store: MemoryStore) -> None:
    with pytest.raises(BankNotFoundError):
        store.copy_bank("none")


def test_what_is_forgotten_during_a_summary_does_not_come_back(store: MemoryStore) -> None:
    filled(store, about("1", "a"), about("2", "a"), entities=[entity("a")])

    def answer(prompt: Prompt) -> ObservationExtractionResponse:
        store.delete_facts("b", ["1"])
        return observe(prompt)

    summarizer, _ = writer(store, answer)
    assert summarizer.refresh_next("b")
    assert store.list_facts_about("b", ["a"], [Network.OBSERVATION]) == []
    assert store.copy_bank("b").stale_entity_ids == {"a"}
    assert summarizer.refresh_next("b")
    assert store.copy_bank("b").stale_entity_ids == frozenset()


def test_links_of_a_small_bank_are_found_beside_a_large_one(pool: ConnectionPool) -> None:
    large = PostgresMemoryStore(pool)
    filled(large, *(fact(f"{number}", (1, number / 1000, 0, 0)) for number in range(400)))
    large.save_profile("small", PROFILE)
    large.add_facts("small", [fact("one", (1, 0, 0, 0)), fact("two", (1, 0.1, 0, 0), hours=999)], [], [])
    options = f"{pool.kwargs['options']} -c hnsw.max_scan_tuples=1 -c enable_sort=off -c enable_seqscan=off"
    options += " -c enable_bitmapscan=off -c enable_incremental_sort=off"
    with ConnectionPool(pool.conninfo, kwargs={"options": options}, open=True, min_size=1, max_size=1) as hurried:
        links = PostgresMemoryStore(hurried).list_links(SearchScope("small", Network.WORLD), ["one"], 5)
    assert {link.target_id for link in links} == {"two"}


def test_a_connection_that_commits_by_itself_still_writes_all_or_nothing(pool: ConnectionPool) -> None:
    kwargs = {**pool.kwargs, "autocommit": True, "row_factory": dict_row}
    with ConnectionPool(pool.conninfo, kwargs=kwargs, open=True, min_size=1) as eager:
        assert migrate(eager, 4) == 3
        store = PostgresMemoryStore(eager)
        filled(store)
        missing = Link("1", "gone", LinkKind.CAUSAL, 1.0, CausalRelation.CAUSES)
        with pytest.raises(InvalidArgumentError):
            store.add_facts("b", [fact("1")], [], [missing])
        assert store.list_facts("b", ["1"]) == []


def test_an_opinion_stored_without_a_confidence_is_still_read_and_revised(pool: ConnectionPool) -> None:
    store = PostgresMemoryStore(pool)
    filled(store, about("o", network=Network.OPINION), about("w"))
    with pool.connection() as connection:  # as version 2 left it
        connection.execute("UPDATE facts SET confidence = NULL")
        connection.execute("UPDATE hindsight_schema SET version = 2")
    migrate(pool, 4)
    opinion, other = store.list_facts("b", ["o", "w"])
    assert (opinion.confidence, other.confidence) == (UNRATED_OPINION_CONFIDENCE, None)
    assert store.revise_opinion("b", opinion, replace(opinion, confidence=0.7))
    assert store.list_facts("b", ["o"])[0].confidence == 0.7


def test_a_database_keeps_to_its_version_and_its_embedding_model(pool: ConnectionPool) -> None:
    migrate(pool, 4, "one@1")
    migrate(pool, 4)
    with pytest.raises(StoreError, match="vectors of one@1, not of two@1"):
        migrate(pool, 4, "two@1")
    with pool.connection() as connection:
        connection.execute("UPDATE hindsight_schema SET version = 99")
    with pytest.raises(StoreError, match="version 99"):
        migrate(pool, 4, "one@1")


def test_a_repeated_opinion_keeps_what_evidence_made_of_it(open_memory: OpenMemory, store: MemoryStore) -> None:
    twice = OpinionExtractionResponse(
        opinions=[FormedOpinion(opinion=text, confidence=0.6, reasoning="") for text in ("I like Al", "i like al")]
    )
    memory = open_memory(form=twice)
    (held,) = memory.reflect("b", "What about Al?").new_opinions
    assert store.revise_opinion("b", held, replace(held, confidence=0.95))
    again = memory.reflect("b", "What about Al?")
    assert not again.has_lost_opinions
    assert [each.confidence for each in again.new_opinions] == [0.95]
    assert [each.fact_id for each in memory.list_opinions("b")] == [held.fact_id]


def test_a_recall_catches_up_on_what_another_process_left(open_memory: OpenMemory, store: MemoryStore) -> None:
    store.save_profile("b", PROFILE)
    store.add_facts("b", [about("1", "x")], [entity("x")], [])
    memory = open_memory()
    memory.recall("b", "Alice", 100)
    assert memory.wait_for_observations(30, "b")
    assert store.copy_bank("b").stale_entity_ids == frozenset()


def test_what_failed_is_reported_until_it_is_made_up_for(open_memory: OpenMemory, store: MemoryStore) -> None:
    is_away = True
    asked = []

    def answer(prompt: Prompt) -> ObservationExtractionResponse:
        asked.append(prompt)
        if is_away:
            raise ModelUnavailableError("no quota")
        return observe(prompt)

    memory = open_memory(observe=answer)
    memory.retain("b", say("hello"))
    assert not memory.wait_for_observations(30, "b")
    memory.recall("b", "Alice", 100)
    assert not memory.wait_for_observations(30, "b")
    assert len(asked) == 1
    is_away = False
    memory.reflect("b", "What about Alice?")
    assert memory.wait_for_observations(30, "b")
    assert store.copy_bank("b").stale_entity_ids == frozenset()


def test_what_failed_and_was_mentioned_again_is_owed_no_longer(open_memory: OpenMemory) -> None:
    is_away = True

    def answer(prompt: Prompt) -> ObservationExtractionResponse:
        if is_away:
            raise ModelResponseError("nonsense")
        return observe(prompt)

    memory = open_memory(observe=answer)
    memory.retain("b", say("hello"))
    assert not memory.wait_for_observations(30, "b")
    is_away = False
    (stale,) = memory.store.copy_bank("b").stale_entity_ids
    memory.store.add_facts("b", [about("again", stale)], [], [])
    memory.recall("b", "Alice", 100)
    assert memory.wait_for_observations(30, "b")


def test_a_fact_that_says_nothing_is_left_out(open_memory: OpenMemory) -> None:
    def answer(prompt: Prompt) -> FactExtractionResponse:
        (told,) = extract(prompt).facts
        silent = told.model_copy(update=dict.fromkeys(("what", "when", "where", "who", "why"), "N/A"))
        because = [{"target_fact_index": index, "relation_type": "caused_by", "strength": 1.0} for index in (0, 2)]
        later = ExtractedFact.model_validate(told.model_dump() | {"causal_relations": because})
        return FactExtractionResponse(facts=[silent, later, told])

    memory = open_memory(extract=answer)
    first, second = memory.retain("b", say("hello")).facts
    assert [link.target_id for link in memory.store.list_causal_links("b", [first.fact_id])] == [second.fact_id]


def test_an_official_retain_outlives_its_observations(
    open_memory: OpenMemory, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def lose(*_: object) -> None:
        raise StoreError("gone")

    memory = open_memory(Settings(fidelity=Fidelity.OFFICIAL))
    monkeypatch.setattr(OfficialObservationWriter, "refresh_like_official", lose)
    with caplog.at_level(logging.CRITICAL):
        assert memory.retain("b", say("hello")).facts


@pytest.mark.parametrize("limit", [0, -1])
def test_a_search_without_room_is_refused(store: MemoryStore, limit: int) -> None:
    filled(store, fact("1"), fact("2"))
    with pytest.raises(InvalidArgumentError, match="limit"):
        store.search_by_similarity(SearchScope("b", Network.WORLD), np.array([1, 0, 0, 0], np.float32), limit)


def test_the_facts_about_an_entity_can_be_bounded(store: MemoryStore) -> None:
    filled(
        store,
        *(replace(about(name, "a"), mentioned_at=NOW - timedelta(days=day)) for day, name in enumerate("cab")),
        entities=[entity("a")],
    )
    read = [store.list_facts_about("b", ["a"], [Network.WORLD], limit) for limit in (2, 9, None)]
    assert [[each.fact_id for each in facts] for facts in read] == [["b", "a"], ["b", "a", "c"], ["b", "a", "c"]]
    with pytest.raises(InvalidArgumentError, match="limit"):
        store.list_facts_about("b", ["a"], [Network.WORLD], 0)


def test_concurrent_workers_skip_locked_entities_and_claim_each_once(store: MemoryStore) -> None:
    names = [f"e{number}" for number in range(24)]
    filled(store, about("1", *names), entities=[entity(name) for name in names])

    def claim_all(_: int) -> list[str]:
        claimed: list[str] = []
        while stale := store.claim_stale_entities("b", 1):
            claimed += [each.entity.entity_id for each in stale]
        return claimed

    with ThreadPoolExecutor(4) as workers:
        claimed = [name for each in workers.map(claim_all, range(4)) for name in each]
    # A worker may find every free entity locked and stop early, so the last ones can be left for the next refresh.
    assert len(claimed) == len(set(claimed))
    assert sorted(claimed + claim_all(0)) == sorted(names)


def test_concurrent_evidence_in_conflict_is_judged_again_and_never_lost(
    open_memory: OpenMemory, store: MemoryStore
) -> None:
    memory = open_memory(Settings(opinions=OpinionSettings(similarity_threshold=0.0)))
    (held,) = memory.reflect("b", "What about Alice?").new_opinions
    assert store.revise_opinion("b", held, replace(held, confidence=0.1))
    with ThreadPoolExecutor(4) as callers:
        outcomes = list(callers.map(lambda number: memory.retain("b", say(f"kind {number}")), range(4)))
    assert all(outcome.revised_opinions for outcome in outcomes)
    (moved,) = memory.list_opinions("b")
    assert moved.confidence == pytest.approx(0.1 + 4 * OpinionSettings().step)


def test_a_new_mention_after_a_failure_is_summarized_once(open_memory: OpenMemory) -> None:
    asked = []

    def answer(prompt: Prompt) -> ObservationExtractionResponse:
        asked.append(prompt)
        if len(asked) == 1:
            raise ModelResponseError("once")
        return observe(prompt)

    memory = open_memory(observe=answer)
    for said in ("hello", "good morning"):
        memory.retain("b", say(said))
        memory.wait_for_observations(30, "b")
    assert len(asked) == 2
