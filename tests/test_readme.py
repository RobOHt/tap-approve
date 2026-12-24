"""Every row of the README's table, and the counts in its text, against the recordings."""
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIRST = ROOT / "web" / "src" / "first.json"
README = (ROOT / "README.md").read_text()
PAGE = json.loads(FIRST.read_text())
COUNTS, LINE = PAGE["counts"], PAGE["line"]
if COUNTS[0]["group"] == "dev":
    pytest.skip("the page is showing the practice people", allow_module_level=True)

NAMES = {
    "plain": "Just the bank feed", "how_far": "Told how far back the feed goes", "sentence": "Told to read 12 months",
    "bills": "Given the coming bills", "check": "Plan checked first", "both": "Given the bills, and checked",
}
HEADS = {("test", "claude-haiku-5-5"): "Haiku 5.5", ("test", "claude-sonnet-5-6"): "Sonnet 5.6", ("after", "claude-haiku-5-5"): "Haiku 5.5, after I corrected the rules"}


def dollars(value, places="1") -> str:
    return f"${Decimal(str(value)).quantize(Decimal(places), ROUND_HALF_UP)}"


def one(group: str, arm: str, model: str = "claude-haiku-5-5") -> dict:
    return next(c for c in COUNTS if (c["group"], c["arm"], c["model"]) == (group, arm, model))


def test_the_table_is_what_the_runs_say():
    said, head = [], None
    for line in README.splitlines():
        if m := re.fullmatch(r"\| \*\*(.+)\*\* \|( \|)+", line):
            head = m[1]
        elif head and line.startswith("| "):
            said.append((head, *(cell.strip() for cell in line.strip("|").split("|"))))
        elif head and not line.startswith("|"):
            break
    counted = [
        (HEADS[c["group"], c["model"]], NAMES[c["arm"]], str(len(c["tight"])), str(len(c["roomy"])), dollars(c["moved"] / 100), dollars(c["cost_usd"] * 1000, "0.01"))
        for c in COUNTS
    ]
    assert sorted(said) == sorted(counted)


def test_the_counts_in_the_text():
    alone, told, large, last = one("test", "plain"), one("test", "how_far"), one("test", "plain", "claude-sonnet-5-6"), one("after", "both")
    for words in (
        f"In {alone['missed']} of Haiku's {len(alone['tight'])} overdrafts", f"In {alone['never_saw']} of the {alone['missed']} the agent never opened",
        f"In the other {alone['missed'] - alone['never_saw']} the line was", f"in {large['saw_january']} of 80 runs, and nothing had told it to", f"It asked {large['brought_back']} of the 40",
        f"in {told['asked_january']} of 80 runs", f"went back for them {told['saw_january']} times", f"it sent back {last['sent_back']} plans, and {last['sent_back_wrongly']} of them",
    ):
        assert words in README, words
    year = one("test", "sentence")
    assert f"overdrew {len(year['tight'])} people instead of {len(alone['tight'])}, at twice the price" in README and 2 <= year["cost_usd"] / alone["cost_usd"] < 2.3
    assert year["saw_january"] == 80 and alone["saw_january"] == 0
    assert 18 < large["cost_usd"] / last["cost_usd"] < 22  # "about a twentieth of the price"


def test_how_good_the_line_is():
    assert f"On the {LINE['plans']} plans" in README
    assert f"the line warned {LINE['warned']} times and was right {LINE['warned_rightly']} times. It asked {LINE['asked']} times, and {LINE['asked_rightly']} of those" in README
    assert f"It said nothing about the other {LINE['quiet']}, and {LINE['missed']} of them went under." in README
