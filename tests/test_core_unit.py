"""Records, profiles and argument checks."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from hindsight_memory.core.checks import require_aware, require_positive, require_text, require_unit_interval
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.profile import BankProfile, Disposition
from hindsight_memory.core.records import DateRange, Fact, Network

NOON = datetime(2024, 5, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)


def make_fact(**changes: object) -> Fact:
    fields = {"fact_id": "a", "text": "t", "embedding": np.zeros(2, np.float32), "network": Network.WORLD}
    return Fact(**{**fields, "mentioned_at": NOON, **changes})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("start", "end", "expected"), [(1, 2, True), (2, 3, True), (3, 4, False), (-1, 0, True), (-2, -1, False)]
)
def test_closed_intervals_share_their_ends(start: int, end: int, expected: bool) -> None:
    period = DateRange(NOON, NOON + 2 * HOUR)
    other = DateRange(NOON + start * HOUR, NOON + end * HOUR)
    assert period.overlaps(other) is expected
    assert other.overlaps(period) is expected


def test_midpoint_is_halfway() -> None:
    assert DateRange(NOON, NOON + 3 * HOUR).midpoint() == NOON + 1.5 * HOUR


def test_event_time_prefers_the_occurrence() -> None:
    assert make_fact().event_time() == NOON
    assert make_fact(occurred=DateRange(NOON - 4 * HOUR, NOON - 2 * HOUR)).event_time() == NOON - 3 * HOUR


def test_a_range_cannot_run_backwards_or_lack_a_zone() -> None:
    with pytest.raises(InvalidArgumentError, match="after end"):
        DateRange(NOON, NOON - HOUR)
    with pytest.raises(InvalidArgumentError, match="start must have a time zone"):
        DateRange(datetime(2024, 5, 1), NOON)


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan"), True])
def test_confidence_stays_in_the_unit_interval(confidence: object) -> None:
    with pytest.raises(InvalidArgumentError, match="confidence"):
        make_fact(confidence=confidence)


@pytest.mark.parametrize("level", [0, 6, 2.0, True, "3"])
@pytest.mark.parametrize("trait", ["skepticism", "literalism", "empathy"])
def test_traits_are_integers_from_one_to_five(trait: str, level: object) -> None:
    with pytest.raises(InvalidArgumentError, match=trait):
        Disposition(**{trait: level})  # type: ignore[arg-type]
    assert [getattr(Disposition(**{trait: n}), trait) for n in (1, 5)] == [1, 5]  # type: ignore[arg-type]


def test_bias_strength_includes_both_ends() -> None:
    assert (Disposition(bias_strength=0).bias_strength, Disposition(bias_strength=1).bias_strength) == (0, 1)
    with pytest.raises(InvalidArgumentError, match="bias_strength"):
        Disposition(bias_strength=1.01)


def test_a_profile_needs_a_name() -> None:
    assert BankProfile("Ada").disposition == Disposition(3, 3, 3, 0.5)
    with pytest.raises(InvalidArgumentError, match="name must not be blank"):
        BankProfile(" ")


@pytest.mark.parametrize(
    ("check", "argument", "message"),
    [
        (require_text, 3, "x must be a string, not int"),
        (require_text, "\n", "x must not be blank"),
        (require_positive, 0, "x must be at least 1, not 0"),
        (require_positive, 1.0, "x must be an integer, not float"),
        (require_positive, True, "x must be an integer, not bool"),
        (require_unit_interval, "1", "x must be a number, not str"),
        (require_unit_interval, float("inf"), "x must be between 0 and 1"),
        (require_aware, "2024", "x must be a datetime, not str"),
        (require_aware, datetime(2024, 1, 1), "x must have a time zone"),
    ],
)
def test_wrong_arguments_are_named(check, argument: object, message: str) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(InvalidArgumentError, match=message):
        check("x", argument)


def test_a_fact_cannot_have_been_read_less_than_never() -> None:
    with pytest.raises(InvalidArgumentError, match="access_count"):
        make_fact(access_count=-1)
