"""Extracts facts piece by piece, as the authors' code does."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from typing import Final, override

from hindsight_memory.core.checks import checked
from hindsight_memory.core.records import DateRange, EntityType
from hindsight_memory.official.config import CHUNK_CHARS, SECONDS_PER_FACT
from hindsight_memory.official.prompting.prompts import fact_extraction_prompt
from hindsight_memory.prompting.schemas import ExtractedFact, FactExtractionResponse
from hindsight_memory.tempr import extraction
from hindsight_memory.tempr.extraction import Conversation, NarrativeFact

__all__ = ["OfficialFactExtractor"]


_BREAKS: Final = ("\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ")


@checked
class OfficialFactExtractor(extraction.FactExtractor):
    """Cuts a conversation into pieces and extracts the facts of each."""

    @override
    def extract_facts(self, conversation: Conversation) -> list[NarrativeFact]:
        """Extract the facts of a conversation.

        Args:
            conversation: The conversation.

        Returns:
            The facts in the order the model gave them, ten seconds apart. Causes point to positions in this list.

        Raises:
            ModelResponseError: The model never gave a usable answer.

        """
        found: list[NarrativeFact] = []
        parts = _split_text(conversation.transcript, CHUNK_CHARS)
        for number, part in enumerate(parts, start=1):
            prompt = fact_extraction_prompt(part, conversation.mentioned_at, conversation.context, (number, len(parts)))
            answers = map(_drop_times, self._model.write_structured(prompt, FactExtractionResponse).facts)
            found += self._read_answers(list(answers), conversation.mentioned_at, len(found))
        return [_space_out(fact, position) for position, fact in enumerate(found)]


def _drop_times(answer: ExtractedFact) -> ExtractedFact:
    """Forget when something happened that is not an event."""
    if answer.fact_kind == "event":
        return answer
    return answer.model_copy(update={"occurred_start": None, "occurred_end": None})


def _space_out(fact: NarrativeFact, position: int) -> NarrativeFact:
    """Forget the types of the entities, and put a fact ten seconds after the one before it."""
    offset = timedelta(seconds=SECONDS_PER_FACT * position)
    return replace(
        fact,
        mentioned_at=fact.mentioned_at + offset,
        occurred=DateRange(fact.occurred.start + offset, fact.occurred.end + offset) if fact.occurred else None,
        mentions=tuple(replace(mention, entity_type=EntityType.OTHER) for mention in fact.mentions),
    )


def _split_text(text: str, limit: int) -> Sequence[str]:
    """Cut a long text at the coarsest break that keeps each piece within the limit."""
    pieces = []
    while len(text) > limit:
        cuts = (text.rfind(mark, 1, limit) for mark in _BREAKS)
        cut = next((position for position in cuts if position > 0), limit)
        pieces.append(text[:cut].strip())
        text = text[cut:].strip()
    return [piece for piece in (*pieces, text) if piece]
