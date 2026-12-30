"""The structured answers that only the authors' prompts ask for."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["OfficialRevision", "Verdict"]


class OfficialRevision(BaseModel):
    """What the official code asks for instead: the new confidence and wording themselves."""

    action: Literal["keep", "update"]
    reasoning: str
    new_confidence: float = Field(ge=0.0, le=1.0)
    new_opinion_text: str | None = None


class Verdict(BaseModel):
    """What a judge decided about one answer. The model fills in the names that the official judge prompt uses."""

    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    is_correct: bool = Field(alias="correct")
    explanation: str = Field(alias="reasoning")
