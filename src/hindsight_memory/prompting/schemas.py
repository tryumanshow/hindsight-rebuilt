"""Shapes the language model must answer in (Appendix A.5)."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

from hindsight_memory.core.records import CausalRelation, EntityType

__all__ = [
    "Assessment",
    "AssessmentResponse",
    "EvidenceAssessment",
    "ExtractedCause",
    "ExtractedEntity",
    "ExtractedFact",
    "FactExtractionResponse",
    "FormedOpinion",
    "ObservationExtractionResponse",
    "ObservationStatement",
    "OpinionExtractionResponse",
]


class ExtractedEntity(BaseModel):
    """A named entity as it appears in the text."""

    text: str
    entity_type: EntityType = EntityType.OTHER


class ExtractedCause(BaseModel):
    """A causal relation to another fact of the same answer."""

    target_fact_index: int
    relation_type: CausalRelation
    strength: float = Field(ge=0.0, le=1.0)


class ExtractedFact(BaseModel):
    """One narrative fact with its five required dimensions."""

    what: str
    when: str
    where: str
    who: str
    why: str
    # The prompt of the paper speaks of "assistant facts", which its schema calls "experience". The model is shown the
    # schema, and the other word is read as well.
    fact_type: Annotated[
        Literal["world", "experience", "opinion"],
        BeforeValidator(lambda word: "experience" if word == "assistant" else word),
    ]
    fact_kind: Literal["event", "conversation"] = "conversation"
    occurred_start: str | None = None
    occurred_end: str | None = None
    mentioned_at: str | None = None
    entities: list[ExtractedEntity] | None = None
    causal_relations: list[ExtractedCause] | None = None


class FactExtractionResponse(BaseModel):
    """Every fact found in one conversation."""

    facts: list[ExtractedFact] = Field(default_factory=list)


class FormedOpinion(BaseModel):
    """An opinion in the first person with how strongly it is held."""

    opinion: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    # [ours] an opinion of the paper is a tuple with the entities it mentions, which its schema does not ask for
    entities: list[ExtractedEntity] = Field(
        default_factory=list,
        description="Named entities in the opinion",
        exclude_if=lambda entities: not entities,  # an opinion without any is written in the shape of the paper
    )


class OpinionExtractionResponse(BaseModel):
    """Opinions found in an answer."""

    opinions: list[FormedOpinion] = Field(default_factory=list, description="List of opinions extracted from text")


class ObservationStatement(BaseModel):
    """A factual statement about an entity."""

    observation: str


class ObservationExtractionResponse(BaseModel):
    """Statements that summarize an entity."""

    observations: list[ObservationStatement] = Field(
        default_factory=list, description="List of observations about entity"
    )


class Assessment(StrEnum):
    """How a new fact bears on an opinion (§5.5)."""

    REINFORCE = "reinforce"
    WEAKEN = "weaken"
    CONTRADICT = "contradict"
    NEUTRAL = "neutral"


class EvidenceAssessment(BaseModel):
    """The bearing of one numbered fact on the opinion."""

    fact_index: int
    assessment: Assessment


class AssessmentResponse(BaseModel):
    """The bearing of every fact, and a revised wording when the evidence contradicts the opinion."""

    assessments: list[EvidenceAssessment] = Field(default_factory=list)
    revised_opinion: str | None = None
