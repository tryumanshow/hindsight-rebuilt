"""Summaries of entities, on every store."""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

import pytest
import store_fixtures
from test_store_unit import about, entity, filled

from hindsight_memory.core.config import SUMMARY_UPDATE_FACTS, SummaryScope, SummarySettings
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError
from hindsight_memory.core.records import EntityType, Network
from hindsight_memory.official.tempr import observations as official
from hindsight_memory.prompting.schemas import ObservationExtractionResponse, ObservationStatement
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.tempr.observations import ObservationWriter
from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordCounter, WordEmbedder

pool = store_fixtures.pool
store = store_fixtures.store

NOW = datetime(2024, 5, 1, tzinfo=UTC)


def say(*texts: str) -> ObservationExtractionResponse:
    return ObservationExtractionResponse(observations=[ObservationStatement(observation=text) for text in texts])


def writer(
    store: MemoryStore,
    answer: ObservationExtractionResponse | Callable[[Prompt], ObservationExtractionResponse],
    settings: SummarySettings | None = None,
) -> tuple[ObservationWriter, ScriptedLanguageModel]:
    model = ScriptedLanguageModel(structured_answers={ObservationExtractionResponse: answer})
    return ObservationWriter(store, model, WordEmbedder(4), lambda: NOW, WordCounter(), settings), model


def official_writer(store: MemoryStore, answer: object) -> official.OfficialObservationWriter:
    model = ScriptedLanguageModel(structured_answers={ObservationExtractionResponse: answer})
    return official.OfficialObservationWriter(store, model, WordEmbedder(4), lambda: NOW)


def test_every_stale_entity_is_refreshed_once(store: MemoryStore) -> None:
    filled(store, about("1", "a", "b"), about("2", "a"), entities=[entity("a"), entity("b"), entity("c")])
    refresher, model = writer(store, say("is kind", " "))
    assert refresher.refresh_stale("b") == 2
    assert refresher.refresh_stale("b") == 0
    assert len(model.prompts) == 2
    (seen,) = store.list_facts_about("b", ["b"], [Network.OBSERVATION])
    assert (seen.text, seen.entity_ids, seen.mentioned_at) == ("is kind", ("b",), NOW)


def test_a_mention_during_the_summary_calls_for_another(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])

    def answer(_: Prompt) -> ObservationExtractionResponse:
        if not store.list_facts("b", ["2"]):
            store.add_facts("b", [about("2", "a")], [], [])
        return say("is kind")

    refresher, model = writer(store, answer)
    assert refresher.refresh_stale("b") == 2
    assert len(model.prompts) == 2


def test_observations_go_when_the_last_fact_goes(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])
    refresher, model = writer(store, say("is kind"))
    refresher.refresh_stale("b")
    store.delete_facts("b", ["1"])
    assert refresher.refresh_stale("b") == 1
    assert store.list_facts_about("b", ["a"], [Network.OBSERVATION]) == []
    assert len(model.prompts) == 1


def test_a_failed_summary_keeps_the_old_one(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])
    writer(store, say("is kind"))[0].refresh_stale("b")
    store.add_facts("b", [about("2", "a"), about("3", "z")], [entity("z")], [])

    def fail(_: Prompt) -> ObservationExtractionResponse:
        raise ModelResponseError("no")

    with pytest.raises(ModelResponseError):
        writer(store, fail)[0].refresh_stale("b")
    assert [each.text for each in store.list_facts_about("b", ["a"], [Network.OBSERVATION])] == ["is kind"]
    assert len(store.claim_stale_entities("b", 9)) == 1


def test_an_empty_answer_keeps_what_only_the_old_summary_knows(store: MemoryStore) -> None:
    filled(store, about("0", "a"), entities=[entity("a")])
    writer(store, say("is kind"))[0].refresh_stale("b")
    store.add_facts("b", [about(str(number), "a") for number in range(1, SUMMARY_UPDATE_FACTS + 1)], [], [])
    updating = SummarySettings(SummaryScope.NEW_FACTS)
    assert writer(store, say(), updating)[0].refresh_stale("b") == 1
    assert [each.text for each in store.list_facts_about("b", ["a"], [Network.OBSERVATION])] == ["is kind"]
    assert store.claim_stale_entities("b", 9) == []


def test_an_empty_answer_about_every_fact_leaves_no_summary(store: MemoryStore) -> None:
    filled(store, about("1", "a"), entities=[entity("a")])
    writer(store, say("is kind"))[0].refresh_stale("b")
    store.add_facts("b", [about("2", "a")], [], [])
    writer(store, say())[0].refresh_stale("b")
    assert store.list_facts_about("b", ["a"], [Network.OBSERVATION]) == []


def test_official_summaries_outlive_an_empty_answer(store: MemoryStore) -> None:
    facts = [about(str(number), "a") for number in range(5)]
    filled(store, *facts, entities=[entity("a")])
    official_writer(store, say("is kind")).refresh_like_official("b", facts)
    official_writer(store, say()).refresh_like_official("b", facts)
    assert [each.text for each in store.list_facts_about("b", ["a"], [Network.OBSERVATION])] == ["is kind"]


def test_the_writer_passes_on_the_type_of_the_entity(store: MemoryStore) -> None:
    place = replace(entity("a", "Cody"), entity_type=EntityType.LOCATION)
    filled(store, about("1", "a"), entities=[place])
    refresher, model = writer(store, ObservationExtractionResponse())
    refresher.refresh_entity("b", place)
    assert '"Cody" is of the type LOCATION' in model.prompts[0].user


def test_official_summaries_stop_when_the_model_is_away(store: MemoryStore) -> None:
    facts = [about(str(number), "a", "b") for number in range(5)]
    filled(store, *facts, entities=[entity("a"), entity("b")])
    asked = []

    def answer(prompt: Prompt) -> ObservationExtractionResponse:
        asked.append(prompt)
        raise ModelUnavailableError("no quota")

    official_writer(store, answer).refresh_like_official("b", facts)
    assert len(asked) == 1
