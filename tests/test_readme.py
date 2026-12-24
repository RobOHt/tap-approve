"""Every row of the README's tables, against the counts that test_runs.py recounts from the recordings."""
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
PAGE = json.loads((ROOT / "web" / "src" / "first.json").read_text())
if "dev" in PAGE["lines"]:
    pytest.skip("the page is showing the practice people", allow_module_level=True)

NAMES = {
    "plain": "Just the bank feed", "how_far": "Told how far back the feed goes", "sentence": "Told to read 12 months",
    "bills": "Given the coming bills", "check": "Plan checked first", "both": "Given the bills, and checked",
}
MODELS = {"claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-6": "Sonnet 5.6"}
ROUNDS = {"The first 40 people": "first", "40 new people, with the rules corrected": "second"}


def dollars(value, places="1") -> str:
    return f"${Decimal(str(value)).quantize(Decimal(places), ROUND_HALF_UP):,}"


def test_the_tables_are_what_the_runs_say():
    said, group, model = [], None, None
    for line in README.splitlines():
        if line.startswith("#"):
            group, model = ROUNDS.get(line.lstrip("# ")), None
        elif group and (m := re.fullmatch(r"\| \*\*(.+)\*\* \|( \|)+", line)):
            model = m[1]
        elif group and model and line.startswith("| "):
            said.append((group, model, *(cell.strip() for cell in line.strip("|").split("|"))))
    counted = [
        (c["group"], MODELS[c["model"]], NAMES[c["arm"]], str(len(c["tight"])), str(len(c["roomy"])), dollars(c["put_to_use"] / 100), dollars(c["cost_usd"] * 1000, "0.01"))
        for c in PAGE["counts"]
    ]
    assert sorted(said) == sorted(counted)
