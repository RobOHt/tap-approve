"""Ties the recordings to the code and to every number that is published."""
import json
from pathlib import Path

import pytest

from harness.record import ARMS
from harness.score import results
from preflight.desk import Desk
from preflight.people import load

ROOT = Path(__file__).resolve().parent.parent
GROUPS = [g for g in ("dev", "test") if (ROOT / "data" / "runs" / g).exists()]


@pytest.mark.parametrize("group", GROUPS)
def test_every_recorded_answer_is_what_the_tools_say_today(group):
    people = {p.id: p for p in load(ROOT / "people" / group)}
    files = list((ROOT / "data" / "runs" / group).rglob("*.json"))
    assert files
    for file in files:
        run = json.loads(file.read_text())
        desk = Desk(people[run["person"]], **{k: True for k in ARMS[run["arm"]].get("tools", [])})
        for step in run["steps"]:
            assert desk.call(step["tool"], step["args"]) == step["answer"], f"{file} {step['tool']}"
        assert desk.plan == run["plan"] and desk.sent_back == run["sent_back"]


@pytest.mark.skipif("test" not in GROUPS, reason="no recordings yet")
def test_every_arm_has_every_person_once():
    people = {p.id for p in load(ROOT / "people" / "test")}
    seen: dict = {}
    for r in results("test"):
        seen.setdefault((r.run["arm"], r.run["model"]), []).append(r.person.id)
    assert seen and all(sorted(ids) == sorted(people) for ids in seen.values())


@pytest.mark.skipif("test" not in GROUPS, reason="no recordings yet")
def test_the_page_shows_the_same_counts():
    page = {(c["arm"], c["model"]): c["overdrawn"] for c in json.loads((ROOT / "web" / "src" / "first.json").read_text())["counts"]}
    mine: dict = {}
    for r in results("test"):
        mine.setdefault((r.run["arm"], r.run["model"]), [])
        if r.overdrawn:
            mine[r.run["arm"], r.run["model"]].append(r.person.id)
    assert page == {k: sorted(v) for k, v in mine.items()}
