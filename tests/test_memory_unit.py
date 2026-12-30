"""The whole memory, on every store, with scripted models."""

import logging
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Event

import pytest
import store_fixtures

from hindsight_memory.core.config import Fidelity, OpinionSettings, Settings
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import InvalidArgumentError, MemoryClosedError, ModelResponseError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Embedding, Network
from hindsight_memory.engine.memory import HindsightMemory
from hindsight_memory.official import memory as official
from hindsight_memory.official.prompting.schemas import OfficialRevision
from hindsight_memory.prompting.schemas import (
    Assessment,
    AssessmentResponse,
    EvidenceAssessment,
    ExtractedEntity,
    ExtractedFact,
    FactExtractionResponse,
    FormedOpinion,
    ObservationExtractionResponse,
    ObservationStatement,
    OpinionExtractionResponse,
)
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.tempr.extraction import Conversation
from hindsight_memory.tempr.retrieval import RecallOptions, RecallTools
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

pool = store_fixtures.pool
store = store_fixtures.store

NOW = datetime(2024, 5, 1, tzinfo=UTC)
FORMED = OpinionExtractionResponse(opinions=[FormedOpinion(opinion="I like Alice", confidence=0.8, reasoning="kind")])
HELPS = AssessmentResponse(assessments=[EvidenceAssessment(fact_index=0, assessment=Assessment.REINFORCE)])
Open = Callable[..., HindsightMemory]


def extract(prompt: Prompt) -> FactExtractionResponse:
    """Make one fact about Alice out of the last line of the transcript."""
    said = prompt.user.split("Alice said ")[-1].split(".")[0]
    fact = ExtractedFact(
        what=f"Alice said {said}",
        when="N/A",
        where="N/A",
        who="N/A",
        why="N/A",
        fact_type="world",
        entities=[ExtractedEntity(text="Alice", type="PERSON")],
    )
    return FactExtractionResponse(facts=[fact])


def observe(_: Prompt) -> ObservationExtractionResponse:
    return ObservationExtractionResponse(observations=[ObservationStatement(observation="Alice talks")])


def say(text: str) -> Conversation:
    return Conversation(f"Alice said {text}.", NOW)


@pytest.fixture
def open_memory(store: MemoryStore) -> Iterator[Open]:
    """Open memories on the store and close them afterwards."""
    opened: list[HindsightMemory] = []

    def open_one(settings: Settings | None = None, **answers: object) -> HindsightMemory:
        script = {
            FactExtractionResponse: answers.get("extract", extract),
            ObservationExtractionResponse: answers.get("observe", observe),
            OpinionExtractionResponse: answers.get("form", FORMED),
            AssessmentResponse: answers.get("assess", HELPS),
            OfficialRevision: OfficialRevision(action="keep", reasoning="", new_confidence=0.95),
        }
        tools = RecallTools(
            answers.get("embedder", WordEmbedder(4)), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: NOW
        )
        kind = (
            official.OfficialHindsightMemory if settings and settings.fidelity is Fidelity.OFFICIAL else HindsightMemory
        )
        memory = kind(store, ScriptedLanguageModel(answers.get("text", "An answer."), script), tools, settings)  # type: ignore[arg-type]
        memory.set_profile("b", BankProfile("Marvin"))
        opened.append(memory)
        return memory

    yield open_one
    for memory in opened:
        memory.close()


def test_what_is_retained_is_recalled_and_observed(open_memory: Open) -> None:
    memory = open_memory()
    (fact,) = memory.retain("b", say("hello")).facts
    assert memory.wait_for_observations(30)
    found = memory.recall("b", "What did Alice say?", 100)
    assert {ranked.fact.network for ranked in found} == {Network.WORLD, Network.OBSERVATION}
    assert fact.fact_id in {ranked.fact.fact_id for ranked in found}
    assert memory.store.list_facts("b", [fact.fact_id])[0].access_count == 1


def test_reflect_remembers_its_opinions(open_memory: Open) -> None:
    memory = open_memory()
    memory.retain("b", say("hello"))
    asked_at = datetime(2024, 4, 1, tzinfo=UTC)
    reflection = memory.reflect("b", "What about Alice?", options=RecallOptions(asked_at=asked_at))
    (opinion,) = reflection.new_opinions
    assert (reflection.answer, opinion.text, opinion.confidence) == ("An answer.", "I like Alice", 0.8)
    assert opinion.mentioned_at == asked_at
    assert [each.fact_id for each in memory.list_opinions("b")] == [opinion.fact_id]


