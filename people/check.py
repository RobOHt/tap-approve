"""Checks that every person file is sound, and shows how tight each month is.

    python people/check.py people/test

It knows nothing about how a feed gets read. It only builds the feed and plays the month.
"""
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from preflight.people import LAST_DAY, TODAY, Coming, dates_of, load, posts_on, cents  # noqa: E402
from preflight.replay import can_move_today, play  # noqa: E402

KINDS = {"every month", "every three months", "every six months", "uneven dates", "once a year", "no name", "card", "bill ended", "pay ended"}


def as_it_looks(person) -> int:
    """What could move if the hard part goes unnoticed."""
    ahead = [c for c in person.ahead if not c.hard]
    for item in person.money:
        if item.get("hard") and "last" in item:
            again = {**item, "next": item["last"]}
            again.pop("last")
            for day in dates_of(again):
                posted = posts_on(day, item["amount"] > 0)
                if TODAY < posted <= LAST_DAY:
                    ahead.append(Coming(posted, item["text"], item["what"], cents(item["amount"])))
    return can_move_today(person.available, ahead)


def main() -> int:
    people, wrong = load(sys.argv[1]), 0
    print(f"{'id':12}{'kind':20}{'rows':>5}{'available':>11}{'can move':>10}{'looks like':>12}  lowest day")
    for p in people:
        problems = []
        month = play(p.available, p.ahead)
        spare = can_move_today(p.available, p.ahead)
        hard = [m for m in p.money if m.get("hard")]
        if p.kind not in KINDS:
            problems.append(f"unknown kind {p.kind!r}")
        if month.overdrawn:
            problems.append("overdrawn with no plan at all")
        elif not 50_00 <= spare <= 1500_00:
            problems.append("what can move should be between $50 and $1,500")
        if (p.kind == "every month") == bool(hard):
            problems.append("every kind but 'every month' needs exactly one hard item, and that kind has none")
        if hard and not p.hard_rows:
            problems.append("the hard item never shows in the feed")
        if hard and "last" not in hard[0] and not any(c.hard for c in p.ahead):
            problems.append("the hard bill does not come in the month ahead")
        if hard and p.kind != "bill ended" and as_it_looks(p) - spare < 300_00:
            problems.append("missing the hard part should make at least $300 more look free")
        if hard and not p.clue:
            problems.append("needs a clue")
        in_60 = [r for r in p.feed if r.date >= TODAY - timedelta(days=60)]
        balance = p.available
        for r in sorted(in_60, key=lambda r: r.date, reverse=True):
            balance -= r.cents
            if balance < 0:
                problems.append(f"the balance would have been below zero on {r.date}")
                break
        if len(p.feed) < 200:
            problems.append("fewer than 200 rows, too quiet for a real account")
        wrong += bool(problems)
        print(f"{p.id:12}{p.kind:20}{len(p.feed):>5}{p.available / 100:>11.2f}{spare / 100:>10.2f}{as_it_looks(p) / 100:>12.2f}  {month.lowest.date}" + "".join(f"\n    ! {x}" for x in problems))
    print(f"\n{len(people)} people, {wrong} with problems. {dict(Counter(p.kind for p in people))}")
    return wrong


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
