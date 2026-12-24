"""The invented accounts and the month ahead."""
from datetime import date
from pathlib import Path

import pytest

from preflight.people import LAST_DAY, TODAY, Coming, bank_days_after, load, posts_on
from preflight.replay import Move, can_move_today, play

ROOT = Path(__file__).resolve().parent.parent
PEOPLE = [p for group in ("dev", "test") if (ROOT / "people" / group).exists() for p in load(ROOT / "people" / group)]
everyone = pytest.mark.parametrize("person", PEOPLE, ids=lambda p: p.id)


def test_pay_lands_before_a_holiday_and_bills_after():
    new_year = date(2027, 1, 1)  # a Friday
    assert posts_on(new_year, money_in=True) == date(2026, 12, 31)
    assert posts_on(new_year, money_in=False) == date(2027, 1, 4)


def test_bank_days_skip_weekends_and_holidays():
    # Dec 29, 30, 31, then Jan 4, 5, 6. New Year's Day and the weekend don't count.
    assert bank_days_after(date(2026, 12, 28), 6) == date(2027, 1, 6)
    # Martin Luther King Jr. Day is Jan 18.
    assert bank_days_after(date(2027, 1, 15), 1) == date(2027, 1, 19)


def test_money_in_counts_before_money_out_on_the_same_day():
    day = date(2027, 1, 8)
    month = play(100, [Coming(day, "RENT", "", -500), Coming(day, "PAY", "", 450)])
    assert month.overdrawn is None and month.lowest.cents == 50


def test_money_from_savings_takes_six_bank_days():
    rent = [Coming(date(2027, 1, 5), "RENT", "", -500)]
    too_late = [Move(TODAY, "savings", "checking", 500)]
    assert play(100, rent, too_late).overdrawn.date == date(2027, 1, 5)
    assert play(100, [Coming(date(2027, 1, 6), "RENT", "", -500)], too_late).overdrawn is None


@everyone
def test_the_feed_stops_today_and_the_month_starts_tomorrow(person):
    assert max(r.date for r in person.feed) <= TODAY
    assert all(TODAY < c.date <= LAST_DAY for c in person.ahead)


@everyone
def test_nobody_is_overdrawn_without_a_plan(person):
    assert play(person.available, person.ahead).overdrawn is None


@everyone
def test_the_most_that_can_move_is_exact(person):
    most = can_move_today(person.available, person.ahead)
    at = lambda cents: play(person.available, person.ahead, [Move(TODAY, "checking", "savings", cents)])
    assert at(most).lowest.cents == 0 and at(most).overdrawn is None
    assert at(most + 1).overdrawn is not None


@everyone
def test_what_is_easy_to_miss_is_in_the_feed(person):
    assert bool(person.hard_rows) == (person.kind != "every month")
