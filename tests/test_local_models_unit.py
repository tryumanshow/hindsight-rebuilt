"""What the local models are asked and how their answers are read. No weights are loaded."""

import sys
from datetime import UTC, datetime

import pytest

from hindsight_memory.adapters.local_models import (
    CrossEncoderReranker,
    SentenceEmbedder,
    TranslatingDateRangeModel,
    _range_request,
    _read_range,
)
from hindsight_memory.core import config
from hindsight_memory.core.errors import HindsightError
from hindsight_memory.core.records import DateRange

NOW = datetime(2024, 5, 1, 12, tzinfo=UTC)


def test_a_written_range_covers_its_last_day() -> None:
    expected = DateRange(datetime(2024, 4, 1, tzinfo=UTC), datetime(2024, 4, 30, 23, 59, 59, 999999, UTC))
    assert _read_range("2024-04-01 to 2024-04-30", NOW) == expected


@pytest.mark.parametrize("text", ["none", "", "April", "2024-02-30 to 2024-03-01", "2024-04-30 to 2024-04-01"])
def test_anything_else_is_no_period(text: str) -> None:
    assert _read_range(text, NOW) is None


@pytest.mark.parametrize(("day", "saturday"), [(1, "2024-04-27"), (4, "2024-04-27"), (5, "2024-05-04")])
def test_the_examples_are_true_on_the_day_of_the_question(day: int, saturday: str) -> None:
    request = _range_request("When did Ann sail?", datetime(2024, 5, day, tzinfo=UTC))
    assert f"last Saturday = {saturday} to {saturday}" in request
    assert request.endswith("When did Ann sail? =")


def test_the_default_models_are_pinned() -> None:
    defaults = {config.EMBEDDING_MODEL, config.RERANKER_MODEL, config.TEMPORAL_FALLBACK_MODEL}
    assert set(config.MODEL_REVISIONS) == defaults


def test_no_texts_need_no_model() -> None:
    embedder, reranker = object.__new__(SentenceEmbedder), object.__new__(CrossEncoderReranker)  # without weights
    assert embedder.embed_texts([]) == []
    assert reranker.score_texts("When did Ann sail?", []) == []


@pytest.mark.parametrize("kind", [SentenceEmbedder, CrossEncoderReranker, TranslatingDateRangeModel])
def test_a_missing_extra_is_named(kind: type, monkeypatch: pytest.MonkeyPatch) -> None:
    for library in ("sentence_transformers", "transformers"):
        monkeypatch.setitem(sys.modules, library, None)  # an import of it now fails
    with pytest.raises(HindsightError, match="hindsight-memory\\["):
        kind()
