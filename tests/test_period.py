from datetime import date

from period import (first_open_day, form_number, nl_number, parse_reported_dates,
                    previous_quarter_end, quarter_label, reminder_due, round_down)


def test_quarters():
    assert previous_quarter_end(date(2027, 1, 1)) == date(2026, 12, 31)
    assert previous_quarter_end(date(2027, 3, 31)) == date(2026, 12, 31)
    assert previous_quarter_end(date(2027, 4, 1)) == date(2027, 3, 31)
    assert quarter_label(date(2026, 12, 31)) == "kwartaal 4 van 2026"


def test_reminders_stop_after_the_18th():
    assert reminder_due(date(2027, 1, 1))
    assert reminder_due(date(2027, 1, 18))
    assert not reminder_due(date(2027, 1, 19))


def test_first_open_day():
    end = date(2027, 3, 31)
    assert first_open_day(date(2026, 12, 31), end) == date(2027, 1, 1)
    assert first_open_day(None, end) == date(2027, 1, 1)


def test_reported_dates():
    texts = ["t/m 15 nov 2026\n1.250 kWh Verwijderen", "t/m 1 mrt 2027", "x"]
    assert parse_reported_dates(texts) == [date(2026, 11, 15), date(2027, 3, 1)]


def test_numbers():
    assert round_down(1023.4999) == 1023.4
    assert round_down(0.3 * 3) == 0.9
    assert nl_number(1023.4) == "1.023,4"
    assert form_number(1023.4) == "1023,4"
