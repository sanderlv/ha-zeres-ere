"""Dates and numbers: pure functions without side effects."""

import math
import re
from datetime import date, timedelta

MONTHS = {
    "jan": 1, "feb": 2, "mrt": 3, "maa": 3, "apr": 4, "mei": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dec": 12,
}
MONTH_NAMES = ["jan", "feb", "mrt", "apr", "mei", "jun",
               "jul", "aug", "sep", "okt", "nov", "dec"]
# Zeres closes a quarter around the 18th of the month after it.
REMIND_DAYS = 18


def previous_quarter_end(today: date) -> date:
    """Last day of the most recent quarter that is completely over."""
    first_month = 3 * ((today.month - 1) // 3) + 1
    return date(today.year, first_month, 1) - timedelta(days=1)


def reminder_due(today: date) -> bool:
    return (today - previous_quarter_end(today)).days <= REMIND_DAYS


def quarter_label(end: date) -> str:
    return f"kwartaal {(end.month - 1) // 3 + 1} van {end.year}"


def first_open_day(last_reported: date | None, end: date) -> date:
    """First day that has not been reported yet."""
    if last_reported is None:
        return date(end.year, 1, 1)
    return last_reported + timedelta(days=1)


def parse_reported_dates(texts: list[str]) -> list[date]:
    """Read dates such as 't/m 30 dec 2026' from the list in the portal."""
    found = []
    for text in texts:
        match = re.search(r"t/m\s+(\d{1,2})\s+([a-z]+)\.?\s+(\d{4})", text.lower())
        if match and match[2][:3] in MONTHS:
            found.append(date(int(match[3]), MONTHS[match[2][:3]], int(match[1])))
    return found


def round_down(kwh: float) -> float:
    """One decimal, never more than was really charged."""
    return math.floor(round(kwh, 4) * 10) / 10


def nl_number(kwh: float) -> str:
    """Notation for people: 1.023,4"""
    return f"{kwh:,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def form_number(kwh: float) -> str:
    """Notation for the form: 1023,4"""
    return f"{kwh:.1f}".replace(".", ",")


def nl_date(day: date) -> str:
    return f"{day.day} {MONTH_NAMES[day.month - 1]} {day.year}"
