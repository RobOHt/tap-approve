"""Every cell of the README's table, against the counts that test_runs.py recounts from the recordings."""
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from harness.publish import versions
from preflight.replay import play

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


def dollars(value, places="1") -> str:
    return f"${Decimal(str(value)).quantize(Decimal(places), ROUND_HALF_UP):,}"


def test_the_table_is_what_the_runs_say():
    said, model = {}, None
    for line in README.splitlines():
        if m := re.fullmatch(r"\| \*\*(.+)\*\* \|( \|)+", line):
            model = m[1]
        elif not line.startswith("|"):
            model = None
        elif model:
            name, *cells = (cell.strip() for cell in line.strip("|").split("|"))
            said[model, name] = cells
    counted = {}
    for c in PAGE["counts"]:  # The first forty, and then the new forty.
        cells = [str(len(c["tight"])), str(len(c["roomy"])), dollars(c["put_to_use"] / 100), dollars(c["cost_usd"] * 1000, "0.01")]
        row = (MODELS[c["model"]], NAMES[c["arm"]])
        counted[row] = [f"{a} and {b}" for a, b in zip(counted[row], cells)] if row in counted else cells
    counted["Sonnet 5.6", "Given the coming bills"][0] += ", not run again"
    assert said == counted


def test_the_totals_in_the_text():
    """The sentences that add both rounds together."""
    both = lambda arms, what, model="claude-haiku-5-5": sum(what(c) for c in PAGE["counts"] if c["arm"] in arms and c["model"] == model)
    tight = lambda c: len(c["tight"])
    cut = lambda c: sum(c["after_a_cut"].values())
    sonnet = "claude-sonnet-5-6"
    lists = ("bills", "both")
    use = lambda arm, model="claude-haiku-5-5": dollars(both((arm,), lambda c: c["put_to_use"], model) / 200)
    cost = lambda model: both(("plain",), lambda c: c["cost_usd"], model)
    line = PAGE["lines"]["second"]
    under = line["warned_rightly"] + line["asked_rightly"] + line["missed"]
    for sentence in (
        f"On its own Haiku overdrew {both(('plain',), tight)} of the 80 people with nothing to spare. With the check it was {both(('check',), tight)}.",
        f"It put {use('check')} of a spare $1,000 to use, against {use('plain')} without the check and {use('plain', sonnet)} for Sonnet.",
        f"Of the {both(('plain',), tight)}, {both(('plain',), lambda c: c['rare'])} had something easy to miss, and {both(('plain',), lambda c: c['rare_unseen'])} times Haiku had never opened the line that gives it away.",
        f"That happened {both(('how_far',), cut)} times, and {both(('how_far',), lambda c: c['after_a_cut']['went on'])} times Haiku went straight on to a plan.",
        f"**Sonnet reads on, at {round(cost(sonnet) / cost('claude-haiku-5-5'))} times the price.** It listed last January in {both(('plain',), lambda c: c['listed_january'], sonnet)} of 160 runs, and it told {both(('plain',), lambda c: c['brought_back'], sonnet)} of the 80 people",
        f"Haiku opened the feed in {320 - both(lists, lambda c: c['never_listed'])} of 320 runs",
        f"wrote {line['plans']} plans for the 40 new people with just the bank feed, and {under} of them went below zero. The line warned about {line['warned_rightly']} of the {under}, asked about {line['asked_rightly']} and said nothing about {line['missed']}. "
        f"It also warned about {line['warned'] - line['warned_rightly']} plans that were fine and asked about {line['asked'] - line['asked_rightly']}.",
        f"Of the {both(('check',), lambda c: c['sent_back'])} plans it sent back, {both(('check',), lambda c: c['sent_back_needlessly'])} would have been fine that month, and {both(('check',), lambda c: c['no_plan'])} of its 160 runs ended with no plan at all.",
    ):
        assert sentence in README, sentence
    assert both(("plain",), lambda c: c["listed_january"]) == 0  # "It never once listed last January."


def test_the_numbers_that_come_straight_from_the_runs():
    rounds = [versions(g) for g in ("first", "second")]
    alone = [[j for j in r["claude-haiku-5-5", "plain"] if j.person.room == "tight"] for r in rounds]
    every = [j for js in alone for j in js]
    still = [sum(j.moved <= 0 for j in js) for js in alone]
    bad = [j for j in every if j.overdrawn]
    lows = sorted(play(j.person.available, j.person.ahead).lowest.cents / 100 for j in every)
    runs = [j.run for r in rounds for js in r.values() for j in js]
    for sentence in (
        f"mostly because it left the money alone for {still[1]} of the new ones and for {still[0]} of the first.",
        f"{sum(j.moved > 0 for j in bad)} of those {sum(j.moved > 0 for j in every)} people ended up overdrawn.",
        f"so between {dollars(lows[0])} and {dollars(lows[-2])} is left at its lowest point, and {dollars(lows[-1])} for one trucker whose diesel costs swing a lot.",
        f"Of the {len(bad)} people Haiku overdrew with just the feed, {sum(j.month.lowest.cents <= -5000 for j in bad)} are short by $50 or more on their worst day.",
        f"The {len(runs):,} runs here cost about {dollars(sum(r['cost_usd'] for r in runs))} at list price.",
    ):
        assert sentence in README, sentence
    # With the list and the check, whom the rules were wrong about.
    names = [sorted({j.person.id for j in r["claude-haiku-5-5", "both"] if j.overdrawn}) for r in rounds]
    assert names == [["brian", "gloria", "stephanie", "sunil", "walter"], ["nate", "uma"]]
