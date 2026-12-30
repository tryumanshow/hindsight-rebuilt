"""What the method needs from the outside: models, a token counter and a clock."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from pydantic import BaseModel

from hindsight_memory.core.checks import checked
from hindsight_memory.core.records import DateRange, Embedding

__all__ = [
    "Clock",
    "DateRangeModel",
    "DateRangeReader",
    "Embedder",
    "LanguageModel",
    "Prompt",
    "Reranker",
    "TokenCounter",
]

type Clock = Callable[[], datetime]


@checked
@dataclass(frozen=True, slots=True)
class Prompt:
    """One request to a language model."""

    system: str
    user: str
    temperature: float | None = None


class LanguageModel(Protocol):
    """A chat model that can answer in free text or in a given schema."""

    def write_text(self, prompt: Prompt) -> str:
        """Answer in free text.

        Args:
            prompt: The request.

        Returns:
            The answer.

        """
        ...

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        """Answer in a schema.

        Args:
            prompt: The request.
            schema: The pydantic model the answer must fit.

        Returns:
            The parsed and validated answer.

        """
        ...


class Embedder(Protocol):
    """Turns texts into unit vectors of one fixed size."""

    @property
    def dimension(self) -> int:
        """Number of components of every vector."""
        ...

    def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
        """Embed texts in order.

        Args:
            texts: The texts.

        Returns:
            One unit vector per text.

        """
        ...


class Reranker(Protocol):
    """A cross-encoder that reads the query and a text together."""

    def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
        """Score how relevant each text is to the query.

        Args:
            query: The query.
            texts: The candidate texts.

        Returns:
            One score per text, higher is more relevant.

        """
        ...


class DateRangeReader(Protocol):
    """Finds the period that a query asks about."""

    def find_range(self, query: str, now: datetime) -> DateRange | None:
        """Find the period a query names.

        Args:
            query: The query.
            now: The moment that "yesterday" and the like refer to. It has a time zone.

        Returns:
            The period, or None when the query names none.

        """
        ...


class DateRangeModel(Protocol):
    """The learned fallback for time expressions that rules cannot read."""

    def predict_range(self, query: str, now: datetime) -> DateRange | None:
        """Read the period a query asks about.

        Args:
            query: The query.
            now: The moment relative expressions refer to.

        Returns:
            The period, or None when the query names none.

        """
        ...


class TokenCounter(Protocol):
    """Counts tokens the way the downstream model is budgeted."""

    def count_tokens(self, text: str) -> int:
        """Count the tokens of a text.

        Args:
            text: The text.

        Returns:
            The number of tokens.

        """
        ...
