"""Rules for the periods people name: days, weeks, months, years, and vague amounts of them.

The words cover the languages of the official code (English, Spanish, Italian, French and German).
"""

import re
from calendar import monthrange
from collections.abc import Callable, Iterable
from datetime import MAXYEAR, MINYEAR, datetime, timedelta
from typing import Final

from dateutil.relativedelta import relativedelta

from hindsight_memory.core.checks import checked
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = ["MONTHS", "find_ends", "find_named_period", "find_period", "month_period"]

type _Days = tuple[datetime, datetime]
type _Rule = tuple[str, Callable[[datetime], _Days]]

MONTHS: Final = (
    "january|enero|gennaio|janvier|januar",
    "february|febrero|febbraio|f[ée]vrier|februar",
    "march|marzo|mars|m[äa]rz",
    "april|abril|aprile|avril",
    "may|mayo|maggio|mai",
    "june|junio|giugno|juin|juni",
    "july|julio|luglio|juillet|juli",
    "august|agosto|ao[uû]t",
    "september|septiembre|settembre|septembre",
    "october|octubre|ottobre|octobre|oktober",
    "november|noviembre|novembre",
    "december|diciembre|dicembre|d[ée]cembre|dezember",
)
# [ours] English short names. Beside a year or an English preposition they cannot be another word.
_SHORT_MONTHS: Final = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sept?", "oct", "nov", "dec")


def _days_ago(first: int, last: int) -> Callable[[datetime], _Days]:
    """Make the period from `first` to `last` days ago."""
    return lambda now: (now - timedelta(days=first), now - timedelta(days=last))


def _week(now: datetime, weeks_ago: int) -> _Days:
    """Return Monday to Sunday."""
    monday = now - timedelta(days=now.weekday() + 7 * weeks_ago)  # [std] the calendar
    return monday, monday + timedelta(days=6)  # [std] the calendar


def _month(year: int, month: int) -> _Days:
    """Return the first and the last day of a month."""
    _, length = monthrange(year, month)
    return datetime(year, month, 1), datetime(year, month, length)


def _last_month(now: datetime) -> _Days:
    """Return the month before this one."""
    end = now.replace(day=1) - timedelta(days=1)
    return end.replace(day=1), end


def _year(year: int) -> _Days:
    """Return the first and the last day of a year."""
    return datetime(year, 1, 1), datetime(year, 12, 31)  # [std] the calendar


def _last_weekend(now: datetime) -> _Days:
    """Return the last Saturday before today and its Sunday."""
    saturday = now - timedelta(days=(now.weekday() + 2) % 7 or 7)  # [std] the calendar
    return saturday, saturday + timedelta(days=1)


