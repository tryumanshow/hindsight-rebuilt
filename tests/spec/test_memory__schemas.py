"""The shapes of model answers, from appendix A.5."""

import json

import pytest
from helpers_memory import JUNE_8, NOW, extracted, scripted_model, talk
from pydantic import BaseModel, ValidationError

FACT = {
    "what": "Emily got married",
    "when": "Saturday, June 9, 2024",
    "where": "Yosemite",
    "who": "Emily (the user's roommate)",
    "why": "she was happy",
    "fact_type": "world",
    "fact_kind": "event",
}


def test_a_full_fact_is_parsed_field_by_field():
    """Appendix A.5 Structured Output Schemas "Five required dimensions"."""
    from hindsight_memory.core.records import CausalRelation
    from hindsight_memory.prompting.schemas import ExtractedFact

    optional = {
        "occurred_start": "2024-06-09T00:00:00Z",
        "occurred_end": "2024-06-10T00:00:00Z",
        "mentioned_at": "2024-06-11T00:00:00Z",
    }
    causes = [{"target_fact_index": 0, "relation_type": "caused_by", "strength": 0.5}]
    fact = ExtractedFact.model_validate({**FACT, **optional, "causal_relations": causes})
    assert {name: getattr(fact, name) for name in [*FACT, *optional]} == {**FACT, **optional}
    assert fact.causal_relations is not None
    cause = fact.causal_relations[0]
    assert (cause.target_fact_index, cause.relation_type, cause.strength) == (0, CausalRelation.CAUSED_BY, 0.5)


def test_the_structured_fields_may_be_left_out():
    """Appendix A.5 Structured Output Schemas "Optional structured fields"."""
    from hindsight_memory.prompting.schemas import ExtractedFact

    fact = ExtractedFact.model_validate(FACT)
    left_out = [fact.occurred_start, fact.occurred_end, fact.mentioned_at, fact.entities, fact.causal_relations]
    assert left_out == [None] * 5


@pytest.mark.parametrize("field", ["what", "when", "where", "who", "why", "fact_type"])
def test_every_dimension_is_required(field):
    """Appendix A.5 Structured Output Schemas "Five required dimensions"."""
    from hindsight_memory.prompting.schemas import ExtractedFact

    with pytest.raises(ValidationError, match=field):
        ExtractedFact.model_validate({name: value for name, value in FACT.items() if name != field})


@pytest.mark.parametrize("fact_type", ["world", "experience", "opinion"])
def test_the_three_fact_types(fact_type):
    """Appendix A.5 Structured Output Schemas "Five required dimensions" are followed by the classification."""
    from hindsight_memory.prompting.schemas import ExtractedFact

    assert ExtractedFact.model_validate({**FACT, "fact_type": fact_type}).fact_type == fact_type


@pytest.mark.parametrize("relation", ["causes", "caused_by", "enables", "prevents"])
@pytest.mark.parametrize("strength", [0.0, 1.0])
def test_the_four_causal_relations(relation, strength):
    """Appendix A.5 Structured Output Schemas "Index of related fact"."""
    from hindsight_memory.prompting.schemas import ExtractedCause

    cause = ExtractedCause.model_validate({"target_fact_index": 2, "relation_type": relation, "strength": strength})
    assert (cause.target_fact_index, cause.relation_type, cause.strength) == (2, relation, strength)


@pytest.mark.parametrize("kind", ["event", "conversation"])
def test_fact_kind_is_kept(kind):
    """Decided: fact_kind is event or conversation."""
    from hindsight_memory.prompting.schemas import ExtractedFact

    assert ExtractedFact.model_validate({**FACT, "fact_kind": kind}).fact_kind == kind


@pytest.mark.parametrize(
    "wrong",
    [
        {"fact_type": "observation"},
        {"fact_kind": "rumor"},
        {"what": None},
        {"causal_relations": [{"target_fact_index": 0, "relation_type": "blocks", "strength": 0.5}]},
        {"causal_relations": [{"target_fact_index": "first", "relation_type": "causes", "strength": 0.5}]},
    ],
)
def test_a_wrong_value_is_refused(wrong):
    """our decision. Appendix A.5 Structured Output Schemas "reliable parsing and validation". Appendix A.5 Structured Output Schemas "Five required dimensions"."""
    from hindsight_memory.prompting.schemas import FactExtractionResponse

    with pytest.raises(ValidationError, match=next(iter(wrong))):
        FactExtractionResponse.model_validate_json(json.dumps({"facts": [{**FACT, **wrong}]}))


def test_an_opinion_is_parsed_field_by_field():
    """Appendix A.5 Structured Output Schemas "First-person opinion statement"."""
    from hindsight_memory.prompting.schemas import OpinionExtractionResponse

    opinions = [
        {"opinion": "I think Alice is reliable", "confidence": confidence, "reasoning": "she delivers"}
        for confidence in (0.0, 0.85, 1.0)
    ]
    parsed = OpinionExtractionResponse.model_validate_json(json.dumps({"opinions": opinions}))
    assert [opinion.model_dump() for opinion in parsed.opinions] == opinions


