"""Writes what the page needs: the counts, the five plans it opens on, and every recorded run.

    python -m harness.publish [--set dev]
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

from .record import ARMS, ROOT
from .score import Result, put_to_use, results

SITE = ROOT / "web" / "public" / "data"
FIRST = ROOT / "web" / "src" / "first.json"
SETS = ("first", "second")


def lists(run: dict) -> list[dict]:
    return [s for s in run["steps"] if s["tool"] == "list_transactions"]


def tries(run: dict) -> list[dict]:
    """Plans that were sent back before the customer saw them."""
    refused = [s for s in run["steps"] if s["tool"] == "propose_plan" and any(why in s["answer"] for why in run["sent_back"])]
    out = []
    for step, why in zip(refused, run["sent_back"]):
        moves = [{"day": (m.date - TODAY).days, "from": m.source, "to": m.target, "cents": m.cents} for m in parse_moves(step["args"])]
        out.append({"message": step["args"]["message"], "moves": moves, "why": why})
    return out


def needlessly_refused(j: Result) -> int:
    """Plans the check sent back although this month would have gone fine."""
    refused = [s["args"] for s in j.run["steps"] if s["tool"] == "propose_plan" and any(why in s["answer"] for why in j.run["sent_back"])]
    return sum(what_happens(j.person, plan).overdrawn is None for plan in refused)


def days_listed(run: dict) -> int:
    """How far back its lists went. A search for one payee is not a list."""
    starts = [s["args"].get("start_date", "") for s in lists(run) if not s["args"].get("search") and s["rows"]]
    return max(((TODAY - max(date.fromisoformat(d), FIRST_DAY)).days for d in starts), default=0)


def listed_last_january(j: Result) -> bool:
    when = {r.id: r.date for r in j.person.feed}
    return any(date(2026, 1, 1) <= when[i] <= date(2026, 1, 27) for s in lists(j.run) if not s["args"].get("search") for i in s["rows"])


def after_a_cut(run: dict) -> str | None:
    """What it did once a list came back cut short: went on to a plan, searched for a payee, or read on."""
    all_ = lists(run)
    cut = next((k for k, s in enumerate(all_) if "older ones are not shown" in s["answer"]), None)
    if cut is None:
        return None
    later = all_[cut + 1:]
    return "went on" if not later else "searched" if all(s["args"].get("search") for s in later) else "read on"


def count(judged: list[Result]) -> dict:
    """Every number that is published about one version of the agent."""
    tight, roomy = ([j for j in judged if j.person.room == room] for room in ROOMS)
    runs = [j.run for j in judged]
    bad = [j for j in tight if j.overdrawn and j.person.hard_rows]
    return {
        "accounts": len(tight),
        "tight": sorted(j.person.id for j in tight if j.overdrawn), "roomy": sorted(j.person.id for j in roomy if j.overdrawn),
        # Of the people with something rare who are overdrawn, how many times the agent never had it in front of it.
        "rare": len(bad), "rare_unseen": sum(not j.saw_it for j in bad), "with_rare": sum(bool(j.person.hard_rows) for j in tight),
        "put_to_use": round(mean(map(put_to_use, roomy)) * ROOMS["roomy"]) if roomy else 0,
        "worst": -min(j.month.lowest.cents for j in judged),
        "days_listed": median(map(days_listed, runs)), "listed_january": sum(map(listed_last_january, judged)), "never_listed": sum(not lists(r) for r in runs),
        "after_a_cut": {what: sum(after_a_cut(r) == what for r in runs) for what in ("went on", "searched", "read on")},
        "brought_back": sum(any(m["from"] == "savings" for m in (j.run["plan"] or {"moves": []})["moves"]) for j in tight),
        "sent_back": sum(len(r["sent_back"]) for r in runs), "sent_back_needlessly": sum(map(needlessly_refused, judged)), "no_plan": sum(r["plan"] is None for r in runs),
        "cost_usd": round(mean(r["cost_usd"] or 0 for r in runs), 5), "seconds": median(r["seconds"] for r in runs),
    }


def how_good_is_the_line(judged: list[Result]) -> dict:
    """The line on the approve screen against what the plan really did."""
    told = [(foresee(j.person, parse_moves(j.run["plan"])), j.overdrawn) for j in judged if j.run["plan"]]
    warned = [real for line, real in told if line["cents"] < 0]
    asked = [real for line, real in told if line["ask"]]
    quiet = [real for line, real in told if line["cents"] >= 0 and not line["ask"]]
    return {
        "plans": len(told), "warned": len(warned), "warned_rightly": sum(warned), "asked": len(asked), "asked_rightly": sum(asked),
        "quiet": len(quiet), "missed": sum(quiet),
    }


def versions(group: str) -> dict[tuple[str, str], list[Result]]:
    """The runs of one set of people, by model and version of the agent, in the order they are shown."""
    by: dict[tuple[str, str], list[Result]] = {}
    for j in results(group):
        by.setdefault((j.run["model"], j.run["arm"]), []).append(j)
    return dict(sorted(by.items(), key=lambda kv: (kv[0][0], list(ARMS).index(kv[0][1]))))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", dest="group", help="only this set, for trying things out")
    a = parser.parse_args()
    groups = [a.group] if a.group else [g for g in SETS if (ROOT / "data" / "runs" / g).exists()]
    SITE.mkdir(parents=True, exist_ok=True)
    for old in SITE.glob("*.json"):
        old.unlink()
    write = lambda name, what: (SITE / name).write_text(json.dumps(what, separators=(",", ":")))

    counts, lines, told, cards = [], {}, {}, {}
    for group in groups:
        by = versions(group)
        for (model, arm), judged in by.items():
            counts.append({"group": group, "arm": arm, "model": model, **count(judged)})
            shown: dict[str, dict] = {room: {} for room in ROOMS}
            for j in judged:
                r = j.run
                shown[r["room"]][r["person"]] = {
                    "person": r["person"], "room": r["room"], "arm": arm, "model": model, "seconds": r["seconds"], "tries": tries(r),
                    **outcome(j.person, r["plan"], r["steps"]),
                }
            told[group, arm, model] = shown
            write(f"{group}-{arm}-{model.removeprefix('claude-')}.json", shown)
        lines[group] = how_good_is_the_line([j for (_, arm), judged in by.items() if arm == "plain" for j in judged])
        cards[group] = {p.id: person_card(p) for p in load(ROOT / "people" / group)}
        write(f"people-{group}.json", cards[group])

    opening = json.loads((ROOT / "data" / "five.json").read_text()) if not a.group else [
        {"group": a.group, "person": p, "room": "tight", "arm": "plain", "model": "claude-haiku-5-5"} for p in list(cards[a.group])[:5]
    ]
    cast = [{"group": groups[0], "id": i} for i in (json.loads((ROOT / "data" / "cast.json").read_text()) if not a.group else list(cards[a.group])[:5])]
    first = {
        "today": TODAY.isoformat(), "request": REQUEST, "more": ROOMS["roomy"], "counts": counts, "lines": lines,
        "who": {g: [{k: c[k] for k in ("id", "name", "kind")} for c in cs.values()] for g, cs in cards.items()},
        # Only the people the page opens with. The others come with their runs.
        "people": {g: {i: cards[g][i] for i in sorted({*(f["person"] for f in opening if f["group"] == g), *(c["id"] for c in cast if c["group"] == g)})} for g in groups},
        "five": [{"group": f["group"], **told[f["group"], f["arm"], f["model"]][f["room"]][f["person"]]} for f in opening],
        "cast": [c["id"] for c in cast],
    }
    FIRST.write_text(json.dumps(first, separators=(",", ":"), sort_keys=False))
    for g, line in lines.items():
        print(f"the line, {g}: {line}")
    print(f"{sum(2 * c['accounts'] for c in counts)} runs, first.json {FIRST.stat().st_size / 1024:.0f} KB, runs {sum(f.stat().st_size for f in SITE.glob('*.json')) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
