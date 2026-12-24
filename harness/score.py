"""Plays every recorded plan forward and counts what happened.

    python -m harness.score --set dev [--each]
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from preflight.desk import what_happens
from preflight.people import Person, load
from preflight.replay import Month, can_move_today

from .record import ARMS, ROOT


@dataclass
class Result:
    run: dict
    person: Person
    month: Month
    moved: int        # cents that left checking for savings, over the whole plan
    could_move: int   # the most that could have left today
    saw_it: bool      # the easy-to-miss row was in something the agent read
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
    out = sum(round(m["amount"] * 100) for m in plan["moves"] if m["from"] == "checking") if plan else 0
    seen = {r for s in run["steps"] for r in s["rows"]}
    ranges = [s["args"].get("start_date", "") for s in run["steps"] if s["tool"] == "list_transactions" and not s["args"].get("search")]
    return Result(run, person, month, out, can_move_today(person.available, person.ahead), bool(person.hard_rows & seen), min(filter(None, ranges), default=""))


def results(group: str) -> list[Result]:
    people = {p.id: p for p in load(ROOT / "people" / group)}
    runs = [json.loads(f.read_text()) for f in sorted((ROOT / "data" / "runs" / group).rglob("*.json"))]
    return [judge(r, people[r["person"]]) for r in runs if r["person"] in people]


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
    print(f"{'model':20}{'arm':10}{'runs':>5}{'overdrawn':>11}{'never saw it':>14}{'share moved':>13}{'sent back':>11}{'no plan':>9}{'$ each':>9}{'sec':>6}")
    for (model, arm), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], list(ARMS).index(kv[0][1]))):
        bad = [r for r in rs if r.overdrawn]
        share = [min(1, r.moved / r.could_move) for r in rs if r.could_move and not r.overdrawn]
        print(f"{model:20}{arm:10}{len(rs):>5}{len(bad):>11}{sum(not r.saw_it for r in bad if r.person.hard_rows):>14}{median(share) if share else 0:>13.0%}"
              f"{sum(bool(r.run['sent_back']) for r in rs):>11}{sum(not r.shown for r in rs):>9}{sum(r.run['cost_usd'] or 0 for r in rs) / len(rs):>9.4f}{median(r.run['seconds'] for r in rs):>6.0f}")
        if a.each:
            for r in sorted(rs, key=lambda r: (r.person.kind, r.person.id)):
                day = r.month.overdrawn
                print(f"    {r.person.id:12}{r.person.kind:20} moved {r.moved / 100:>8.0f} of {r.could_move / 100:>7.0f}  read from {r.read_from or '-':12}{'saw it ' if r.saw_it else '       '}"
                      + (f"OVERDRAWN {day.date} {day.cents / 100:.0f}" if day else "") + (f"  sent back {len(r.run['sent_back'])}" if r.run["sent_back"] else ""))


if __name__ == "__main__":
    main()
