from datetime import date

import pytest

from complaint_assistant.nlu.dates import find_date

from .conftest import TODAY


@pytest.mark.parametrize("text,expected", [
    ("2026-12-03", date(2026, 12, 3)),
    ("03/12/2026", date(2026, 12, 3)),
    ("3/12", date(2026, 12, 3)),               # Indian DD/MM
    ("on 3 Dec", date(2026, 12, 3)),
    ("3rd of December", date(2026, 12, 3)),
    ("December 3rd, 2026", date(2026, 12, 3)),
    ("yesterday", date(2026, 12, 7)),
    ("day before yesterday", date(2026, 12, 6)),
    ("2 days ago", date(2026, 12, 6)),
    ("Friday", date(2026, 12, 4)),              # most recent past Friday
    ("last Tuesday", date(2026, 12, 1)),        # "last" on the same weekday goes back a week
    ("the 4th", date(2026, 12, 4)),
    ("the 28th", date(2026, 11, 28)),           # later than today -> previous month
    ("15 Dec", date(2026, 12, 15)),             # future: returned as-is so the manager can reject it
])
def test_date_expressions(text, expected):
    assert find_date(text, TODAY)[0] == expected


def test_correction_prefers_new_value():
    assert find_date("Actually it was the 4th, not the 6th", TODAY)[0] == date(2026, 12, 4)
    assert find_date("change it from 6 Dec to 4 Dec", TODAY)[0] == date(2026, 12, 4)
    assert find_date("make it Friday instead of Sunday", TODAY)[0] == date(2026, 12, 4)


def test_invalid_date_is_reported_not_guessed():
    value, raw = find_date("31/02", TODAY)
    assert value is None and raw == "31/02"


def test_numbers_that_are_not_dates():
    assert find_date("I waited 3.5 hours", TODAY) == (None, None)
    assert find_date("waited 3-4 hours", TODAY) == (None, None)
