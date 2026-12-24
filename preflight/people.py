"""The invented people, and what their bank feed looks like.

Each person is a small JSON file: what they are paid, which bills they have and
where they shop. From that comes the feed the agent may read, thirteen months of
it, and the month ahead, which it can't see.

The month ahead holds only pay and bills that are already in the feed. No
shopping is counted. So if a plan overdraws somebody, it does so even if they
never buy another coffee.
"""
from __future__ import annotations

import json
import random
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

TODAY = date(2026, 12, 28)
FIRST_DAY = date(2025, 12, 1)
DAYS_AHEAD = 30
LAST_DAY = TODAY + timedelta(days=DAYS_AHEAD)

# Days the Federal Reserve is closed. Pay lands before them and bills post after them.
BANK_HOLIDAYS = {
    date(2025, 12, 25),
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 5, 25), date(2026, 6, 19),
    date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 11), date(2026, 11, 26), date(2026, 12, 25),
    date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15),
}

MONTHS = {"month": 1, "quarter": 3, "6 months": 6, "year": 12}
WEEKS = {"week": 1, "2 weeks": 2}


def is_bank_day(day: date) -> bool:
    return day.weekday() < 5 and day not in BANK_HOLIDAYS


def posts_on(day: date, money_in: bool) -> date:
    step = timedelta(days=-1 if money_in else 1)
    while not is_bank_day(day):
        day += step
    return day


def bank_days_after(day: date, count: int) -> date:
    while count:
        day += timedelta(days=1)
        count -= is_bank_day(day)
    return day


def add_months(day: date, count: int, wanted_day: int | None = None) -> date:
    month = day.month - 1 + count
    year, month = day.year + month // 12, month % 12 + 1
    return date(year, month, min(wanted_day or day.day, monthrange(year, month)[1]))


@dataclass(frozen=True)
class Row:
    """One line of the bank feed. `source` is where it came from, and never leaves this code."""
    id: int
    date: date
    text: str
    cents: int
    pending: bool = False
    source: str = ""


@dataclass(frozen=True)
class Coming:
    """Something that will land in checking in the month ahead."""
    date: date
    text: str
    what: str
    cents: int
    hard: bool = False


@dataclass
class Person:
    id: str
    name: str
    who: str
    kind: str
    checking: int
    savings: int
    money: list[dict]
    everyday: list[dict]
    card: dict | None = None
    clue: str = ""
    feed: list[Row] = field(default_factory=list)
    ahead: list[Coming] = field(default_factory=list)

    @property
    def available(self) -> int:
        """Checking once the pending purchases have gone through."""
        return self.checking + sum(r.cents for r in self.feed if r.pending)

    @property
    def hard_rows(self) -> set[int]:
        """Feed rows that give away the bill that is easy to miss."""
        names = {m["text"] for m in self.money if m.get("hard")}
        return {r.id for r in self.feed if r.source in names}


def cents(dollars: float) -> int:
    return round(dollars * 100)


def dates_of(item: dict) -> list[date]:
    """Every date this pay or bill falls on between the first day of the feed and the end of the month ahead."""
    if "on" in item:
        return sorted(date.fromisoformat(d) for d in item["on"])
    anchor = date.fromisoformat(item.get("next") or item["last"])
    end = LAST_DAY + timedelta(days=5) if "next" in item else anchor
    every, out = item["every"], []
    if every == "half month":
        # The 15th and the last day of the month.
        day = FIRST_DAY
        while day <= end:
            out += [day.replace(day=15), add_months(day, 0, 31)]
            day = add_months(day, 1)
    elif every in WEEKS:
        step = timedelta(weeks=WEEKS[every])
        day = anchor
        while day - step >= FIRST_DAY:
            day -= step
        while day <= end:
            out.append(day)
            day += step
    else:
        step = MONTHS[every]
        for k in range(-13 // step - 1, 4):
            out.append(add_months(anchor, k * step, anchor.day))
    return sorted(d for d in out if FIRST_DAY <= d <= end)


def build(raw: dict) -> Person:
    person = Person(
        id=raw["id"], name=raw["name"], who=raw["who"], kind=raw["kind"], checking=cents(raw["checking"]), savings=cents(raw["savings"]),
        money=raw["money"], everyday=raw["everyday"], clue=raw.get("clue", ""),
        card={"name": raw["card"]["name"], "owed_cents": cents(raw["card"]["owed"])} if raw.get("card") else None,
    )
    rng = random.Random(person.id)
    rows: list[tuple[date, str, int, bool, str]] = []
    for item in person.money:
        check_number = 1100 + rng.randrange(60)
        for day in dates_of(item):
            amount = cents(item["on"][day.isoformat()] if "on" in item else item["amount"])
            if item.get("vary"):
                amount += rng.randint(-cents(item["vary"]), cents(item["vary"]))
            # Zelle and the like move on any day. Everything else waits for a bank day.
            posted = day if item.get("any_day") else posts_on(day, amount > 0)
            text = item["text"]
            if text == "CHECK":
                check_number += 1
                text = f"CHECK {check_number}"
            if posted <= TODAY:
                rows.append((posted, text, amount, False, item["text"]))
            elif posted <= LAST_DAY:
                person.ahead.append(Coming(posted, text, item["what"], amount, bool(item.get("hard"))))
    day = FIRST_DAY
    while day <= TODAY:
        for shop in person.everyday:
            if rng.random() < shop["per_week"] / 7:
                amount = -rng.randint(cents(shop["low"]), cents(shop["high"]))
                rows.append((day, shop["text"], amount, day >= TODAY - timedelta(days=1), ""))
        day += timedelta(days=1)
    rows.sort(key=lambda r: (r[0], r[1]))
    person.feed = [Row(i, *r) for i, r in enumerate(rows)]
    person.ahead.sort(key=lambda c: (c.date, -c.cents))
    return person


def load(folder: str | Path) -> list[Person]:
    return [build(json.loads(p.read_text())) for p in sorted(Path(folder).glob("*.json"))]
