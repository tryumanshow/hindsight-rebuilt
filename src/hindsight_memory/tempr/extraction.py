"""Turns a conversation into narrative facts (§4.1.2)."""

import re
from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final

from hindsight_memory.core.checks import checked, require_aware, require_text
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import CausalRelation, DateRange, Network, dated_text
from hindsight_memory.graph.entity_resolution import Mention
from hindsight_memory.prompting.prompts import fact_extraction_prompt
from hindsight_memory.prompting.schemas import ExtractedEntity, ExtractedFact, FactExtractionResponse

__all__ = ["Conversation", "FactExtractor", "NarrativeFact", "embedding_text", "list_mentions"]


_NETWORKS: Final = {
    "world": Network.WORLD,
    "experience": Network.EXPERIENCE,
    "opinion": Network.OPINION,
}
_YEAR_MONTH: Final = re.compile(r"(?P<year>\d{4})(?:-(?P<month>\d{2}))?")


@checked
@dataclass(frozen=True, slots=True)
class Conversation:
    """One conversation or document to remember."""

    transcript: str
    mentioned_at: datetime
    context: str = ""

    def __post_init__(self) -> None:
        """Check what the prompt is built from.

        Raises:
            InvalidArgumentError: The transcript is blank or `mentioned_at` has no time zone.

        """
        require_text("transcript", self.transcript)
        require_aware("mentioned_at", self.mentioned_at)


@checked
@dataclass(frozen=True, slots=True)
class NarrativeFact:
    """A self-contained fact before it is embedded, linked and stored.

    `causes` names other facts of the same conversation by position. `strengths` is what the model gave for each. A
    causal link has the weight 1.0 in the paper, whatever its strength.
    """

    text: str
    network: Network
    mentioned_at: datetime
    occurred: DateRange | None = None
    mentions: tuple[Mention, ...] = ()
    causes: tuple[tuple[int, CausalRelation], ...] = ()
    strengths: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        """Check that every strength belongs to a cause.

        Raises:
            InvalidArgumentError: There are strengths, but not one per cause.

        """
        if self.strengths and len(self.strengths) != len(self.causes):
            raise InvalidArgumentError(f"strengths must have {len(self.causes)} numbers, one per cause")


@checked
class FactExtractor:
    """Extracts facts from a whole conversation in one call."""

    def __init__(self, model: LanguageModel) -> None:
        """Create an extractor.

        Args:
            model: Reads the conversation.

        """
        self._model = model

    def extract_facts(self, conversation: Conversation) -> list[NarrativeFact]:
        """Extract the facts of a conversation.

        Args:
            conversation: The conversation.

        Returns:
            The facts in the order the model gave them. Causes point to positions in this list.

        Raises:
            ModelResponseError: The model never gave a usable answer.

        """
        prompt = fact_extraction_prompt(conversation.transcript, conversation.mentioned_at, conversation.context)
        answers = self._model.write_structured(prompt, FactExtractionResponse).facts
        return self._read_answers(answers, conversation.mentioned_at)

    def _read_answers(
        self, answers: Sequence[ExtractedFact], mentioned_at: datetime, first: int = 0
    ) -> list[NarrativeFact]:
        """Turn answers into facts, the first of them at the given position.

        A fact that says nothing is left out, and the causes count without it.
        """
        said = [index for index, answer in enumerate(answers) if _compose_text(answer).strip()]
        positions = {index: position for position, index in enumerate(said, start=first)}
        found = []
        for index in said:
            answer = answers[index]
            causes = [
                cause
                for cause in answer.causal_relations or ()
                if cause.target_fact_index in positions and cause.target_fact_index != index
            ]
            found.append(
                NarrativeFact(
                    text=_compose_text(answer),
                    network=_NETWORKS[answer.fact_type],
                    mentioned_at=mentioned_at,
                    occurred=_read_occurrence(answer, mentioned_at),
                    mentions=list_mentions(answer.entities or (), mentioned_at),
                    causes=tuple((positions[cause.target_fact_index], cause.relation_type) for cause in causes),
                    strengths=tuple(cause.strength for cause in causes),
                )
            )
        return found


@checked
def embedding_text(fact: NarrativeFact) -> str:
    """Put a readable date in front of a fact before it is embedded.

    Args:
        fact: The fact.

    Returns:
        The text to embed. The stored text stays as it was.

    """
    return dated_text(fact.text, fact.occurred, fact.mentioned_at)


@checked
def list_mentions(entities: Sequence[ExtractedEntity], seen_at: datetime) -> tuple[Mention, ...]:
    """List each named entity once, with the other names beside it.

    Args:
        entities: The entities of one text, as the model gave them.
        seen_at: When they were mentioned.

    Returns:
        One mention per name, ignoring case and blank names.

    """
    named = {entity.text.strip().casefold(): entity for entity in entities if entity.text.strip()}
    names = {key: entity.text.strip() for key, entity in named.items()}
    return tuple(
        Mention(names[key], entity.entity_type, seen_at, frozenset(names[other] for other in names if other != key))
        for key, entity in named.items()
    )


def _compose_text(answer: ExtractedFact) -> str:
    """Join the dimensions the model could fill in."""
    dimensions = (("", answer.what), ("When: ", answer.when), ("Where: ", answer.where), ("Involving: ", answer.who))
    parts = [label + text.strip() for label, text in (*dimensions, ("", answer.why)) if _is_filled_in(text)]
    return " | ".join(parts)


def _is_filled_in(text: str) -> bool:
    """Tell an answer from the "N/A" the prompt asks for when there is none."""
    return text.strip().upper() not in {"", "N/A"}


def _read_occurrence(answer: ExtractedFact, mentioned_at: datetime) -> DateRange | None:
    """Read the range the model gave. A fact with only one usable time happened at that moment."""
    first, last = answer.occurred_start or answer.occurred_end, answer.occurred_end or answer.occurred_start
    start = _read_time(first, mentioned_at) or _read_time(last, mentioned_at)
    if start is None:
        return None
    end = _read_time(last, mentioned_at, is_end=True) or _read_time(first, mentioned_at, is_end=True)
    return DateRange(start, end if end and end >= start else start)


def _read_time(text: str | None, mentioned_at: datetime, is_end: bool = False) -> datetime | None:
    """Read an ISO time, in the time zone of the conversation unless it names one. "2024-03" is a whole month."""
    try:
        if month := _YEAR_MONTH.fullmatch(text or ""):
            # [std] a year ends with month 12
            year, number = int(month["year"]), int(month["month"] or (12 if is_end else 1))
            moment = datetime(year, number, monthrange(year, number)[1] if is_end else 1)
        else:
            moment = datetime.fromisoformat(text or "")
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=mentioned_at.tzinfo or UTC)
