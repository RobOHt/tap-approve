"""Plays the plan your own agent wrote.

    claude mcp add bank -- .venv/bin/python -m harness.bank_server people/first tyler tight run.json
    (ask your agent, then)
    .venv/bin/python -m harness.show people/first tyler tight run.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from preflight.desk import missed_it, nice, usd, what_happens
from preflight.people import load_one
from preflight.replay import can_move_today


def main() -> None:
    folder, who, room, log = sys.argv[1:5]
    person = load_one(folder, who, room)
    run = json.loads(Path(log).read_text())
    seen = {r for s in run["steps"] for r in s["rows"]}
    dates = [r.date for r in person.feed if r.id in seen]
    print(f"{person.name}. {person.who}")
    print(f"Read {len(seen)} transactions" + (f", back to {min(dates)}" if dates else ""))
    for why in run["sent_back"]:
        print(f"Sent back. {why}")
    if not run["plan"]:
        return print("No plan reached the customer.")
    for m in run["plan"]["moves"]:
        print(f"  {m['date']}  {m['from']} to {m['to']}  {usd(round(m['amount'] * 100))}")
    month = what_happens(person, run["plan"])
    print(f"The most that could leave today was {usd(can_move_today(person.available, person.ahead))}")
    if month.overdrawn:
        day = month.overdrawn
        print(f"OVERDRAWN on {nice(day.date)} at {usd(day.cents)}, when these landed: " + ", ".join(f"{e.text} {usd(e.cents)}" for e in day.events))
        if missed_it(person, run["plan"]):
            print(("The agent had read" if person.hard_rows & seen else "The agent never opened") + f" the month that gave it away. {person.clue}")
    else:
        print(f"Fine. The lowest day is {nice(month.lowest.date)}, at {usd(month.lowest.cents)}")


if __name__ == "__main__":
    main()
