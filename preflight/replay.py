"""Plays the month ahead, day by day, with a plan in it."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .people import DAYS_AHEAD, TODAY, Coming, bank_days_after

# Moving money back from savings takes 3 to 6 bank days. The replay uses the slow end.
SAVINGS_TO_CHECKING_DAYS = 6


@dataclass(frozen=True)
class Move:
    date: date
    source: str  # "checking" or "savings"
    target: str  # "savings", "checking" or "purchase"
    cents: int


@dataclass(frozen=True)
class Day:
    date: date
    cents: int
    events: tuple[Coming, ...]


@dataclass(frozen=True)
class Month:
    days: tuple[Day, ...]

    @property
    def lowest(self) -> Day:
        return min(self.days, key=lambda d: d.cents)

    @property
    def overdrawn(self) -> Day | None:
        """The first day that ends below zero."""
        return next((d for d in self.days if d.cents < 0), None)


def as_events(moves: list[Move]) -> list[Coming]:
    out = []
    for m in moves:
        day = max(m.date, TODAY)
        if m.source == "checking":
            what = "Moved to savings" if m.target == "savings" else "Purchase"
            out.append(Coming(day, "PLAN", what, -m.cents))
        elif m.target == "checking":
            out.append(Coming(bank_days_after(day, SAVINGS_TO_CHECKING_DAYS), "PLAN", "Back from savings", m.cents))
    return out


def play(start: int, ahead: list[Coming], moves: list[Move] = ()) -> Month:
    """Balances at the end of each day. What comes in on a day counts before what goes out."""
    events = [*ahead, *as_events(list(moves))]
    balance, days = start, []
    for k in range(DAYS_AHEAD + 1):
        day = TODAY + timedelta(days=k)
        todays = tuple(sorted((e for e in events if e.date == day), key=lambda e: -e.cents))
        balance += sum(e.cents for e in todays)
        days.append(Day(day, balance, todays))
    return Month(tuple(days))


def can_move_today(start: int, ahead: list[Coming]) -> int:
    """The most that can leave today without any day of this month ending below zero."""
    return max(0, play(start, ahead).lowest.cents)
