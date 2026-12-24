"""Ties the recordings to the code and to every number that is published."""
import json
from pathlib import Path

import pytest

from harness.record import ARMS
from harness.score import results
from preflight import bills, bills_before
from preflight.desk import Desk
from preflight.people import ROOMS, load

ROOT = Path(__file__).resolve().parent.parent
GROUPS = [g for g in ("dev", "test", "after") if (ROOT / "data" / "runs" / g).exists()]


@pytest.mark.parametrize("group", GROUPS)
def test_every_recorded_answer_is_what_the_tools_say_today(group):
    people = {(p.id, room): p for room in ROOMS for p in load(ROOT / "people" / ("test" if group == "after" else group), room)}
    # The practice runs and the forty were recorded with the rules as they were before.
    rules = bills.outlook if group == "after" else bills_before.outlook
    files = list((ROOT / "data" / "runs" / group).rglob("*.json"))
    assert files
    for file in files:
        run = json.loads(file.read_text())
        desk = Desk(people[run["person"], run["room"]], **{k: True for k in ARMS[run["arm"]].get("tools", [])}, rules=rules)
        for step in run["steps"]:
            assert desk.call(step["tool"], step["args"]) == step["answer"], f"{file} {step['tool']}"
        assert desk.plan == run["plan"] and desk.sent_back == run["sent_back"]


@pytest.mark.skipif("test" not in GROUPS, reason="no recordings yet")
@pytest.mark.parametrize("group", [g for g in GROUPS if g != "dev"])
def test_every_arm_has_every_account_once(group):
    accounts = sorted((p.id, room) for room in ROOMS for p in load(ROOT / "people" / "test"))
    seen: dict = {}
    for r in results(group):
        seen.setdefault((r.run["arm"], r.run["model"]), []).append((r.person.id, r.person.room))
    assert seen and all(sorted(who) == accounts for who in seen.values())


@pytest.mark.skipif("test" not in GROUPS, reason="no recordings yet")
def test_the_page_shows_the_same_counts():
    page = {(c["group"], c["arm"], c["model"]): (c["tight"], c["roomy"]) for c in json.loads((ROOT / "web" / "src" / "first.json").read_text())["counts"]}
    mine: dict = {}
    for group, r in [(g, r) for g in ("test", "after") if g in GROUPS for r in results(g)]:
        both = mine.setdefault((group, r.run["arm"], r.run["model"]), ([], []))
        if r.overdrawn:
            both[r.person.room == "roomy"].append(r.person.id)
    assert page == {k: (sorted(tight), sorted(roomy)) for k, (tight, roomy) in mine.items()}
