"""Models that run on this machine. They need the `models` extra."""

import re
from collections.abc import Sequence
from datetime import datetime, time, timedelta
from threading import Lock
from typing import Final

import numpy as np
import tiktoken

from hindsight_memory.core.checks import checked, require_aware
from hindsight_memory.core.config import EMBEDDING_MODEL, MODEL_REVISIONS, RERANKER_MODEL, TEMPORAL_FALLBACK_MODEL
from hindsight_memory.core.errors import HindsightError
from hindsight_memory.core.records import DateRange, Embedding

__all__ = ["CrossEncoderReranker", "SentenceEmbedder", "TiktokenCounter", "TranslatingDateRangeModel"]


_MISSING_EXTRA: Final = "local models need: pip install 'hindsight-memory[models]'"

_RANGE: Final = re.compile(r"(\d{4}-\d{2}-\d{2})\s+to\s+(\d{4}-\d{2}-\d{2})")
_RANGE_TOKENS: Final = 30  # [official] hindsight-api/hindsight_api/engine/query_analyzer.py@fcea8af
_RANGE_BEAMS: Final = 3  # [official] the same file
_SATURDAY: Final = 5  # [std] datetime.weekday()


@checked
class SentenceEmbedder:
    """A sentence-transformers model."""

    def __init__(self, model_name: str = EMBEDDING_MODEL) -> None:
        """Load the model.

        Args:
            model_name: The model to load. The default ones are pinned to one revision.

        """
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise HindsightError(_MISSING_EXTRA) from error
        self._model = SentenceTransformer(model_name, revision=MODEL_REVISIONS.get(model_name))
        self._model_name = "@".join(filter(None, (model_name, MODEL_REVISIONS.get(model_name))))
        self._lock = Lock()  # the tokenizer must not be used by two threads at once

    @property
    def model_name(self) -> str:
        """The model, with its revision if it is pinned."""
        return self._model_name

    @property
    def dimension(self) -> int:
        """Number of components of every vector."""
        return int(self._model.get_embedding_dimension() or 0)

    def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
        """Embed texts in order.

        Args:
            texts: The texts.

        Returns:
            One unit vector per text.

        """
        if not texts:
            return []
        with self._lock:
            vectors = self._model.encode(list(texts), normalize_embeddings=True, show_progress_bar=False)
        return list(np.asarray(vectors, dtype=np.float32))


@checked
class CrossEncoderReranker:
    """The cross-encoder the paper names (§4.2.4)."""

    def __init__(self, model_name: str = RERANKER_MODEL) -> None:
        """Load the model.

        Args:
            model_name: The model to load. The default ones are pinned to one revision.

        """
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as error:
            raise HindsightError(_MISSING_EXTRA) from error
        self._model = CrossEncoder(model_name, revision=MODEL_REVISIONS.get(model_name))
        self._lock = Lock()

    def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
        """Score how relevant each text is to the query.

        Args:
            query: The query.
            texts: The candidate texts.

        Returns:
            One score per text.

        """
        if not texts:
            return []
        with self._lock:
            scores = self._model.predict([(query, text) for text in texts], show_progress_bar=False)
        return [float(score) for score in scores]


@checked
class TranslatingDateRangeModel:
    """The sequence-to-sequence model that turns a query into a date range (§4.2.2)."""

    def __init__(self, model_name: str = TEMPORAL_FALLBACK_MODEL) -> None:
        """Load the model.

        Args:
            model_name: The model to load. The default ones are pinned to one revision.

        """
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        except ImportError as error:
            raise HindsightError(_MISSING_EXTRA) from error
        self._tokenizer = AutoTokenizer.from_pretrained(model_name, revision=MODEL_REVISIONS.get(model_name))
        self._model = AutoModelForSeq2SeqLM.from_pretrained(model_name, revision=MODEL_REVISIONS.get(model_name))
        self._lock = Lock()

    def predict_range(self, query: str, now: datetime) -> DateRange | None:
        """Read the period a query asks about.

        Args:
            query: The query.
            now: The moment relative expressions refer to.

        Returns:
            The period, or None when the model writes no valid one.

        Raises:
            InvalidArgumentError: `now` has no time zone.

        """
        require_aware("now", now)
        request = _range_request(query, now)
        with self._lock:
            tokens = self._tokenizer(request, return_tensors="pt", truncation=True)
            written = self._model.generate(
                **tokens, max_new_tokens=_RANGE_TOKENS, num_beams=_RANGE_BEAMS, do_sample=False
            )
            (text,) = self._tokenizer.batch_decode(written, skip_special_tokens=True)
        return _read_range(text, now)


@checked
class TiktokenCounter:
    """Counts tokens with a tiktoken encoding."""

    def __init__(self, encoding_name: str = "cl100k_base") -> None:
        """Load the encoding.

        Args:
            encoding_name: The encoding.

        """
        self._encoding = tiktoken.get_encoding(encoding_name)

    def count_tokens(self, text: str) -> int:
        """Count the tokens of a text.

        Args:
            text: The text.

        Returns:
            The number of tokens.

        """
        return len(self._encoding.encode(text, disallowed_special=()))


def _read_range(text: str, now: datetime) -> DateRange | None:
    """Read `YYYY-MM-DD to YYYY-MM-DD`. Anything else is no period."""
    found = _RANGE.search(text)
    if found is None:
        return None
    try:
        first, last = (datetime.fromisoformat(day) for day in found.groups())
    except ValueError:
        return None
    if last < first:
        return None
    return DateRange(first.replace(tzinfo=now.tzinfo), datetime.combine(last, time.max, now.tzinfo))


def _range_request(query: str, now: datetime) -> str:
    """Ask for a range with a few examples, in the words of the official code."""
    today = now.date()
    yesterday = today - timedelta(days=1)
    saturday = today - timedelta(days=(today.weekday() - _SATURDAY) % 7 or 7)  # [std] days in a week
    # [official] hindsight-api/hindsight_api/engine/query_analyzer.py@fcea8af
    return f"""Today is {today}. Extract date range or "none".

June 2024 = 2024-06-01 to 2024-06-30
yesterday = {yesterday} to {yesterday}
last Saturday = {saturday} to {saturday}
what is the weather = none
{query} ="""
