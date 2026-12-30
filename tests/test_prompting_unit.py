"""Every prompt carries what the model needs, and texts cannot change a template."""

import json
from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest
from pydantic import ValidationError

from hindsight_memory.cara.reflection import reflection_prompt
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import DateRange, EntityType, Fact, Network
from hindsight_memory.official.cara import reflection as official_reflection
from hindsight_memory.official.prompting import prompts as official_prompts
from hindsight_memory.prompting.prompts import (
    assessment_prompt,
    background_merge_prompt,
    fact_extraction_prompt,
    first_person_prompt,
    format_facts,
    observation_prompt,
    opinion_formation_prompt,
)
from hindsight_memory.prompting.schemas import ExtractedCause, ExtractedFact, FormedOpinion
from hindsight_memory.prompting.templates import fill_template

NOW = datetime(2024, 6, 9, 15, tzinfo=UTC)


def fact(text: str, **more: object) -> Fact:
    return Fact("f", text, np.ones(2, np.float32), Network.WORLD, NOW, **more)  # type: ignore[arg-type]


def test_blanks_in_a_text_are_not_filled() -> None:
    assert fill_template("{a} {b} {c}", a="{b}", b=r"\1") == r"{b} \1 {c}"


def test_extraction_gives_the_day_the_context_and_the_text() -> None:
    prompt = fact_extraction_prompt("Kim: {hi}", NOW, "phone call")
    assert prompt.user.startswith("Extract facts from text into structured format with FOUR required dimensions")
    assert "Event Date: Sunday, June 09, 2024 (2024-06-09T15:00:00+00:00)\nContext: phone call" in prompt.user
    assert prompt.user.endswith("Text:\nKim: {hi}")
    assert "2-5 comprehensive facts" in prompt.system
    assert "Context: none" in fact_extraction_prompt("x", NOW, "").user


def test_official_extraction_has_the_long_version() -> None:
    prompt = official_prompts.fact_extraction_prompt("x", NOW, "")
    assert "FACT_KIND CLASSIFICATION" in prompt.system
    assert "2 to 5" not in prompt.system + prompt.user


def test_opinions_are_asked_for_with_question_and_answer() -> None:
    paper = opinion_formation_prompt("Q{text}", "A")
    assert "ORIGINAL QUESTION:\nQ{text}\n" in paper.user
    assert "ANSWER PROVIDED:\nA\n" in paper.user
    official = official_prompts.opinion_formation_prompt("Q", "A")
    assert "THIRD-PERSON - DO NOT USE" in official.user
    assert "THIRD-PERSON - DO NOT USE" not in paper.user


def test_observations_name_the_entity() -> None:
    prompt = observation_prompt("Kim", [fact("Kim sings")])
    assert 'facts about "Kim"' in prompt.user
    assert "FACTS ABOUT KIM:\n[" in prompt.user
    assert "Kim sings" in prompt.user
    assert "behavioral profile influence" in prompt.system
    assert "personality influence" in official_prompts.observation_prompt("Kim", []).system


def test_opinions_leave_the_life_of_the_asker_to_the_asker() -> None:
    assert "is not yours" in opinion_formation_prompt("What broke on my car?", "Your GPS did.").system
    assert "is not yours" not in official_prompts.opinion_formation_prompt("Q", "A").system


def test_an_answer_does_not_take_the_asker_for_the_agent() -> None:
    prompt = reflection_prompt(BankProfile("Ava"), "What broke on my car?", [])
    assert '"I" is the person who asks, not you' in prompt.system
    official = official_reflection.reflection_prompt(BankProfile("Ava"), "Q", [])
    assert "the person who asks" not in official.system + official.user


def test_observations_say_nothing_about_what_facts_leave_out() -> None:
    assert "never what they leave out" in observation_prompt("Kim", [fact("Kim sings")]).user
    assert "leave out" not in official_prompts.observation_prompt("Kim", []).user


def test_facts_are_json_with_context_and_time() -> None:
    lines = format_facts([fact('says "hi"', context="call", occurred=DateRange(NOW, NOW)), fact("서울")])
    assert json.loads(lines) == [
        {"text": 'says "hi"', "context": "call", "occurred_start": NOW.isoformat(), "mentioned_at": NOW.isoformat()},
        {"text": "서울", "mentioned_at": NOW.isoformat()},
    ]
    assert "서울" in lines


