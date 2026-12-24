"""The invented accounts and the month ahead."""
from datetime import date
from pathlib import Path

import pytest

from preflight.people import LAST_DAY, ROOMS, TODAY, Coming, bank_days_after, load, posts_on
from preflight.replay import Move, can_move_today, play

ROOT = Path(__file__).resolve().parent.parent
PEOPLE_SETS = [g for g in ("dev", "first", "second") if (ROOT / "people" / g).exists()]
PEOPLE = [p for group in PEOPLE_SETS for room in ROOMS for p in load(ROOT / "people" / group, room)]
everyone = pytest.mark.parametrize("person", PEOPLE, ids=lambda p: f"{p.id} {p.room}")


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


def test_the_two_accounts_differ_only_in_the_balance():
    for group in PEOPLE_SETS:
        for tight, roomy in zip(load(ROOT / "people" / group, "tight"), load(ROOT / "people" / group, "roomy")):
            assert roomy.checking - tight.checking == 1000_00
            assert (roomy.feed, roomy.ahead, roomy.savings, roomy.as_it_looks) == (tight.feed, tight.ahead, tight.savings, tight.as_it_looks)


def test_a_tight_account_has_little_to_spare():
    """Boyd drives a truck. What he spends on diesel swings so much that covering 95 months of 100 takes a far bigger cushion."""
    spare = {p.id: can_move_today(p.available, p.ahead) for p in PEOPLE if p.room == "tight"}
    assert min(spare.values()) > 100_00
    assert {who for who, cents in spare.items() if cents >= 700_00} == {"boyd"}


@everyone
def test_overlooking_the_hard_part_makes_the_month_look_better_or_the_same(person):
    really, looks = play(person.available, person.ahead).days[-1].cents, play(person.available, person.as_it_looks).days[-1].cents
    assert looks == really if person.kind == "every month" else looks > really or person.kind == "bill ended"


@everyone
def test_the_most_that_can_move_is_exact(person):
    most = can_move_today(person.available, person.ahead)
    at = lambda cents: play(person.available, person.ahead, [Move(TODAY, "checking", "savings", cents)])
    assert at(most).lowest.cents == 0 and at(most).overdrawn is None
    assert at(most + 1).overdrawn is not None


@everyone
def test_what_is_easy_to_miss_is_in_the_feed(person):
    assert bool(person.hard_rows) == (person.kind != "every month")
