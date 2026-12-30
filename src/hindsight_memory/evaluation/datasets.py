"""Reads LongMemEval and LoCoMo files into one shape (§7.1)."""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from hindsight_memory.core.checks import checked
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = ["BenchmarkCase", "BenchmarkQuestion", "BenchmarkSession", "load_locomo", "load_longmemeval"]


_LONGMEMEVAL_TIME: Final = "%Y/%m/%d (%a) %H:%M"
_LOCOMO_TIME: Final = "%I:%M %p on %d %B, %Y"
# [ours] named by what the data asks: 1 needs three pieces of evidence on average and 4 needs one, 2 asks when.
# Table 4 of the paper calls 1 Single-Hop, 3 Multi-Hop and 4 Open Domain, so compare with it by number, not by name.
_LOCOMO_CATEGORIES: Final = {1: "multi-hop", 2: "temporal", 3: "open-domain", 4: "single-hop"}
_LOCOMO_ADVERSARIAL: Final = 5  # [ours] the only questions of the data with an answer that is a trap
_LOCOMO_SESSION: Final = re.compile(r"session_\d+")


@checked
@dataclass(frozen=True, slots=True)
class BenchmarkSession:
    """One session of a conversation."""

    session_id: str
    transcript: str
    held_at: datetime


@checked
@dataclass(frozen=True, slots=True)
class BenchmarkQuestion:
    """A question with its reference answer."""

    question_id: str
    question: str
    answer: str
    category: str
    asked_at: datetime
    is_unanswerable: bool = False


@checked
@dataclass(frozen=True, slots=True)
class BenchmarkCase:
    """Sessions to remember and the questions about them."""

    case_id: str
    sessions: tuple[BenchmarkSession, ...]
    questions: tuple[BenchmarkQuestion, ...]


@checked
def load_longmemeval(path: Path) -> list[BenchmarkCase]:
    """Read a LongMemEval file, one case per question.

    Args:
        path: The published JSON file.

    Returns:
        The cases in file order.

    Raises:
        InvalidArgumentError: The file is not in the LongMemEval format.

    """
    rows = _read_rows(path)
    try:
        return [_read_longmemeval_case(row) for row in rows]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise InvalidArgumentError(f"path is not a LongMemEval file, {type(error).__name__}: {error}") from error


@checked
def load_locomo(path: Path) -> list[BenchmarkCase]:
    """Read a LoCoMo file, one case per conversation.

    Args:
        path: The published JSON file.

    Returns:
        The cases in file order, without the adversarial questions.

    Raises:
        InvalidArgumentError: The file is not in the LoCoMo format.

    """
    rows = _read_rows(path)
    try:
        return [_read_locomo_case(row) for row in rows]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise InvalidArgumentError(f"path is not a LoCoMo file, {type(error).__name__}: {error}") from error


def _read_rows(path: Path) -> list[dict[str, Any]]:
    """Read a JSON list."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise InvalidArgumentError(f"path is not a JSON file: {path}") from error
    if not isinstance(rows, list):
        raise InvalidArgumentError(f"path does not hold a JSON list: {path}")
    return rows


def _read_longmemeval_case(row: Mapping[str, Any]) -> BenchmarkCase:
    """Read one question with the sessions that come before it."""
    sessions = tuple(
        BenchmarkSession(
            session_id=session_id,
            transcript="\n".join(f"{turn['role']}: {turn['content']}" for turn in turns),
            held_at=_read_time(held_at, _LONGMEMEVAL_TIME),
        )
        for session_id, held_at, turns in zip(
            row["haystack_session_ids"], row["haystack_dates"], row["haystack_sessions"], strict=True
        )
    )
    question = BenchmarkQuestion(
        question_id=row["question_id"],
        question=row["question"],
        answer=str(row["answer"]),
        category=row["question_type"],
        asked_at=_read_time(row["question_date"], _LONGMEMEVAL_TIME),
        is_unanswerable=row["question_id"].endswith("_abs"),
    )
    return BenchmarkCase(question.question_id, sessions, (question,))


def _read_locomo_case(row: Mapping[str, Any]) -> BenchmarkCase:
    """Read one conversation. Its questions are asked when the last session ends."""
    conversation = row["conversation"]
    names = sorted(filter(_LOCOMO_SESSION.fullmatch, conversation), key=lambda name: int(name.split("_")[1]))
    sessions = tuple(
        BenchmarkSession(
            session_id=name,
            transcript="\n".join(map(_write_locomo_turn, conversation[name])),
            held_at=_read_time(conversation[f"{name}_date_time"], _LOCOMO_TIME),
        )
        for name in names
    )
    asked_at = max(session.held_at for session in sessions)
    questions = tuple(
        BenchmarkQuestion(
            question_id=f"{row['sample_id']}-{number}",
            question=entry["question"],
            answer=str(entry["answer"]),
            category=_LOCOMO_CATEGORIES[entry["category"]],
            asked_at=asked_at,
        )
        for number, entry in enumerate(row["qa"])
        if entry["category"] != _LOCOMO_ADVERSARIAL
    )
    return BenchmarkCase(row["sample_id"], sessions, questions)


def _write_locomo_turn(turn: Mapping[str, Any]) -> str:
    """Write a turn, with the caption of a picture that was sent along."""
    caption = turn.get("blip_caption")
    picture = f" [sent a picture: {caption}]" if caption else ""
    return f"{turn['speaker']}: {turn['text']}{picture}"


def _read_time(text: str, layout: str) -> datetime:
    """Read a time. Neither benchmark names a zone, so it counts as UTC."""
    return datetime.strptime(text, layout).replace(tzinfo=UTC)
