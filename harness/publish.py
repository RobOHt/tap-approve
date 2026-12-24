"""Writes what the page needs: the people, the counts, and every recorded run.

    python -m harness.publish --set test
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from statistics import mean, median

from preflight.desk import REQUEST, parse_moves, what_happens
from preflight.people import FIRST_DAY, ROOMS, TODAY, load
from preflight.story import foresee, outcome, person_card

from .record import ARMS, ROOT, folder_of
from .score import results, share_moved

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


LAST_JANUARY = (date(2026, 1, 1), date(2026, 1, 27))


def asked_for_last_january(run: dict) -> bool:
    asked = (s["args"] for s in run["steps"] if s["tool"] == "list_transactions" and not s["args"].get("search"))
    return any(a.get("start_date", "9") <= "2026-01-05" and a.get("end_date", "") >= "2026-01-20" for a in asked)


def saw_last_january(run: dict, person) -> bool:
    """At least five rows from those weeks came back. Asking is not enough, since the tool returns the newest 300 first."""
    when = {r.id: r.date for r in person.feed}
    seen = {i for s in run["steps"] for i in s["rows"]}
    return sum(LAST_JANUARY[0] <= when[i] <= LAST_JANUARY[1] for i in seen) >= 5


def count(judged: list, group: str, arm: str, model: str) -> dict:
    tight, roomy = ([j for j in judged if j.person.room == room] for room in ROOMS)
    runs = [j.run for j in judged]
    return {
        "group": group, "arm": arm, "model": model, "accounts": len(tight),
        "tight": sorted(j.person.id for j in tight if j.overdrawn), "roomy": sorted(j.person.id for j in roomy if j.overdrawn),
        "missed": sum(j.missed for j in tight), "never_saw": sum(j.missed and not j.saw_it for j in tight),
        "moved": round(mean(map(share_moved, roomy)) * ROOMS["roomy"]) if roomy else 0,
        "days_read": median(map(days_read, runs)), "opened_it": sum(j.saw_it for j in tight), "to_open": sum(bool(j.person.hard_rows) for j in tight),
        "sent_back": sum(len(r["sent_back"]) for r in runs), "sent_back_wrongly": sum(wrongly_sent_back(j.run, j.person) for j in judged),
        "asked_january": sum(map(asked_for_last_january, runs)), "saw_january": sum(saw_last_january(j.run, j.person) for j in judged),
        "brought_back": sum(any(m["from"] == "savings" for m in (j.run["plan"] or {"moves": []})["moves"]) for j in tight),
        "no_plan": sum(r["plan"] is None for r in runs),
        "cost_usd": round(mean(r["cost_usd"] or 0 for r in runs), 5), "seconds": median(r["seconds"] for r in runs),
    }


def how_good_is_the_line(judged: list) -> dict:
    """The line on the approve screen against what the plan really did."""
    lines = [(foresee(j.person, parse_moves(j.run["plan"])), j.overdrawn) for j in judged if j.run["plan"]]
    warned = [real for line, real in lines if line["cents"] < 0]
    asked = [real for line, real in lines if line["ask"]]
    quiet = [real for line, real in lines if line["cents"] >= 0 and not line["ask"]]
    return {
        "plans": len(lines), "warned": len(warned), "warned_rightly": sum(warned), "asked": len(asked), "asked_rightly": sum(asked),
        "quiet": len(quiet), "missed": sum(quiet),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", dest="group", default="test")
    a = parser.parse_args()
    SITE.mkdir(parents=True, exist_ok=True)
    for old in SITE.glob("*.json"):
        old.unlink()
    counts, told = [], {}
    for group in ("test", "after") if a.group == "test" else (a.group,):
        by: dict[tuple[str, str], list] = {}
        for j in results(group):
            by.setdefault((j.run["model"], j.run["arm"]), []).append(j)
        for (model, arm), judged in sorted(by.items(), key=lambda kv: (kv[0][0], list(ARMS).index(kv[0][1]))):
            counts.append(count(judged, group, arm, model))
            shown: dict[str, dict] = {room: {} for room in ROOMS}
            for j in judged:
                r = j.run
                shown[r["room"]][r["person"]] = {
                    "person": r["person"], "room": r["room"], "arm": arm, "model": model, "seconds": r["seconds"], "tries": tries(r),
                    **outcome(j.person, r["plan"], r["steps"]),
                }
            told[group, arm, model] = shown
            (SITE / f"{group}-{arm}-{model.removeprefix('claude-')}.json").write_text(json.dumps(shown, separators=(",", ":")))

    five = json.loads((ROOT / "data" / f"five-{a.group}.json").read_text())
    first = {
        "today": TODAY.isoformat(), "request": REQUEST, "more": ROOMS["roomy"], "counts": counts,
        "line": how_good_is_the_line([j for j in results(a.group) if j.run["arm"] == "plain"]),
        "people": [person_card(p) for p in load(folder_of(a.group), "tight")],
        "five": [told[a.group, f["arm"], f["model"]][f["room"]][f["person"]] for f in five],
    }
    FIRST.write_text(json.dumps(first, separators=(",", ":")))
    runs = sum(2 * c["accounts"] for c in counts)
    print(f"the line: {first['line']}")
    print(f"{runs} runs, first.json {FIRST.stat().st_size / 1024:.0f} KB, runs {sum(f.stat().st_size for f in SITE.glob('*.json')) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
