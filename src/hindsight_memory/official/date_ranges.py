"""Finds the period a query asks about, with the rules and the one date library of the authors' code."""

import re
from datetime import MAXYEAR, MINYEAR, datetime
from typing import Final, override

from dateparser.search import search_dates

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import DateRangeModel
from hindsight_memory.timeline import date_ranges
from hindsight_memory.timeline.date_ranges import date_settings
from hindsight_memory.timeline.periods import MONTHS, find_named_period, month_period

__all__ = ["OfficialDateRangeParser"]


# [official] hindsight-api/hindsight_api/engine/query_analyzer.py@fcea8af
_FALSE_DATES: Final = frozenset(["do", "may", "march", "will", "can", "sat", "sun", "mon", "tue", "wed", "thu", "fri"])


@checked
class OfficialDateRangeParser(date_ranges.DateRangeParser):
    """Reads time expressions with rules, then takes the first day that dateparser finds."""

    def __init__(self, fallback: DateRangeModel | None = None) -> None:
        """Create a parser.

        Args:
            fallback: Never asked: the authors' code has no learned model for dates.

        """
        super().__init__(None)

    @override
    def _find_days(self, query: str, now: datetime) -> tuple[datetime, datetime] | None:
        if days := find_named_period(query, now) or _find_month_of_year(query):
            return days
        found = search_dates(query, settings=date_settings(now)) or []
        for text, day in found:
            if text.lower() not in _FALSE_DATES or len(text) > 3:  # [official] the same file
                return day, day
        return None


def _find_month_of_year(query: str) -> tuple[datetime, datetime] | None:
    """Read "June 2024"."""
    for month, names in enumerate(MONTHS, start=1):
        if found := re.search(rf"\b(?:{names})\s+(\d{{4}})\b", query, re.IGNORECASE):
            year = int(found[1])
            return month_period(year, month) if MINYEAR <= year < MAXYEAR else None
    return None
