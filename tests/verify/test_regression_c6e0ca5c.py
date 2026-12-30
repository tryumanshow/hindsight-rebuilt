def test_explicit_month_of_year_keeps_its_year():
    from datetime import UTC, datetime

    from hindsight_memory.timeline.date_ranges import DateRangeParser

    now = datetime(2024, 5, 15, 12, tzinfo=UTC)
    found = DateRangeParser().find_range("What did we do in March of 2022?", now)

    assert found is not None
    assert (found.start.year, found.start.month, found.start.day) == (2022, 3, 1)
    assert (found.end.year, found.end.month, found.end.day) == (2022, 3, 31)
