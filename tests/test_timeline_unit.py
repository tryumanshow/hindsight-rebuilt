"""Periods named in queries. The reference moment is Wednesday, May 15, 2024."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import DateRange
from hindsight_memory.official import date_ranges as official
from hindsight_memory.timeline.date_ranges import DateRangeParser
from hindsight_memory.timeline.periods import find_named_period

NOW = datetime(2024, 5, 15, 12, tzinfo=UTC)


def days(query: str, now: datetime = NOW, parser: type[DateRangeParser] = DateRangeParser) -> str | None:
    found = parser().find_range(query, now)
    return f"{found.start:%Y-%m-%d} {found.end:%Y-%m-%d}" if found else None


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("What did we do yesterday?", "2024-05-14 2024-05-14"),
        ("¿Qué hice ayer?", "2024-05-14 2024-05-14"),
        ("어제 뭐 했어?", "2024-05-14 2024-05-14"),
        ("last weekend", "2024-05-11 2024-05-12"),
        ("Where was I last week?", "2024-05-06 2024-05-12"),
        ("this week", "2024-05-13 2024-05-19"),
        ("le mois dernier", "2024-04-01 2024-04-30"),
        ("last year", "2023-01-01 2023-12-31"),
        ("a few days ago", "2024-05-10 2024-05-13"),
        ("two weeks ago", "2024-05-01 2024-05-01"),
        ("What did she say on Monday?", "2024-05-13 2024-05-13"),
        ("plans in June 2024", "2024-06-01 2024-06-30"),
        ("plans in March of 2022", "2022-03-01 2022-03-31"),
        ("plans in March, 2022", "2022-03-01 2022-03-31"),
        ("December 2023", "2023-12-01 2023-12-31"),
        ("February 2024", "2024-02-01 2024-02-29"),
        ("in March", "2024-03-01 2024-03-31"),
        ("What happened in June?", "2023-06-01 2023-06-30"),
        ("What did Alice do in Feb 2023?", "2023-02-01 2023-02-28"),
        ("the trip, Sept. 2023", "2023-09-01 2023-09-30"),
        ("on 5 Feb 2023", "2023-02-05 2023-02-05"),
        ("on Feb 5, 2023", "2023-02-05 2023-02-05"),
        ("What did we plan in Jun?", "2023-06-01 2023-06-30"),
        ("O que fiz em junho de 2023?", "2023-06-01 2023-06-30"),
        ("2023년 6월에 뭐 했어?", "2023-06-01 2023-06-30"),
        ("2023년 6월 5일에 뭐 했어?", "2023-06-05 2023-06-05"),
        ("two months ago", "2024-03-15 2024-03-15"),
        ("in December 9999", "9999-12-01 9999-12-31"),
        ("in 2022", "2022-01-01 2022-12-31"),
        ("What did we do on June 5, 2022?", "2022-06-05 2022-06-05"),
        ("What did Sam do on the 5th of June 2022", "2022-06-05 2022-06-05"),
        ("on 2024-03-02", "2024-03-02 2024-03-02"),
    ],
)
def test_expressions_become_ranges(query: str, expected: str) -> None:
    assert days(query) == expected


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("What happened between June 2022 and August 2022?", "2022-06-01 2022-08-31"),
        ("from March to May 2023", "2023-03-01 2023-05-31"),
        ("between Nov 2022 and Feb 2023", "2022-11-01 2023-02-28"),
        ("since March 2024", "2024-03-01 2024-05-15"),
    ],
)
def test_a_period_may_have_two_ends(query: str, expected: str) -> None:
    assert days(query) == expected


@pytest.mark.parametrize(
    "query",
    [
        "What does Alice like?",
        "What about me and you?",
        "I have 42 cats",
        "may he come?",
        "is he there now?",
        "What can 2023 teach us?",
        "un paseo en mar abierto",
    ],
)
def test_ordinary_words_are_no_dates(query: str) -> None:
    assert days(query) is None


def test_official_takes_the_first_word_that_looks_like_a_date() -> None:
    assert days("What did we do on June 5, 2022?", parser=official.OfficialDateRangeParser) == "2024-05-08 2024-05-08"
    assert days("June 2024", parser=official.OfficialDateRangeParser) == "2024-06-01 2024-06-30"


def test_ranges_cover_whole_days_in_the_callers_time_zone() -> None:
    seoul = timezone(timedelta(hours=9))
    found = DateRangeParser().find_range("today", NOW.astimezone(seoul))
    assert found == DateRange(
        datetime(2024, 5, 15, tzinfo=seoul), datetime(2024, 5, 15, 23, 59, 59, 999999, tzinfo=seoul)
    )


class Oracle:
    """Remembers what it was asked."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def predict_range(self, query: str, now: datetime) -> DateRange | None:
        self.asked.append(query)
        return DateRange(now, now)


def test_the_model_only_sees_what_the_rules_cannot_read() -> None:
    oracle = Oracle()
    assert DateRangeParser(oracle).find_range("yesterday", NOW) != DateRange(NOW, NOW)
    assert DateRangeParser(oracle).find_range("when the leaves fell", NOW) == DateRange(NOW, NOW)
    assert official.OfficialDateRangeParser(oracle).find_range("when the leaves fell", NOW) is None
    assert oracle.asked == ["when the leaves fell"]


def test_now_needs_a_time_zone() -> None:
    with pytest.raises(InvalidArgumentError, match="now"):
        DateRangeParser().find_range("today", datetime(2024, 5, 15))


@pytest.mark.parametrize("query", ["December 9999", "March 0000"])
def test_a_year_outside_the_calendar_is_left_to_the_library(query: str) -> None:
    assert find_named_period(query, NOW) is None
    found = official.OfficialDateRangeParser().find_range(query, NOW)
    assert found is not None
    assert found.start.date() == found.end.date()