@pytest.mark.parametrize("field", ["opinion", "confidence", "reasoning"])
def test_every_opinion_field_is_required(field):
    """Appendix A.5 Structured Output Schemas "Why this opinion was formed"."""
    from hindsight_memory.prompting.schemas import FormedOpinion

    whole = {"opinion": "I think so", "confidence": 0.5, "reasoning": "facts"}
    with pytest.raises(ValidationError, match=field):
        FormedOpinion.model_validate({name: value for name, value in whole.items() if name != field})


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan"), float("inf")])
def test_a_confidence_outside_the_unit_interval_never_gets_in(confidence):
    """Appendix A.5 Structured Output Schemas "First-person opinion statement" with a confidence from 0.0 to 1.0:

    refused or brought inside.
    """
    from hindsight_memory.cara.opinions import form_opinions
    from hindsight_memory.core.errors import HindsightError

    try:
        kept = form_opinions(
            scripted_model(opinions={"An answer.": [("I think so", confidence)]}), "Why?", "An answer."
        )
    except (ValidationError, HindsightError):
        kept = []
    assert all(0 <= opinion.confidence <= 1 for opinion in kept)


def test_an_empty_answer_is_an_empty_list():
    """Appendix A.5 Structured Output Schemas "List of opinions extracted from text". Appendix A.5 Structured Output Schemas "List of observations about entity"."""
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse, OpinionExtractionResponse

    assert OpinionExtractionResponse.model_validate_json("{}").opinions == []
    assert ObservationExtractionResponse.model_validate_json("{}").observations == []


def test_observations_are_parsed_and_need_a_statement():
    """Appendix A.5 Structured Output Schemas "Factual statement about entity"."""
    from hindsight_memory.prompting.schemas import ObservationExtractionResponse

    statement = {"observation": "John works at Google as a software engineer"}
    parsed = ObservationExtractionResponse.model_validate({"observations": [statement]})
    assert [each.observation for each in parsed.observations] == [statement["observation"]]
    with pytest.raises(ValidationError, match="observation"):
        ObservationExtractionResponse.model_validate({"observations": [{}]})


def test_every_structured_answer_is_a_pydantic_model():
    """Appendix A.5 Structured Output Schemas "Pydantic models to enforce structured output"."""
    from hindsight_memory.prompting import schemas

    answers = [
        schemas.FactExtractionResponse,
        schemas.OpinionExtractionResponse,
        schemas.ObservationExtractionResponse,
        schemas.AssessmentResponse,
    ]
    assert all(issubclass(answer, BaseModel) for answer in answers)
    assert set(schemas.FactExtractionResponse.model_json_schema()["properties"]) == {"facts"}


@pytest.mark.parametrize("text", ["", "not json", '{"facts": [{"what": "only this"}]}', '{"facts": "none"}'])
def test_a_broken_answer_is_refused(text):
    """Appendix A.5 Structured Output Schemas "enforce structured output from LLM calls".

    Appendix A.5 Structured Output Schemas "validation of extracted information".
    """
    from hindsight_memory.prompting.schemas import FactExtractionResponse

    with pytest.raises(ValidationError):
        FactExtractionResponse.model_validate_json(text)


def test_extraction_gives_text_time_people_type_and_entities():
    """Extraction Pipeline "structured output containing the narrative text", "participants and their roles"."""
    from hindsight_memory.core.records import EntityType, Network
    from hindsight_memory.prompting.prompts import fact_extraction_prompt
    from hindsight_memory.tempr.extraction import FactExtractor

    wedding = extracted(
        "Emily got married in Yosemite", names=("Emily",), day=JUNE_8, who="Emily (the user's roommate)"
    )
    model = scripted_model(facts={"my roommate Emily": [wedding, extracted("I congratulated her", "experience")]})
    first, second = FactExtractor(model).extract_facts(talk("User: my roommate Emily got married"))
    assert "Emily got married in Yosemite" in first.text
    assert "Emily (the user's roommate)" in first.text
    assert first.occurred is not None
    assert first.occurred.start == JUNE_8
    assert (first.occurred.end - first.occurred.start).total_seconds() == 7200
    assert [(each.name, each.entity_type) for each in first.mentions] == [("Emily", EntityType.PERSON)]
    assert (first.network, second.network) == (Network.WORLD, Network.EXPERIENCE)
    assert (second.occurred, second.mentions, second.causes) == (None, (), ())
    assert first.mentioned_at == second.mentioned_at == NOW
    assert model.prompts == (fact_extraction_prompt("User: my roommate Emily got married", NOW, "a chat"),)


def test_nothing_extracted_is_an_empty_list():
    """Extraction Pipeline "extraction model is prompted" and may find nothing."""
    from hindsight_memory.tempr.extraction import FactExtractor

    assert FactExtractor(scripted_model()).extract_facts(talk("User: hm")) == []
