"""Ties the recordings to the code, and every number that is published to the recordings."""
import json
from pathlib import Path

import pytest

from harness.publish import SETS, count, how_good_is_the_line, versions
from harness.record import ARMS
from preflight import bills, bills_before
from preflight.desk import Desk
from preflight.people import ROOMS, load

ROOT = Path(__file__).resolve().parent.parent
GROUPS = [g for g in ("dev", *SETS) if (ROOT / "data" / "runs" / g).exists()]
PAGE = json.loads((ROOT / "web" / "src" / "first.json").read_text())
published = pytest.mark.skipif("dev" in PAGE["lines"], reason="the page is showing the practice people")


@pytest.mark.parametrize("group", GROUPS)
def test_every_recorded_answer_is_what_the_tools_say_today(group):
    people = {(p.id, room): p for room in ROOMS for p in load(ROOT / "people" / group, room)}
    rules = bills.outlook if group == "second" else bills_before.outlook
    files = list((ROOT / "data" / "runs" / group).rglob("*.json"))
    assert files
    for file in files:
        run = json.loads(file.read_text())
        desk = Desk(people[run["person"], run["room"]], **{k: True for k in ARMS[run["arm"]].get("tools", [])}, rules=rules)
        for step in run["steps"]:
            assert desk.call(step["tool"], step["args"]) == step["answer"], f"{file} {step['tool']}"
        assert desk.plan == run["plan"] and desk.sent_back == run["sent_back"], file


@pytest.mark.parametrize("group", [g for g in GROUPS if g != "dev"])
def test_every_version_has_every_account_once(group):
    accounts = sorted((p.id, room) for room in ROOMS for p in load(ROOT / "people" / group))
    for version, judged in versions(group).items():
        assert sorted((j.person.id, j.person.room) for j in judged) == accounts, version


@published
def test_every_published_count_is_counted_again():
    mine = [json.loads(json.dumps({"group": g, "arm": arm, "model": model, **count(judged)})) for g in PAGE["lines"] for (model, arm), judged in versions(g).items()]
    assert PAGE["counts"] == mine


@published
def test_the_record_of_the_line_is_counted_again():
    for group, line in PAGE["lines"].items():
        assert line == how_good_is_the_line([j for (_, arm), judged in versions(group).items() if arm == "plain" for j in judged])
