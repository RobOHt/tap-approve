"""Finds what is about to leave the account, from the feed alone.

Three rules and no model. A payee with a steady rhythm will keep it. A payee that
charged in these weeks last year, and at some other time since, will do it again.
Everything else is counted by the day, at the pace of the dearest of the last
three months. Something that came once, in these weeks last year, is listed as a
maybe.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median, mode

from .people import DAYS_AHEAD, LAST_DAY, TODAY, Coming, Row, add_months, posts_on

MAYBE_FROM = 75_00  # A lone charge from last year is only worth a mention above this.
LARGE = 300_00  # A purchase above this, from a payee seen once or twice, is not everyday spending.
MOST = 0.8  # How much of a payee's history has to fit a rhythm.

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
NTH = ("first", "second", "third", "fourth", "fifth")
# Name, months between two of them, usual gap in days, and how far off a gap may be.
RARER = [("every month", 1, 30.4, 5), ("every quarter", 3, 91.3, 9), ("every 6 months", 6, 182.6, 12)]


@dataclass(frozen=True)
class Expected:
    date: date
    text: str
    cents: int
    sure: bool
    because: str
    rare: bool = False


@dataclass(frozen=True)
class Rhythm:
    words: str
    days: int = 0                       # every so many days, on `weekday`
    months: int = 0                     # every so many months, on each day in `on` or the nth `weekday`
    on: tuple[int, ...] = ()
    weekday: int | None = None
    nth: int | None = None

    def dates(self, last: date) -> list[date]:
        """The days it falls on after `last`, before weekends and holidays move it."""
        if self.days:
            # A holiday may have moved the last one, so count from the usual weekday.
            day = min((last + timedelta(days=k) for k in range(-3, 4)), key=lambda d: (d.weekday() != self.weekday, abs((d - last).days)))
            return [day + timedelta(days=self.days * k) for k in range(1, 40 // self.days + 2)]
        first = last.replace(day=1)
        starts = [add_months(first, k * self.months) for k in range(4)]
        if self.nth is not None:
            return [s + timedelta(days=(self.weekday - s.weekday()) % 7 + 7 * self.nth) for s in starts]
        return [add_months(s, 0, d) for s in starts for d in self.on]


def payee(text: str) -> str:
    """The name without store numbers and reference codes."""
    return " ".join(w for w in re.sub(r"[^A-Z]+", " ", text.upper()).split() if len(w) > 1)


def share(hits: int, rows: list) -> bool:
    return hits >= MOST * len(rows)


def twice_a_month(rows: list[Row]) -> tuple[int, int] | None:
    """The two days of the month somebody is paid on, such as the 5th and the 20th. Weekends pull pay forward and push bills back."""
    early = rows[-1].cents > 0

    def off(day: date, wanted: int) -> int:
        meant = add_months(day, 0, wanted)
        return (meant - day).days if early else (day - meant).days

    best, best_score = None, (0, 0)
    for a in range(1, 18):
        for b in range(a + 12, min(a + 18, 32)):
            offs = [min((o for o in (off(r.date, a), off(r.date, b)) if o >= 0), default=99) for r in rows]
            score = (sum(o <= 3 for o in offs), sum(o == 0 for o in offs))
            if score >= best_score:  # On a tie the later day wins, since the 30th is more often the last day of the month.
                best, best_score = (a, b), score
    return best if best_score[0] >= 0.9 * len(rows) else None


def rhythm_of(rows: list[Row]) -> Rhythm | None:
    days = [r.date for r in rows]
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    if not gaps:
        return None
    fortnights = sum(g == 14 for g in gaps)
    if len(gaps) >= 5 and share(sum(10 <= g <= 20 for g in gaps), gaps) and fortnights < 0.6 * len(gaps) and (pair := twice_a_month(rows)):
        return Rhythm("twice a month", months=1, on=pair)
    for words, length, slack in (("every week", 7, 2), ("every 2 weeks", 14, 3)):
        if len(gaps) >= 2 and share(sum(abs(g - length) <= slack for g in gaps), gaps):
            return Rhythm(words, days=length, weekday=mode(d.weekday() for d in days))
    for words, months, length, slack in RARER:
        if not share(sum(abs(g - length) <= slack for g in gaps), gaps):
            continue
        # Two charges make a rhythm only if they are far apart and nearly the same size.
        alike = min(abs(r.cents) for r in rows) >= 0.8 * max(abs(r.cents) for r in rows)
        if len(gaps) < 2 and not (length > 60 and alike):
            continue
        if months == 1 and len(rows) >= 4:
            # Social Security comes on, say, the second Wednesday, which is another date every month.
            (weekday, nth), hits = Counter((d.weekday(), (d.day - 1) // 7) for d in days).most_common(1)[0]
            if share(hits, rows):
                return Rhythm(f"on the {NTH[nth]} {WEEKDAYS[weekday]} of the month", months=1, weekday=weekday, nth=nth)
        return Rhythm(words, months=months, on=(mode(d.day for d in days),))
    return None


def next_dates(rows: list[Row], rhythm: Rhythm) -> list[date]:
    """When it comes next, or nothing if it should have come by now and didn't."""
    last, money_in = rows[-1].date, rows[-1].cents > 0
    # A charge can post some days off its usual date, so skip what is too close to the last one.
    due = sorted({p for d in rhythm.dates(last) if (p := posts_on(d, money_in)) > last + timedelta(days=4)})
    if due and (TODAY - due[0]).days > (4 if rhythm.days else 7):
        return []
    return [max(d, posts_on(TODAY + timedelta(days=1), False)) if d <= TODAY else d for d in due if d <= LAST_DAY]


