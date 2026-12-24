"""The line on the approve screen."""
from pathlib import Path

from preflight.people import load
from preflight.replay import Move, TODAY
from preflight.story import foresee

ROOT = Path(__file__).resolve().parent.parent
PEOPLE = {p.id: p for p in load(ROOT / "people" / "first")}


def out(dollars):
    return [Move(TODAY, "checking", "savings", dollars * 100)]


def test_it_names_the_first_day_below_zero_and_the_rare_bill_before_it():
    line = foresee(PEOPLE["raj"], out(800))
    assert line["cents"] < 0 and line["by"] == {"text": "LAZ PARKING LTD", "cents": -1314_00} and line["ask"] is None


def test_it_asks_about_what_came_only_once():
    line = foresee(PEOPLE["mei"], out(500))
    assert line["cents"] > 0
    assert line["ask"] == {"text": "STATE BAR OF CALIFORNIA", "cents": -598_00, "date": "2026-01-13"}


def test_it_stays_quiet_when_nothing_would_sink_the_plan():
    line = foresee(PEOPLE["nadia"], [])
    assert line["cents"] > 0 and line["ask"] is None and line["by"] is None
