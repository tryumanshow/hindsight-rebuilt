"""Stand-ins for the models that need no network and no weights."""

import re
import zlib
from collections.abc import Callable, Mapping, Sequence

import numpy as np
from pydantic import BaseModel

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import Embedding

__all__ = ["OverlapReranker", "ScriptedLanguageModel", "WordCounter", "WordEmbedder"]


@checked
class ScriptedLanguageModel:
    """Answers each kind of request from a script and remembers every prompt."""

    def __init__(
        self,
        text_answer: str | Callable[[Prompt], str] = "",
        structured_answers: Mapping[type[BaseModel], BaseModel | Callable[[Prompt], BaseModel]] | None = None,
    ) -> None:
        """Create a model.

        Args:
            text_answer: What `write_text` returns, or a function that makes it from the prompt.
            structured_answers: What `write_structured` returns for each schema. An empty answer when missing.

        """
        self._text_answer = text_answer
        self._structured_answers = dict(structured_answers or {})
        self._prompts: list[Prompt] = []

    @property
    def prompts(self) -> tuple[Prompt, ...]:
        """Every prompt so far, oldest first."""
        return tuple(self._prompts)

    def write_text(self, prompt: Prompt) -> str:
        """Return the scripted text.

        Args:
            prompt: The request.

        Returns:
            The text.

        """
        self._prompts.append(prompt)
        return self._text_answer if isinstance(self._text_answer, str) else self._text_answer(prompt)

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        """Return the scripted answer for the schema.

        Args:
            prompt: The request.
            schema: The schema.

        Returns:
            The answer.

        """
        self._prompts.append(prompt)
        answer = self._structured_answers.get(schema) or schema()
        if not isinstance(answer, BaseModel):
            answer = answer(prompt)
        return schema.model_validate(answer.model_dump())


@checked
class WordEmbedder:
    """Gives texts that share words similar vectors."""

    # [ours] enough room that few words share a place
    def __init__(self, dimension: int = 256) -> None:
        """Create an embedder.

        Args:
            dimension: Components of every vector.

        """
        if dimension < 1:
            raise InvalidArgumentError(f"dimension must be positive, not {dimension}")
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        """Number of components of every vector."""
        return self._dimension

    def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
        """Embed texts by hashing their words.

        Args:
            texts: The texts.

        Returns:
            One unit vector per text.

        """
        return [self._embed_text(text) for text in texts]

    def _embed_text(self, text: str) -> Embedding:
        """Count hashed words and scale to length 1. A text without words points along the first axis."""
        counts = np.zeros(self._dimension, dtype=np.float32)
        for word in _words(text):
            counts[zlib.crc32(word.encode()) % self._dimension] += 1
        if not counts.any():
            counts[0] = 1
        return counts / np.linalg.norm(counts)


@checked
class OverlapReranker:
    """Scores a text by the share of the query's words in it."""

    def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
        """Score texts.

        Args:
            query: The query.
            texts: The candidate texts.

        Returns:
            One score per text, from 0 to 1.

        """
        wanted = set(_words(query))
        return [len(wanted & set(_words(text))) / max(len(wanted), 1) for text in texts]


@checked
class WordCounter:
    """Counts words separated by spaces."""

    def count_tokens(self, text: str) -> int:
        """Count the words of a text.

        Args:
            text: The text.

        Returns:
            The number of words.

        """
        return len(text.split())


def _words(text: str) -> list[str]:
    """Split a text into lower-case words."""
    return re.findall(r"\w+", text.casefold())
