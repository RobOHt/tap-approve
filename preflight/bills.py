"""Finds what is about to leave the account, from the feed alone.

Three rules and no model. A payee with a steady rhythm will keep it. A payee that
charged in these weeks last year, and at some other time since, will do it again.
Everything else is counted by the day, at the pace of the dearest of the last
three months. Something that came once, in these weeks last year, is listed as a
maybe.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mode

from .people import DAYS_AHEAD, LAST_DAY, TODAY, Coming, Row, add_months, posts_on

# Name, days between two of them, and how far off a gap may be.
RHYTHMS = [("week", 7, 2), ("2 weeks", 14, 3), ("month", 30.4, 5), ("quarter", 91.3, 9), ("6 months", 182.6, 12)]
STEP = {"month": 1, "quarter": 3, "6 months": 6}
MAYBE_FROM = 75_00  # A lone charge from last year is only worth a mention above this.
LARGE = 300_00  # A purchase above this, from a payee seen once or twice, is not everyday spending.


@dataclass(frozen=True)
class Expected:
    date: date
    text: str
    cents: int
    sure: bool
    because: str


def payee(text: str) -> str:
    """The name without store numbers and reference codes."""
    return " ".join(w for w in re.sub(r"[^A-Z]+", " ", text.upper()).split() if len(w) > 1)


def rhythm_of(rows: list[Row]) -> str | None:
    days = [r.date for r in rows]
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    if not gaps:
        return None
    if len(gaps) >= 4 and sum(d.day >= 26 or 12 <= d.day <= 16 for d in days) >= 0.85 * len(days) and sum(11 <= g <= 19 for g in gaps) >= 0.85 * len(gaps):
        if any(d.day >= 26 for d in days) and any(12 <= d.day <= 16 for d in days) and not all(13 <= g <= 15 for g in gaps):
            return "half month"
    for name, length, slack in RHYTHMS:
        fits = sum(abs(g - length) <= slack for g in gaps)
        # Two charges make a rhythm only if they are far apart and nearly the same size.
        alike = min(abs(r.cents) for r in rows) >= 0.8 * max(abs(r.cents) for r in rows)
        enough = len(gaps) >= 2 or (length > 60 and alike)
        if enough and fits >= 0.8 * len(gaps):
            return name
    return None


def next_dates(rows: list[Row], rhythm: str) -> list[date]:
    """When it comes next, or nothing if it should have come by now and didn't."""
    last, out = rows[-1].date, []
    if rhythm in ("week", "2 weeks"):
        step = 7 if rhythm == "week" else 14
        day = last
        while (day := day + timedelta(days=step)) <= LAST_DAY + timedelta(days=5):
            out.append(day)
    elif rhythm == "half month":
        for k in range(3):
            first = add_months(last.replace(day=1), k)
            out += [first.replace(day=15), add_months(first, 0, 31)]
    else:
        usual = mode(r.date.day for r in rows)
        for k in range(1, 4):
            out.append(add_months(last.replace(day=1), k * STEP[rhythm], usual))
    money_in = rows[-1].cents > 0
    # A charge can post some days off its usual date, so skip what is too close to the last one.
    due = sorted({p for d in out if (p := posts_on(d, money_in)) > last + timedelta(days=4)})
    if due and (TODAY - due[0]).days > (4 if "week" in rhythm else 7):
        return []
    return [max(d, posts_on(TODAY + timedelta(days=1), False)) if d <= TODAY else d for d in due if d <= LAST_DAY]


def careful_amount(rows: list[Row]) -> int:
    """The least of the last three paychecks, or the most of the last three bills."""
    return min(r.cents for r in rows[-3:])


def by_payee(feed: list[Row]) -> dict[tuple[str, bool], list[Row]]:
    groups: dict[tuple[str, bool], list[Row]] = defaultdict(list)
    for r in feed:
        groups[payee(r.text), r.cents > 0].append(r)
    return groups


def a_day(feed: list[Row]) -> int:
    """Everyday spending in cents a day, at the pace of the dearest of the last three months of 30 days."""
    months = [0, 0, 0]
    for (_, money_in), rows in by_payee(feed).items():
        if money_in or rhythm_of(rows):
            continue
        for r in rows:
            ago = (TODAY - r.date).days // 30
            if ago < 3 and not (-r.cents > LARGE and len(rows) <= 2):
                months[ago] -= r.cents
    return max(months) // 30


def expected(feed: list[Row], card_owed: int = 0) -> list[Expected]:
    groups = by_payee([r for r in feed if not r.pending])
    out: list[Expected] = []
    for (name, money_in), rows in groups.items():
        if not name:
            continue
        rhythm = rhythm_of(rows)
        if rhythm:
            amount = careful_amount(rows)
            why = f"every {rhythm}, last on {rows[-1].date:%b} {rows[-1].date.day}"
            if card_owed and not money_in and "CARD" in name:
                amount, why = -max(card_owed, -amount), f"{why}, and the card has more owing now" if card_owed > -amount else why
            out += [Expected(d, rows[-1].text, amount, True, why) for d in next_dates(rows, rhythm)]
            continue
        if money_in or len(rows) > 6:
            continue  # Irregular pay can't be counted on, and a payee this frequent is a shop.
        for r in rows:
            again = posts_on(add_months(r.date, 12), False)
            if TODAY < again <= LAST_DAY and (len(rows) > 1 or -r.cents >= MAYBE_FROM):
                others = [x for x in rows if x is not r]
                why = f"came on {r.date:%b} {r.date.day} last year" + (f" and {len(others)} more times since" if len(others) > 1 else " and once since" if others else ", once")
                out.append(Expected(again, r.text, min(x.cents for x in rows[-2:]) if others else r.cents, bool(others), why))
    return sorted(out, key=lambda e: (e.date, -e.cents))


@dataclass(frozen=True)
class Outlook:
    """What the rules see coming for one person."""
    expected: list[Expected]
    a_day: int

    def coming(self, maybes: bool = False) -> list[Coming]:
        bills = [Coming(e.date, e.text, e.because, e.cents) for e in self.expected if e.sure or maybes]
        days = (TODAY + timedelta(days=k) for k in range(1, DAYS_AHEAD + 1))
        return bills + [Coming(d, "Everyday spending", "", -self.a_day) for d in days]

    def bills_until(self, day: date, maybes: bool = False) -> list[Expected]:
        """What goes out by then, the largest first, with anything rarer than monthly ahead of the rest."""
        out = [e for e in self.expected if e.cents < 0 and e.date <= day and (e.sure or maybes)]
        return sorted(out, key=lambda e: (e.because.startswith(("every week", "every 2 weeks", "every half", "every month")), e.cents))


def outlook(feed: list[Row], card_owed: int = 0) -> Outlook:
    return Outlook(expected(feed, card_owed), a_day(feed))
