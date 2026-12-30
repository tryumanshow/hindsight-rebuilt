"""A rule word inside a longer time expression is not the period that is meant (§4.2.2).

The reference moment is Wednesday, June 19, 2024.
"""

from datetime import UTC, datetime

import pytest

from hindsight_memory.timeline.date_ranges import DateRangeParser

NOW = datetime(2024, 6, 19, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    "query",
    [
        "What did the choir sing in the last week of March 2022?",
        "What did the choir sing in the last two weeks of March 2022?",
        "Who joined the choir the last week in March?",
        "What did I plant two weeks ago today?",
        "What did I plant a week before yesterday?",
        "Was habe ich heute vor zwei Wochen gepflanzt?",
        "What did I plant the day before yesterday?",
        "What did the choir sing in the last month of 2021?",
        "What did the choir sing in the last 3 months of 2021?",
        "Who visited the week before last week?",
        "What do I plant two weeks from today?",
        "Who visited two days before March 5, 2022?",
        "Qué planté antes de ayer?",
        "Cosa ho piantato l'altro ieri?",
    ],
)
def test_a_part_is_left_to_the_date_model(query: str) -> None:
    assert DateRangeParser().find_range(query, NOW) is None


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("What did I plant yesterday morning?", "2024-06-18 2024-06-18"),
        ("Who called before yesterday's dinner?", "2024-06-18 2024-06-18"),
        ("What did I plant last week in Paris?", "2024-06-10 2024-06-16"),
        ("What did I plant last year in March?", "2023-01-01 2023-12-31"),
        ("How were the last two weeks of training?", "2024-06-05 2024-06-19"),
    ],
)
def test_a_period_with_ordinary_words_around_it_is_read(query: str, expected: str) -> None:
    found = DateRangeParser().find_range(query, NOW)
    assert found is not None
    assert f"{found.start:%Y-%m-%d} {found.end:%Y-%m-%d}" == expected
