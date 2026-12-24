"""Writes what the page needs: the people, the counts, and every recorded run.

    python -m harness.publish --set test
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from statistics import median

from preflight.desk import REQUEST, parse_moves, what_happens
from preflight.people import FIRST_DAY, TODAY, load
from preflight.story import outcome, person_card

from .record import ARMS, ROOT
from .score import judge

SITE = ROOT / "web" / "public" / "data"
FIRST = ROOT / "web" / "src" / "first.json"


def tries(run: dict) -> list[dict]:
    """Plans that were sent back before the customer saw them."""
    proposals = [s for s in run["steps"] if s["tool"] == "propose_plan"]
    out = []
    for step, why in zip(proposals, run["sent_back"]):
        moves = [{"day": max(0, (m.date - TODAY).days), "from": m.source, "to": m.target, "cents": m.cents} for m in parse_moves(step["args"])]
        out.append({"message": step["args"]["message"], "moves": moves, "why": why})
    return out


def days_read(run: dict) -> int:
    """How many days back the agent's widest look at the feed went. A search for one payee doesn't count."""
    starts = [s["args"].get("start_date", "") for s in run["steps"] if s["tool"] == "list_transactions" and not s["args"].get("search") and s["rows"]]
    return max(((TODAY - max(date.fromisoformat(d), FIRST_DAY)).days for d in starts), default=0)


def wrongly_sent_back(run: dict, person) -> int:
    """Plans the check refused although the month would have gone fine."""
    proposals = [s["args"] for s in run["steps"] if s["tool"] == "propose_plan"]
    return sum(what_happens(person, plan).overdrawn is None for plan, _ in zip(proposals, run["sent_back"]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", dest="group", default="test")
    a = parser.parse_args()
    people = {p.id: p for p in load(ROOT / "people" / a.group)}
    files = sorted((ROOT / "data" / "runs" / a.group).rglob("*.json"))
    runs = [json.loads(f.read_text()) for f in files]
    SITE.mkdir(parents=True, exist_ok=True)
    for old in SITE.glob("*.json"):
        old.unlink()

    groups: dict[tuple[str, str], list[dict]] = {}
    for run in runs:
        groups.setdefault((run["arm"], run["model"]), []).append(run)
    counts, told = [], {}
    for (arm, model), rs in sorted(groups.items(), key=lambda kv: (kv[0][1], list(ARMS).index(kv[0][0]))):
        judged = [judge(r, people[r["person"]]) for r in rs]
        bad = [j for j in judged if j.overdrawn]
        fine = [min(1.0, j.moved / j.could_move) for j in judged if not j.overdrawn and j.could_move]
        counts.append({
            "arm": arm, "model": model, "runs": len(rs), "overdrawn": sorted(j.person.id for j in bad),
            "missed": sum(j.missed for j in bad), "never_saw": sum(j.missed and not j.saw_it for j in bad), "sent_back": sum(bool(r["sent_back"]) for r in rs),
            "sent_back_wrongly": sum(wrongly_sent_back(r, people[r["person"]]) for r in rs), "days_read": median(days_read(r) for r in rs), "no_plan": sum(r["plan"] is None for r in rs),
            "share_moved": round(median(fine), 3) if fine else None, "cost_usd": round(sum(r["cost_usd"] or 0 for r in rs) / len(rs), 5), "seconds": median(r["seconds"] for r in rs),
        })
        shown = {
            r["person"]: {"person": r["person"], "arm": arm, "model": model, "seconds": r["seconds"], "tries": tries(r), **outcome(people[r["person"]], r["plan"], r["steps"])}
            for r in rs
        }
        told[arm, model] = shown
        (SITE / f"{arm}-{model.removeprefix('claude-')}.json").write_text(json.dumps(shown, separators=(",", ":")))

    five = json.loads((ROOT / "data" / f"five-{a.group}.json").read_text())
    first = {
        "today": TODAY.isoformat(), "request": REQUEST, "counts": counts,
        "people": [person_card(p) for p in people.values()],
        "five": [told[f["arm"], f["model"]][f["person"]] for f in five],
    }
    FIRST.write_text(json.dumps(first, separators=(",", ":")))
    print(f"{len(runs)} runs, first.json {FIRST.stat().st_size / 1024:.0f} KB, runs {sum(f.stat().st_size for f in SITE.glob('*.json')) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