def test_a_failed_extraction_stores_nothing(open_memory: Open) -> None:
    def fail(_: Prompt) -> FactExtractionResponse:
        raise ModelResponseError("no answer")

    memory = open_memory(extract=fail)
    with pytest.raises(ModelResponseError):
        memory.retain("b", say("hello"), background="I am new")
    assert memory.store.list_page("b", "", 10) == []
    assert memory.get_profile("b") == BankProfile("Marvin")


def test_a_failed_observation_is_reported_and_made_later(open_memory: Open, caplog: pytest.LogCaptureFixture) -> None:
    def fail(_: Prompt) -> ObservationExtractionResponse:
        raise ModelResponseError("no answer")

    memory = open_memory(observe=fail)
    with caplog.at_level(logging.CRITICAL):
        memory.retain("b", say("hello"))
        assert not memory.wait_for_observations(30)
    assert len(memory.recall("b", "Alice", 100)) == 1


def test_retain_does_not_wait_for_observations(open_memory: Open) -> None:
    may_go_on = Event()

    def wait(prompt: Prompt) -> ObservationExtractionResponse:
        may_go_on.wait(30)
        return observe(prompt)

    memory = open_memory(observe=wait)
    memory.retain("b", say("hello"))
    assert not memory.wait_for_observations(0.01)
    may_go_on.set()
    assert memory.wait_for_observations(30)


def test_retains_and_recalls_at_the_same_time_lose_nothing(open_memory: Open) -> None:
    memory = open_memory()
    numbers = range(24)

    def use(number: int) -> int:
        memory.retain("b", say(f"number{number}"))
        return len(memory.recall("b", f"number{number}", 1000))

    with ThreadPoolExecutor(8) as threads:
        assert all(threads.map(use, numbers))
    assert memory.wait_for_observations(60)
    facts = memory.store.list_page("b", "", 100)
    assert sum(fact.network is Network.WORLD for fact in facts) == len(numbers)
    assert len({entity for fact in facts for entity in fact.entity_ids}) == 1


def test_a_budget_limits_what_is_recalled(open_memory: Open) -> None:
    memory = open_memory()
    for number in range(5):
        memory.retain("b", say(f"number{number}"))
    counter = WordCounter()
    found = memory.recall("b", "Alice", 9)
    assert 0 < sum(counter.count_tokens(ranked.fact.text) for ranked in found) <= 9


@pytest.mark.parametrize("budget", [0, -1])
def test_prod_validation_a_wrong_budget_is_refused(open_memory: Open, budget: int) -> None:
    with pytest.raises(InvalidArgumentError, match="token_budget"):
        open_memory().recall("b", "Alice", budget)


def test_a_memory_can_be_closed_twice(open_memory: Open) -> None:
    memory = open_memory()
    memory.retain("b", say("hello"))
    memory.close()
    memory.close()


def test_creating_a_bank_again_keeps_what_its_agent_has_learned(open_memory: Open) -> None:
    """An application creates its bank at every start."""
    memory = open_memory(text="I cook")
    assert memory.create_bank("new", BankProfile("Marvin"))
    memory.extend_background("new", "I cook")
    kept = memory.get_profile("new")
    assert kept.background == "I cook"
    assert not memory.create_bank("new", BankProfile("Marvin"))
    assert memory.get_profile("new") == kept


@pytest.mark.parametrize("bank_id", ["", " "])
def test_a_bank_needs_a_name(open_memory: Open, bank_id: str) -> None:
    with pytest.raises(InvalidArgumentError, match="bank_id"):
        open_memory().create_bank(bank_id, BankProfile("Marvin"))


OPERATIONS: dict[str, Callable[[HindsightMemory], object]] = {
    "retain": lambda memory: memory.retain("b", say("goodbye")),
    "recall": lambda memory: memory.recall("b", "Alice", 100),
    "recollect": lambda memory: memory.recollect("b", "Alice", 100),
    "reflect": lambda memory: memory.reflect("b", "Alice?"),
    "set_profile": lambda memory: memory.set_profile("b", BankProfile("Someone else")),
    "create_bank": lambda memory: memory.create_bank("other", BankProfile("Someone else")),
    "get_profile": lambda memory: memory.get_profile("b"),
    "extend_background": lambda memory: memory.extend_background("b", "I cook"),
    "delete_facts": lambda memory: memory.delete_facts("b", ["none"]),
    "list_opinions": lambda memory: memory.list_opinions("b"),
}