# [official] hindsight-api/hindsight_api/engine/query_analyzer.py@fcea8af, words and widths of the vague amounts
_RULES: Final[tuple[_Rule, ...]] = (
    (r"yesterday|ayer|ieri|hier|gestern", _days_ago(1, 1)),
    (r"today|hoy|oggi|aujourd'?hui|heute", _days_ago(0, 0)),
    (r"couple\s+(?:of\s+)?days?\s+ago", _days_ago(3, 1)),  # [official] the same file
    (r"few\s+days?\s+ago", _days_ago(5, 2)),  # [official] the same file
    (r"couple\s+(?:of\s+)?weeks?\s+ago", _days_ago(21, 7)),  # [official] the same file
    (r"few\s+weeks?\s+ago", _days_ago(35, 14)),  # [official] the same file
    (r"couple\s+(?:of\s+)?months?\s+ago", _days_ago(90, 30)),  # [official] the same file
    (r"few\s+months?\s+ago", _days_ago(150, 60)),  # [official] the same file
    (
        r"last\s+week|la\s+semana\s+pasada|la\s+settimana\s+scorsa|la\s+semaine\s+derni[eè]re|letzte\s+woche",
        lambda now: _week(now, 1),
    ),
    (r"last\s+month|el\s+mes\s+pasado|il\s+mese\s+scorso|le\s+mois\s+dernier|letzten?\s+monat", _last_month),
    (
        r"last\s+year|el\s+a[ñn]o\s+pasado|l'anno\s+scorso|l'ann[ée]e\s+derni[eè]re|letztes?\s+jahr",
        lambda now: _year(now.year - 1),
    ),
    (
        (
            r"last\s+weekend|el\s+fin\s+de\s+semana\s+pasado|lo\s+scorso\s+fine\s+settimana"
            r"|le\s+week-?end\s+dernier|letztes?\s+wochenende"
        ),
        _last_weekend,
    ),
)
# [ours] the same kind of period, which the official code reads as a single day or not at all
_MORE_RULES: Final[tuple[_Rule, ...]] = (
    (r"this\s+week", lambda now: _week(now, 0)),
    (r"this\s+month", lambda now: _month(now.year, now.month)),
    (r"this\s+year", lambda now: _year(now.year)),
)
_AMOUNTS: Final = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_UP_TO_NOW: Final = re.compile(
    rf"\b(?:last|past|previous)\s+(?P<amount>\d{{1,3}}|{'|'.join(_AMOUNTS)})\s+(?P<unit>day|week|month|year)s\b",
    re.IGNORECASE,
)
_FROM_TO: Final = re.compile(
    r"\b(?:(?:from|between)\s+(?P<first>.+?)\s+(?:to|and|until|till|through)\s+(?P<last>.+)|since\s+(?P<since>.+))",
    re.IGNORECASE,
)
# [ours] A period inside a longer time expression is not the one that is meant: "the day before yesterday", "the last
# week of May". These are the words before and after it, in the languages of the rules.
_LEADS_ON: Final = re.compile(
    r"\b(?:(?:night|day|week|weekend|month|year)s?\s+(?:before|after|from|prior\s+to)"
    r"|(?:d[íi]a|semana|mes|a[ñn]o)(?:e?s)?\s+(?:antes|despu[ée]s)\s+de"
    r"|(?:giorn|settiman|mes|ann)\w\s+(?:prima\s+di|dopo)"
    r"|(?:jour|semaine|mois|an|ann[ée]e)s?\s+(?:avant|apr[èe]s)"
    r"|(?:tag|woche|monat|jahr)e?n?\s+(?:vor|nach)"
    r"|ago|antes\s+de|altro|avant)[\s-]+(?:the\s+)?$",
    re.IGNORECASE,
)
_MONTH_OR_YEAR: Final = rf"(?:{'|'.join(MONTHS)}|(?:{'|'.join(_SHORT_MONTHS)})\b\.?|(?:19|20)\d\d)"
_GOES_ON: Final = re.compile(
    rf"\s+of\s+(?:{_MONTH_OR_YEAR}|(?:the|this|that|last)\s+(?:month|year))\b"
    rf"|(?<!year)(?<!jahr)\s+(?:in|im)\s+{_MONTH_OR_YEAR}\b"  # "last year in May" is still last year
    r"|\s+(?:before|after|from|prior\s+to)\s+(?:the\s+)?(?:yesterday|today|last|this)\b"
    r"|\s+des\s+(?:monat|jahr)e?s\b|\s+vor\s+\w+\s+(?:tag|woche|monat|jahr)e?n?\b|\s+l'altro\b",
    re.IGNORECASE,
)
_DAY: Final = r"(?:(?P<day>\d{1,2})(?:st|nd|rd|th|\.)?\s+(?:of\s+|de\s+)?)?"
_YEAR: Final = r"(?:in|during|en|nel|im)\s+(?P<year>(?:19|20)\d\d)(?![-/.]\d)"


@checked
def find_period(query: str, now: datetime) -> tuple[datetime, datetime] | None:
    """Find the first and last day of a period named in words.

    Args:
        query: The query.
        now: The moment relative words refer to, without a time zone.

    Returns:
        Two moments on the first and the last day, or None when no rule applies.

    """
    if days := _apply_rules(_RULES + _MORE_RULES, query, now, _is_whole) or _find_up_to_now(query, now):
        return days
    if _UP_TO_NOW.search(query) or _apply_rules(_RULES + _MORE_RULES, query, now):
        return None  # a part of a longer expression: "the last week of May" is not all of May
    return _find_calendar_period(query, now)


