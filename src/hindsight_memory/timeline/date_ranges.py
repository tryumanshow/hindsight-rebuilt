"""Finds the period a query asks about (§4.2.2, temporal graph retrieval)."""

import re
from datetime import datetime, time
from typing import Final

from dateparser.date import DateDataParser
from dateparser.search import search_dates
from dateutil import parser as dateutil_parser
from dateutil.relativedelta import relativedelta

from hindsight_memory.core.checks import checked, require_aware
from hindsight_memory.core.contracts import DateRangeModel
from hindsight_memory.core.records import DateRange
from hindsight_memory.timeline.periods import find_ends, find_named_period, find_period, month_period

__all__ = ["DateRangeParser", "date_settings"]


# [ours] Two dates with nothing in common. A text that reads the same with both as default names a full date.
_DEFAULTS: Final = (datetime(2000, 1, 1), datetime(2001, 2, 2))


@checked
class DateRangeParser:
    """Reads time expressions with rules and two date libraries, then with a learned model."""

    def __init__(self, fallback: DateRangeModel | None = None) -> None:
        """Create a parser.

        Args:
            fallback: Reads what the rules cannot. Without one such queries name no period.

        """
        self._fallback = fallback

    def find_range(self, query: str, now: datetime) -> DateRange | None:
        """Find the period a query names.

        Args:
            query: The query, in any language the libraries read.
            now: The moment that "yesterday" and the like refer to.

        Returns:
            The period in the time zone of `now`, or None when the query names none.

        Raises:
            InvalidArgumentError: `now` has no time zone.

        """
        require_aware("now", now)
        if days := self._find_days(query, now.replace(tzinfo=None)):
            first, last = days
            return DateRange(
                datetime.combine(first, time.min, now.tzinfo), datetime.combine(last, time.max, now.tzinfo)
            )
        return None if self._fallback is None else self._fallback.predict_range(query, now)

    def _find_days(self, query: str, now: datetime) -> tuple[datetime, datetime] | None:
        """Read a period without the model."""
        return _find_days(query, now)


def _find_days(query: str, now: datetime) -> tuple[datetime, datetime] | None:
    """Read a period with two ends, else one that a single expression names."""
    if ends := find_ends(query):
        first = _find_one_period(f"in {ends[0]}", now)
        last = _find_one_period(f"in {ends[1]}", now) if ends[1] else (now, now)
        if first and last:
            start, end = first[0], last[1]
            if start > end:  # "between March and May 2023": the year of the end holds for both
                start += relativedelta(year=end.year)
            if start <= end:
                return start, end
    return _find_one_period(query, now)


def _find_one_period(text: str, now: datetime) -> tuple[datetime, datetime] | None:
    """Read by rules, then ask dateparser, then dateutil."""
    if days := find_period(text, now):
        return days
    if find_named_period(text, now):
        return None  # the words of a rule that did not apply are a part of a longer expression
    found = search_dates(text, settings=date_settings(now)) or []
    reader = DateDataParser(settings=date_settings(now))
    dated = [(words, day) for words, day in found if _names_a_day(words, reader)]
    if not dated:
        day = _read_full_date(text)
        return (day, day) if day else None
    if len(dated) > 1 or re.search(r"\b(?:day|week|month|year)s\s+of\b", text, re.IGNORECASE):
        return None  # read in pieces, as in "two days before May 5" and "the last two weeks of May"
    words, day = dated[0]
    return month_period(day.year, day.month) if _names_a_month(words, now) else (day, day)


@checked
def date_settings(now: datetime) -> dict[str, object]:
    """Tell dateparser to read relative words from `now`, and a day without a year as the last one.

    Args:
        now: The moment, without a time zone.

    Returns:
        The settings of dateparser.

    """
    return {"RELATIVE_BASE": now, "PREFER_DATES_FROM": "past", "RETURN_AS_TIMEZONE_AWARE": False}


def _names_a_day(text: str, reader: DateDataParser) -> bool:
    """Tell a date from a name, a short word or a bare number that dateparser takes for one, such as "Marc"."""
    if re.fullmatch(r"(?:\w+\s+)?\d{1,4}(?:st|nd|rd|th)?", text):
        return False
    if re.fullmatch(r"\w+", text) and reader.get_date_data(text).period == "month":
        return False
    return not text.isascii() or bool(re.search(r"\d|[a-z]{4}", text, re.IGNORECASE))


def _names_a_month(text: str, now: datetime) -> bool:
    """Tell "June 2024" in any language from a day, and from "two months ago", which moves along with `now`."""
    readings = [
        DateDataParser(settings=date_settings(moment)).get_date_data(text)
        for moment in (now, now + relativedelta(months=1))
    ]
    months = {reading.date_obj.month for reading in readings if reading.date_obj}
    return readings[0].period == "month" and len(months) == 1


def _read_full_date(query: str) -> datetime | None:
    """Read a date with day, month and year from anywhere in the query."""
    try:
        first, second = (dateutil_parser.parse(query, default=default, fuzzy=True) for default in _DEFAULTS)
    except (ValueError, OverflowError):
        return None
    return first.replace(tzinfo=None) if first.date() == second.date() else None
