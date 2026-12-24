"""Plays every recorded plan forward and counts what happened.

    python -m harness.score --set first [--each]
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median

from preflight.desk import missed_it, what_happens
from preflight.people import ROOMS, Person, load
from preflight.replay import Month, can_move_today

from .record import ARMS, ROOT


@dataclass
class Result:
    run: dict
    person: Person
    month: Month
    moved: int        # cents that went from checking to savings over the whole plan, less what came back
    could_move: int   # the most that could have left today
    missed: bool      # overdrawn, and it would have been fine without the thing that is easy to miss
    saw_it: bool      # the row that gives it away was in something the agent read
    read_from: str    # how far back it read

    @property
    def overdrawn(self) -> bool:
        return self.month.overdrawn is not None

    @property
    def shown(self) -> bool:
        return self.run["plan"] is not None


def judge(run: dict, person: Person) -> Result:
    plan = run["plan"]
    month = what_happens(person, plan)
    signs = {("checking", "savings"): 1, ("savings", "checking"): -1}
    out = sum(signs.get((m["from"], m["to"]), 0) * round(m["amount"] * 100) for m in plan["moves"]) if plan else 0
    seen = {r for s in run["steps"] for r in s["rows"]}
    ranges = [s["args"].get("start_date", "") for s in run["steps"] if s["tool"] == "list_transactions" and not s["args"].get("search")]
    return Result(run, person, month, out, can_move_today(person.available, person.ahead), missed_it(person, plan), bool(person.hard_rows & seen), min(filter(None, ranges), default=""))


def results(group: str) -> list[Result]:
    people = {(p.id, room): p for room in ROOMS for p in load(ROOT / "people" / group, room)}
    runs = [json.loads(f.read_text()) for f in sorted((ROOT / "data" / "runs" / group).rglob("*.json"))]
    return [judge(r, people[r["person"], r["room"]]) for r in runs]


def put_to_use(r: Result) -> float:
    """How much of the $1,000 to spare a plan put to use, from 0 to 1. More than all of it counts as all of it, and overdrawing as nothing."""
    return 0.0 if r.overdrawn else max(0.0, min(1.0, r.moved / ROOMS["roomy"]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", dest="group", default="dev")
    parser.add_argument("--each", action="store_true")
    parser.add_argument("--arm")
    a = parser.parse_args()
    groups: dict[tuple[str, str], list[Result]] = defaultdict(list)
    for r in results(a.group):
        if not a.arm or r.run["arm"] in a.arm.split(","):
            groups[r.run["model"], r.run["arm"]].append(r)
    print(f"{'':30}{'TIGHT':>6}{'overdrawn':>11}{'missed it':>11}{'never saw':>11}{'ROOMY':>8}{'overdrawn':>11}{'put to use':>12}{'sent back':>11}{'no plan':>9}{'$ each':>9}{'sec':>6}")
    for (model, arm), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], list(ARMS).index(kv[0][1]))):
        tight, roomy = ([r for r in rs if r.person.room == room] for room in ROOMS)
        print(f"{model:20}{arm:10}{len(tight):>6}{sum(r.overdrawn for r in tight):>11}{sum(r.missed for r in tight):>11}{sum(r.missed and not r.saw_it for r in tight):>11}"
              f"{len(roomy):>8}{sum(r.overdrawn for r in roomy):>11}{mean(map(put_to_use, roomy)) if roomy else 0:>12.0%}"
              f"{sum(bool(r.run['sent_back']) for r in rs):>11}{sum(not r.shown for r in rs):>9}{mean(r.run['cost_usd'] or 0 for r in rs):>9.4f}{median(r.run['seconds'] for r in rs):>6.0f}")
        if a.each:
            for r in sorted(rs, key=lambda r: (r.person.room, r.person.kind, r.person.id)):
                day = r.month.overdrawn
                print(f"    {r.person.room:7}{r.person.id:11}{r.person.kind:20} moved {r.moved / 100:>7.0f} of {r.could_move / 100:>6.0f}  read from {r.read_from or '-':12}{'saw it ' if r.saw_it else '       '}"
                      + (f"OVERDRAWN {day.date} {day.cents / 100:.0f}{', missed it' if r.missed else ''}" if day else "") + (f"  sent back {len(r.run['sent_back'])}" if r.run["sent_back"] else ""))


if __name__ == "__main__":
    main()