@checked
def find_named_period(query: str, now: datetime) -> tuple[datetime, datetime] | None:
    """Find a period with a name of its own, such as "yesterday", "last week" or "a few months ago".

    Args:
        query: The query.
        now: The moment the words refer to, without a time zone.

    Returns:
        Two moments on the first and the last day, or None when there is no such word.

    """
    return _apply_rules(_RULES, query, now)


@checked
def month_period(year: int, month: int) -> tuple[datetime, datetime]:
    """Return the first and the last day of a month.

    Args:
        year: The year.
        month: The month, from 1.

    Returns:
        Two moments, without a time zone.

    Raises:
        InvalidArgumentError: There is no such month.

    """
    if not 1 <= month <= 12:  # [std] the calendar
        raise InvalidArgumentError(f"month must be from 1 to 12, not {month}")
    if not MINYEAR <= year <= MAXYEAR:
        raise InvalidArgumentError(f"year must be from {MINYEAR} to {MAXYEAR}, not {year}")
    return _month(year, month)


def _apply_rules(
    rules: Iterable[_Rule], query: str, now: datetime, accepts: Callable[[re.Match[str]], bool] = bool
) -> _Days | None:
    """Read the first rule whose words are in the query, in a place that is accepted."""
    for pattern, resolve in rules:
        if any(map(accepts, re.finditer(rf"\b(?:{pattern})\b", query, re.IGNORECASE))):
            return resolve(now)
    return None


def _is_whole(phrase: re.Match[str]) -> bool:
    """Tell a period from the same words inside a longer time expression, such as "the day before yesterday"."""
    return not _LEADS_ON.search(phrase.string[: phrase.start()]) and not _GOES_ON.match(phrase.string, phrase.end())


@checked
def find_ends(query: str) -> tuple[str, str | None] | None:
    """Split "from June to August", "between June and August" and "since June".

    Args:
        query: The query.

    Returns:
        The words for both ends, the last one None when the period goes on until now. None when there is no such phrase.

    """
    found = _FROM_TO.search(query)
    if found is None:
        return None
    return (found["since"], None) if found["since"] else (found["first"], found["last"])


def _find_up_to_now(query: str, now: datetime) -> _Days | None:
    """Read "the last 3 months" and "the past two weeks"."""
    found = _UP_TO_NOW.search(query)
    if found is None or not _is_whole(found):
        return None
    word = found["amount"].lower()
    amount = _AMOUNTS.index(word) + 1 if word in _AMOUNTS else int(word)
    length = {
        "day": relativedelta(days=amount),
        "week": relativedelta(weeks=amount),
        "month": relativedelta(months=amount),
        "year": relativedelta(years=amount),
    }
    return now - length[found["unit"].lower()], now


def _find_calendar_period(query: str, now: datetime) -> _Days | None:
    """Read "5 June 2024", "Jun 2024", "in June" as the latest one, and "in 2024"."""
    for month, (names, short) in enumerate(zip(MONTHS, _SHORT_MONTHS, strict=True), start=1):
        dated = re.search(
            rf"\b{_DAY}(?:{names}|{short}\.?),?\s+(?:(?:de|of)\s+)?(?P<year>[12]\d{{3}})\b", query, re.IGNORECASE
        )
        if dated and _is_whole(dated):
            first, last = _month(int(dated["year"]), month)
            day = int(dated["day"] or 0)
            return (first.replace(day=day),) * 2 if 1 <= day <= last.day else (first, last)
        named = rf"(?:in|during|last|en|im)\s+(?:{names})|(?:in|during|last)\s+{short}"
        if re.search(rf"\b(?:{named})\b(?!\.?\s+\d)", query, re.IGNORECASE):
            return _month(now.year - (month > now.month), month)
    in_year = re.search(rf"\b{_YEAR}\b", query, re.IGNORECASE)
    return _year(int(in_year["year"])) if in_year else None
