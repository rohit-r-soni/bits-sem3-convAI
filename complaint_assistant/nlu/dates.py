"""Date normalisation: turns free-text date expressions into `datetime.date`.

Handles ISO dates, Indian DD/MM[/YYYY], "3 Dec", "December 3rd", "the 4th", "yesterday",
"2 days ago" and weekdays ("Friday", "last Friday"). Dates are resolved relative to an injected
`today` so results are reproducible. Visits are in the past, so a weekday means its most recent
past occurrence.

When several dates appear, dates introduced by "not", "instead of", "from" or "rather than" are
treated as the value being replaced ("it was the 4th, not the 6th") and the first remaining date wins.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "a": 1}

_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_ORD = r"(?:st|nd|rd|th)?"

# Order matters: more specific patterns first; later matches that overlap earlier spans are ignored.
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("dmy", re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b")),
    ("dm_slash", re.compile(r"\b(\d{1,2})/(\d{1,2})\b(?!/)")),
    ("day_month", re.compile(rf"\b(\d{{1,2}}){_ORD}\s+(?:of\s+)?{_MONTH}\b\.?(?:,?\s+(\d{{4}}))?")),
    ("month_day", re.compile(rf"\b{_MONTH}\.?\s+(\d{{1,2}}){_ORD}\b(?:,?\s+(\d{{4}}))?")),
    ("day_before_yesterday", re.compile(r"\bday before yesterday\b")),
    ("yesterday", re.compile(r"\byesterday\b")),
    ("today", re.compile(r"\b(today|this morning|this afternoon|this evening|earlier today)\b")),
    ("days_ago", re.compile(r"\b(\d+|one|two|three|four|five|six|seven|a)\s+(day|days|week)\s+ago\b")),
    ("the_ordinal", re.compile(r"\b(?:the\s+)(\d{1,2})(?:st|nd|rd|th)\b")),
    ("weekday", re.compile(r"\b(?:(last|this|past|previous|on)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")),
]

_REPLACED_MARKER = re.compile(r"(\bnot|\binstead of|\bfrom|\brather than)\s+(?:on\s+|the\s+)?$")


def _infer_year(month: int, day: int, today: date) -> date:
    """Year omitted: assume the current year, unless that puts the date far in the future."""
    d = date(today.year, month, day)
    if d > today + timedelta(days=60):
        d = date(today.year - 1, month, day)
    return d


def _resolve(kind: str, m: re.Match, today: date) -> date:
    g = m.groups()
    if kind == "iso":
        return date(int(g[0]), int(g[1]), int(g[2]))
    if kind == "dmy":
        year = int(g[2]) + (2000 if len(g[2]) == 2 else 0)
        return date(year, int(g[1]), int(g[0]))
    if kind == "dm_slash":
        return _infer_year(int(g[1]), int(g[0]), today)
    if kind == "day_month":
        month = MONTHS[g[1].lower()]
        return date(int(g[2]), month, int(g[0])) if g[2] else _infer_year(month, int(g[0]), today)
    if kind == "month_day":
        month = MONTHS[g[0].lower()]
        return date(int(g[2]), month, int(g[1])) if g[2] else _infer_year(month, int(g[1]), today)
    if kind == "day_before_yesterday":
        return today - timedelta(days=2)
    if kind == "yesterday":
        return today - timedelta(days=1)
    if kind == "today":
        return today
    if kind == "days_ago":
        n = int(g[0]) if g[0].isdigit() else NUMBER_WORDS[g[0]]
        return today - timedelta(days=n * (7 if g[1] == "week" else 1))
    if kind == "the_ordinal":
        day = int(g[0])
        d = date(today.year, today.month, day)
        if d > today:  # "the 28th" said on the 8th means last month
            prev = today.replace(day=1) - timedelta(days=1)
            d = date(prev.year, prev.month, day)
        return d
    if kind == "weekday":
        target = WEEKDAYS.index(g[1])
        delta = (today.weekday() - target) % 7
        if delta == 0 and g[0] in ("last", "past", "previous"):
            delta = 7
        return today - timedelta(days=delta)
    raise ValueError(kind)


def find_dates(text: str, today: date) -> list[tuple[int, Optional[date], str, bool]]:
    """Return every date expression as (position, date-or-None, raw text, is_replaced_value)."""
    lowered = text.lower()
    taken: list[tuple[int, int]] = []
    found = []
    for kind, pattern in PATTERNS:
        for m in pattern.finditer(lowered):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            try:
                value: Optional[date] = _resolve(kind, m, today)
            except (ValueError, KeyError):
                value = None  # e.g. 31/02 - looks like a date but is not valid
            replaced = bool(_REPLACED_MARKER.search(lowered[max(0, m.start() - 15): m.start()]))
            found.append((m.start(), value, text[m.start(): m.end()], replaced))
    return sorted(found, key=lambda f: f[0])


def find_date(text: str, today: date) -> tuple[Optional[date], Optional[str]]:
    """Best single date in `text` -> (date or None, raw phrase or None).

    Returns (None, raw) when a date-like phrase was found but is invalid, so the caller can
    ask the user to rephrase instead of silently ignoring it.
    """
    found = find_dates(text, today)
    if not found:
        return None, None
    preferred = [f for f in found if not f[3]] or found
    _, value, raw, _ = preferred[0]
    return value, raw