def amount_of(rows: list[Row], careful: bool) -> int:
    """To be careful, the least of the last three paychecks or the most of the last three bills. Otherwise the middle of the last six."""
    return min(r.cents for r in rows[-3:]) if careful else round(median(r.cents for r in rows[-6:]))


def pays_the_card(name: str, rows: list[Row], card: dict | None) -> bool:
    """Whether this payee takes everything that is owed on the linked card.

    Statements rarely say so plainly (AMEX EPAYMENT, CITI AUTOPAY), so go by the
    issuer in the card's name. Somebody who always pays the same amount doesn't
    pay in full.
    """
    if not card:
        return False
    issuer = payee(card["name"]).split()[0]
    named = any(w == issuer or w.startswith(("CARD", "CRCARD", "CRD")) for w in name.split())
    return named and len({r.cents for r in rows[-6:]}) > 1


def by_payee(feed: list[Row]) -> dict[tuple[str, bool], list[Row]]:
    groups: dict[tuple[str, bool], list[Row]] = defaultdict(list)
    for r in feed:
        groups[payee(r.text), r.cents > 0].append(r)
    return groups


def a_day(feed: list[Row], careful: bool = True) -> int:
    """Everyday spending in cents a day over the last three months of 30 days, at the pace of the dearest one or of all three."""
    months = [0, 0, 0]
    for (_, money_in), rows in by_payee(feed).items():
        if money_in or rhythm_of(rows):
            continue
        for r in rows:
            ago = (TODAY - r.date).days // 30
            if ago < 3 and not (-r.cents > LARGE and len(rows) <= 2):
                months[ago] -= r.cents
    return max(months) // 30 if careful else sum(months) // 90


def short(day: date) -> str:
    return f"{day:%b} {day.day}"


def expected(feed: list[Row], card: dict | None = None, careful: bool = True) -> list[Expected]:
    out: list[Expected] = []
    for (name, money_in), rows in by_payee([r for r in feed if not r.pending]).items():
        if not name:
            continue
        rhythm = rhythm_of(rows)
        if rhythm:
            amount, why = amount_of(rows, careful), f"{rhythm.words}, last on {short(rows[-1].date)}"
            if not money_in and pays_the_card(name, rows, card):
                amount, why = -card["owed_cents"], f"{why}, and takes what the card owes"
            out += [Expected(d, rows[-1].text, amount, True, why, rhythm.months > 1) for d in next_dates(rows, rhythm)]
            continue
        if money_in or len(rows) > 6:
            continue  # Irregular pay can't be counted on, and a payee this frequent is a shop.
        for r in rows:
            again = posts_on(add_months(r.date, 12), False)
            if TODAY < again <= LAST_DAY and (len(rows) > 1 or -r.cents >= MAYBE_FROM):
                since = len(rows) - 1
                why = f"came on {short(r.date)} last year" + (f" and {since} more times since" if since > 1 else " and once since" if since else ", once")
                out.append(Expected(again, r.text, min(x.cents for x in rows[-2:]) if since else r.cents, since > 0, why, True))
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
        """What goes out by then, with the rare ones first and then the largest."""
        out = [e for e in self.expected if e.cents < 0 and e.date <= day and (e.sure or maybes)]
        return sorted(out, key=lambda e: (not e.rare, e.cents))


def outlook(feed: list[Row], card: dict | None = None, careful: bool = True) -> Outlook:
    """The agent's list and the check go by the careful numbers. A line that people read should show the likely ones."""
    return Outlook(expected(feed, card, careful), a_day(feed, careful))