@pytest.mark.parametrize("name", OPERATIONS)
def test_every_operation_of_a_closed_memory_fails_in_the_same_way(open_memory: Open, name: str) -> None:
    """None of them changes anything, and what was stored is still in the store."""
    memory = open_memory()
    memory.retain("b", say("hello"))
    memory.close()
    before = memory.store.get_profile("b"), len(memory.store.list_page("b", "", 10))
    with pytest.raises(MemoryClosedError, match="closed"):
        OPERATIONS[name](memory)
    assert (memory.store.get_profile("b"), len(memory.store.list_page("b", "", 10))) == before


def test_a_recall_fails_in_the_same_way_when_the_memory_closes_before_it_searches(open_memory: Open) -> None:
    class ClosingEmbedder(WordEmbedder):
        """Closes the memory while a query is embedded."""

        def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
            memory.close()
            return super().embed_texts(texts)

    memory = open_memory(embedder=ClosingEmbedder(4))
    with pytest.raises(MemoryClosedError, match="closed"):
        memory.recall("b", "Alice", 100)


def test_a_retain_that_is_running_when_the_memory_closes_is_stored(open_memory: Open) -> None:
    """The model has given its answer already."""

    def close_and_extract(prompt: Prompt) -> FactExtractionResponse:
        memory.close()
        return extract(prompt)

    memory = open_memory(extract=close_and_extract)
    (fact,) = memory.retain("b", say("hello")).facts
    assert [each.fact_id for each in memory.store.list_page("b", "", 10)] == [fact.fact_id]


def test_an_answer_that_is_being_written_when_the_memory_closes_is_returned(open_memory: Open) -> None:
    def close_and_answer(_: Prompt) -> str:
        memory.close()
        return "An answer."

    memory = open_memory(text=close_and_answer)
    reflection = memory.reflect("b", "What about Alice?")
    assert (reflection.answer, len(reflection.new_opinions)) == ("An answer.", 1)


@pytest.mark.parametrize("fidelity", Fidelity)
def test_a_retained_fact_moves_the_opinions_about_its_entities(open_memory: Open, fidelity: Fidelity) -> None:
    # [official] hindsight-api/hindsight_api/engine/retain/orchestrator.py:384@fcea8af never reaches this step,
    # because it passes the names of the entities where memory_engine.py:2466 expects objects with a text.
    memory = open_memory(Settings(fidelity=fidelity))
    memory.retain("b", say("hello"))
    memory.reflect("b", "What about Alice?")
    (before,) = memory.list_opinions("b")
    memory.retain("b", say("something kind"))
    (after,) = memory.list_opinions("b")
    assert after.fact_id == before.fact_id
    assert after.confidence == pytest.approx(0.8 + OpinionSettings().step)


@pytest.mark.parametrize("fidelity", Fidelity)
def test_an_opinion_is_stored_as_the_model_formed_it(open_memory: Open, fidelity: Fidelity) -> None:
    # [official] hindsight-api/hindsight_api/engine/retain/fact_storage.py:65@fcea8af stores 1.0 for every opinion.
    # The authors' code also opens an opinion with "I believe that" unless it starts in one of six ways.
    kept = "I like Alice" if fidelity is Fidelity.PAPER else "I believe that i like Alice"
    memory = open_memory(Settings(fidelity=fidelity))
    memory.reflect("b", "What about Alice?")
    (opinion,) = memory.list_opinions("b")
    assert (opinion.text, opinion.confidence) == (kept, 0.8)


def test_an_opinion_knows_every_entity_it_mentions(open_memory: Open) -> None:
    new = ExtractedEntity(text="Rust", entity_type="PRODUCT")
    opinion = FormedOpinion(opinion="I like Alice more than Rust", confidence=0.8, reasoning="kind", entities=[new])
    memory = open_memory(form=OpinionExtractionResponse(opinions=[opinion]))
    memory.retain("b", say("hello"))
    (held,) = memory.reflect("b", "What about Alice?").new_opinions
    names = {each.entity.entity_id: each.entity.name for each in memory.store.list_entities("b")}
    assert sorted(names[entity_id] for entity_id in held.entity_ids) == ["Alice", "Rust"]
