"""How opinions move with evidence, on every store."""

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
import store_fixtures
from test_store_unit import about, entity, filled

from hindsight_memory.cara.opinions import JudgedOpinion, OpinionKeeper, form_opinions
from hindsight_memory.core.config import OpinionSettings, Settings
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import StoreError
from hindsight_memory.core.records import Fact, Network
from hindsight_memory.prompting.schemas import (
    Assessment,
    AssessmentResponse,
    EvidenceAssessment,
    FormedOpinion,
    OpinionExtractionResponse,
)
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.testing.fakes import ScriptedLanguageModel, WordEmbedder

pool = store_fixtures.pool
store = store_fixtures.store

SETTINGS = Settings(opinions=OpinionSettings(step=0.01))


def assess(*assessments: Assessment, wording: str | None = None) -> AssessmentResponse:
    each = [EvidenceAssessment(fact_index=index, assessment=one) for index, one in enumerate(assessments)]
    return AssessmentResponse(assessments=each, revised_opinion=wording)


def keeper(store: MemoryStore, answer: AssessmentResponse) -> tuple[OpinionKeeper, ScriptedLanguageModel]:
    model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
    return OpinionKeeper(store, model, WordEmbedder(4), SETTINGS), model


def opinion(fact_id: str = "o", confidence: float = 0.5) -> Fact:
    return replace(about(fact_id, "a", network=Network.OPINION), confidence=confidence)


def confidence_of(store: MemoryStore, fact_id: str = "o") -> float:
    (found,) = store.list_facts("b", [fact_id])
    assert found.confidence is not None
    return found.confidence


def test_concurrent_evidence_is_all_counted(store: MemoryStore) -> None:
    news = [about(f"n{number}", "a") for number in range(16)]
    filled(store, opinion(), *news, entities=[entity("a")])
    reviser, _ = keeper(store, assess(Assessment.REINFORCE))
    with ThreadPoolExecutor(8) as threads:
        assert len(list(threads.map(lambda fact: reviser.reinforce("b", [fact]), news))) == len(news)
    assert confidence_of(store) == pytest.approx(0.5 + 16 * 0.01)


def test_an_opinion_is_assessed_once_for_all_new_facts(store: MemoryStore) -> None:
    filled(store, opinion(), about("1", "a"), about("2", "a"), entities=[entity("a")])
    reviser, model = keeper(store, assess(Assessment.REINFORCE, Assessment.WEAKEN, Assessment.CONTRADICT))
    assert reviser.reinforce("b", store.list_facts("b", ["1", "2"])) == []  # one up, one down, no third fact
    assert len(model.prompts) == 1


def test_a_new_opinion_is_no_evidence_for_itself(store: MemoryStore) -> None:
    filled(store, opinion(), entities=[entity("a")])
    reviser, model = keeper(store, assess(Assessment.REINFORCE))
    assert reviser.reinforce("b", store.list_facts("b", ["o"])) == []
    assert model.prompts == ()


def test_a_contradiction_can_change_the_wording(store: MemoryStore) -> None:
    filled(store, opinion(), about("1", "a"), entities=[entity("a")])
    reviser, _ = keeper(store, assess(Assessment.CONTRADICT, wording="another view"))
    (revised,) = reviser.reinforce("b", store.list_facts("b", ["1"]))
    assert revised.text == "another view"
    assert store.list_facts("b", ["o"])[0].text == "another view"


def test_an_opinion_deleted_meanwhile_is_left_alone(store: MemoryStore) -> None:
    filled(store, opinion(), about("1", "a"), entities=[entity("a")])

    def answer(_: Prompt) -> AssessmentResponse:
        store.delete_facts("b", ["o"])
        return assess(Assessment.REINFORCE)

    model = ScriptedLanguageModel(structured_answers={AssessmentResponse: answer})
    reviser = OpinionKeeper(store, model, WordEmbedder(4), SETTINGS)
    assert reviser.reinforce("b", store.list_facts("b", ["1"])) == []


def test_all_opinions_are_revised_or_none(store: MemoryStore, monkeypatch: pytest.MonkeyPatch) -> None:
    filled(store, opinion("o"), opinion("p"), about("1", "a"), entities=[entity("a")])
    reviser, _ = keeper(store, assess(Assessment.REINFORCE))
    monkeypatch.setattr("hindsight_memory.cara.opinions.WRITE_ATTEMPTS", 1)
    judge = reviser.judge

    def judge_too_late(bank_id: str, news: Sequence[Fact]) -> list[JudgedOpinion]:
        judged = judge(bank_id, news)
        (other,) = store.list_facts("b", ["p"])
        store.revise_opinion("b", other, replace(other, confidence=0.9))
        return judged

    monkeypatch.setattr(reviser, "judge", judge_too_late)
    with pytest.raises(StoreError, match="kept changing"):
        reviser.reinforce("b", store.list_facts("b", ["1"]))
    assert (confidence_of(store, "o"), confidence_of(store, "p")) == (0.5, 0.9)


@pytest.mark.parametrize(
    "said", ["I like Alice", "Python is the best language", "The speaker believes that tea is better"]
)
def test_an_opinion_keeps_the_words_of_the_model(said: str) -> None:
    formed = FormedOpinion(opinion=said, confidence=0.8, reasoning="taste")
    model = ScriptedLanguageModel(
        structured_answers={OpinionExtractionResponse: OpinionExtractionResponse(opinions=[formed])}
    )
    assert [each.opinion for each in form_opinions(model, "Tea or coffee?", "Tea.")] == [said]
