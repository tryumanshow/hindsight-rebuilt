"""What every group of cases needs: how inputs are read and how outputs are written."""

import re
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any

import numpy as np

from hindsight_memory.core.records import DateRange, Embedding

type Args = dict[str, Any]


DIM = 384
BANK = "bank"
NOW = datetime(2024, 6, 19, 12, tzinfo=UTC)
MANY = 10_000


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def span(ends: Sequence[str] | None) -> DateRange | None:
    return DateRange(when(ends[0]), when(ends[1])) if ends else None


def period_of(ends: Sequence[str]) -> DateRange:
    return DateRange(when(ends[0]), when(ends[1]))


def pad(vector: Sequence[float]) -> Embedding:
    return np.array([*vector, *[0.0] * (DIM - len(vector))], dtype=np.float32)


def days(period: DateRange | None) -> list[str | None]:
    return [period.start.date().isoformat(), period.end.date().isoformat()] if period else [None, None]


def tag_of(text: str) -> str | None:
    found = re.search(r"\btag\w+", text)
    return found.group(0) if found else None


def features(text: str, words: dict[str, str]) -> dict[str, bool]:
    return {name: bool(re.search(pattern, text, re.IGNORECASE | re.DOTALL)) for name, pattern in words.items()}


def pick(args: Args, shown: dict[str, Any]) -> dict[str, Any]:
    return {k: shown[k] for k in args["show"]}


def op(
    operations: dict[str, Callable[[Args], Any]], name: str
) -> Callable[[Callable[[Args], Any]], Callable[[Args], Any]]:
    """Enter a function under the name that the cases call it by."""

    def register(function: Callable[[Args], Any]) -> Callable[[Args], Any]:
        operations[name] = function
        return function

    return register
