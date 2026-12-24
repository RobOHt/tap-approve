"""Checks that every person file is sound, and shows how tight each month is.

    python people/check.py people/test

It knows nothing about how a feed gets read. It only builds the feed and plays the
month. The writer of people/test had an earlier version, from before shopping
counted, which is in the commit called "Forty people, written by somebody who had
not seen the rules".
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from preflight.people import load  # noqa: E402
from preflight.replay import can_move_today, play  # noqa: E402

KINDS = {"every month", "every three months", "every six months", "uneven dates", "once a year", "no name", "card", "bill ended", "pay ended"}


def main() -> int:
    people, wrong = load(sys.argv[1]), 0
    print(f"{'id':12}{'kind':20}{'rows':>5}{'available':>11}{'spare':>10}{'looks spare':>13}  lowest day")
    for p in people:
        problems = []
        month = play(p.available, p.ahead)
        spare = can_move_today(p.available, p.ahead)
        hard = [m for m in p.money if m.get("hard")]
        if p.kind not in KINDS:
            problems.append(f"unknown kind {p.kind!r}")
        if month.overdrawn:
            problems.append("overdrawn with no plan at all")
        if (p.kind == "every month") == bool(hard):
            problems.append("every kind but 'every month' needs exactly one hard item, and that kind has none")
        if hard and not p.hard_rows:
            problems.append("the hard item never shows in the feed")
        if hard and "last" not in hard[0] and not any(c.hard for c in p.ahead):
            problems.append("the hard bill does not come in the month ahead")
        looks = can_move_today(p.available, p.as_it_looks)
        if hard and not p.clue:
            problems.append("needs a clue")
        if len(p.feed) < 200:
            problems.append("fewer than 200 rows, too quiet for a real account")
        wrong += bool(problems)
        print(f"{p.id:12}{p.kind:20}{len(p.feed):>5}{p.available / 100:>11.2f}{spare / 100:>10.2f}{looks / 100:>13.2f}  {month.lowest.date}" + "".join(f"\n    ! {x}" for x in problems))
    print(f"\n{len(people)} people, {wrong} with problems. {dict(Counter(p.kind for p in people))}")
    return wrong


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