def test_evidence_is_numbered_from_zero() -> None:
    opinion = replace(fact("I like tea"), network=Network.OPINION, confidence=0.7)
    prompt = assessment_prompt(opinion, [fact("first"), fact("second")])
    assert "0. first\n1. second" in prompt.user
    assert "(confidence 0.70):\nI like tea" in prompt.user


def test_background_prompts() -> None:
    assert first_person_prompt("You are kind").user.endswith("You are kind")
    assert "Current background: (empty)\n" in background_merge_prompt("", "I sing").user
    assert "to add: I sing\n" in background_merge_prompt("I dance", "I sing").user


def test_schemas_reject_what_the_paper_does_not_allow() -> None:
    fields = dict.fromkeys(("what", "when", "where", "who", "why"), "x")
    assert ExtractedFact.model_validate({**fields, "fact_type": "world"}).causal_relations is None
    for broken in ({**fields, "fact_type": "gossip"}, {"what": "x", "fact_type": "world"}):
        with pytest.raises(ValidationError):
            ExtractedFact.model_validate(broken)
    with pytest.raises(ValidationError):
        ExtractedCause.model_validate({"target_fact_index": 0, "relation_type": "hints", "strength": 1})
    for strength in (-0.1, 1.1):
        with pytest.raises(ValidationError):
            ExtractedCause.model_validate({"target_fact_index": 0, "relation_type": "causes", "strength": strength})
    with pytest.raises(ValidationError):
        FormedOpinion(opinion="I think so", confidence=1.2, reasoning="")


@pytest.mark.parametrize(
    "instruction",
    [
        "Resolve every pronoun",
        "Turn relative times",
        "No relative time may stay in any field",
        "Say who did or said what",
        "Keep the reasons",
        'fact_type "world"',
        "Write it in the first person",
        'fact_type "opinion"',
        'fact_kind "event"',
        "PERSON, ORGANIZATION, LOCATION, PRODUCT, CONCEPT or OTHER",
        "2-5 comprehensive facts",
        "what every line says has to be in one of the facts",
        "keeps the flow of the exchange",
        "causes, is caused by, enables or prevents",
    ],
)
def test_the_extraction_steps_reach_the_model(instruction: str) -> None:
    assert instruction in fact_extraction_prompt("Kim: hi", NOW, "").system


def test_the_observer_is_told_to_stay_neutral() -> None:
    prompt = observation_prompt("Kim", [fact("Kim sails")])
    assert "without opinions or behavioral profile influence" in prompt.system
    assert "Be objective" in prompt.user


def test_a_refinement_may_reword_an_opinion() -> None:
    opinion = replace(fact("I like tea"), network=Network.OPINION, confidence=0.7)
    assert "contradicts the opinion or refines it" in assessment_prompt(opinion, [fact("first")]).user


def test_a_merge_follows_the_rules() -> None:
    request = background_merge_prompt("I sail.", "I bake.").user
    for rule in (
        "in favor of the NEW information when appropriate",
        "Keep additions",
        "FIRST PERSON",
        "under 500 characters",
    ):
        assert rule in request


def test_the_model_is_shown_the_schema_of_the_paper() -> None:
    shown = ExtractedFact.model_json_schema()
    assert shown["properties"]["fact_type"]["enum"] == ["world", "experience", "opinion"]
    assert "strength" in ExtractedCause.model_json_schema()["required"]
    said = {"what": "a", "when": "a", "where": "a", "who": "a", "why": "a", "fact_type": "assistant"}
    assert ExtractedFact.model_validate(said).fact_type == "experience"


def test_a_summary_request_says_what_the_entity_is() -> None:
    prompt = observation_prompt("Cody", [fact("Kim drove to Cody")], entity_type=EntityType.LOCATION)
    assert '"Cody" is of the type LOCATION' in prompt.user
    assert 'Do not take "Cody" for either of them' in prompt.user
    assert "LOCATION" not in official_prompts.observation_prompt("Cody", []).user
