from datetime import UTC


def test_official_keeps_four_letter_false_positive():
    from datetime import datetime

    import hindsight_memory.official.date_ranges as dr

    first = datetime(2024, 1, 3)
    second = datetime(2024, 2, 5)
    original = dr.search_dates
    dr.search_dates = lambda query, settings=None: [("will", first), ("February 5", second)]
    try:
        found = dr.OfficialDateRangeParser(None).find_range(
            "Will Bob come on February 5?", datetime(2024, 6, 19, 12, tzinfo=UTC)
        )
    finally:
        dr.search_dates = original
    # official query_analyzer.py:141-150 keeps 'will' (len > 3) and uses the first valid date
    assert found is not None
    assert found.start.date() == first.date()
