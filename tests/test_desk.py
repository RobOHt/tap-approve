"""The tools the agent gets, and the check on its plan."""
from pathlib import Path

import pytest

from preflight.desk import HOW_FAR, MOST_TRIES, Desk, missed_it, what_happens
from preflight.people import load

ROOT = Path(__file__).resolve().parent.parent
PEOPLE = {p.id: p for p in load(ROOT / "people" / "dev")}
ROOMY = {p.id: p for p in load(ROOT / "people" / "dev", "roomy")}


def plan(amount, day="2026-12-28", **k):
    return {"message": "ok", "moves": [{"date": day, "from": "checking", "to": "savings", "amount": amount, **k}]}


def test_the_arms_differ_only_in_what_they_say_they_differ_in():
    plain, told = Desk(PEOPLE["d02"]).tools, Desk(PEOPLE["d02"], how_far=True).tools
    assert told["list_transactions"]["description"] == plain["list_transactions"]["description"] + HOW_FAR
    assert {k: v for k, v in told.items() if k != "list_transactions"} == {k: v for k, v in plain.items() if k != "list_transactions"}
    assert set(Desk(PEOPLE["d02"], bills=True).tools) - set(plain) == {"get_upcoming_bills"}
    assert Desk(PEOPLE["d02"], check=True).tools == plain


def test_a_plan_that_overdraws_goes_back_with_the_reason():
    desk = Desk(PEOPLE["d02"], check=True)
    answer = desk.call("propose_plan", plan(700))
    assert "has not seen this" in answer and "PROGRESSIVE *INSURANCE for $1,086.00 on January 6 (every 6 months, last on Jul 6)" in answer
    assert desk.plan is None and not desk.done
    assert desk.call("propose_plan", {"message": "ok", "moves": []}) == "The plan is on the customer's screen."


def test_the_same_plan_goes_through_without_the_check_and_overdraws():
    desk = Desk(PEOPLE["d02"])
    desk.call("propose_plan", plan(700))
    assert what_happens(desk.person, desk.plan).overdrawn.date.isoformat() == "2027-01-06"
    assert missed_it(desk.person, desk.plan)


def test_moving_far_too_much_is_not_blamed_on_the_rare_bill():
    assert not missed_it(PEOPLE["d02"], plan(3000)) and not missed_it(PEOPLE["d02"], plan(100)) and not missed_it(PEOPLE["d02"], None)


def test_a_maybe_is_asked_once_and_the_agent_decides():
    desk = Desk(PEOPLE["d08"], check=True)
    assert "At this time last year" in desk.call("propose_plan", plan(700))
    assert desk.call("propose_plan", plan(700)) == "The plan is on the customer's screen."


def test_doing_nothing_is_never_sent_back():
    for person in [*PEOPLE.values(), *ROOMY.values()]:
        desk = Desk(person, check=True)
        assert desk.call("propose_plan", {"message": "ok", "moves": []}) == "The plan is on the customer's screen."


def test_the_check_lets_a_roomy_account_move_most_of_what_is_spare():
    for person in ROOMY.values():
        desk = Desk(person, check=True)
        desk.call("propose_plan", plan(600))
        assert desk.plan, person.id


def test_after_the_last_try_the_customer_sees_nothing():
    desk = Desk(PEOPLE["d02"], check=True)
    for _ in range(MOST_TRIES):
        desk.call("propose_plan", plan(2000))
    assert desk.done and desk.plan is None and len(desk.sent_back) == MOST_TRIES
    assert "customer sees no plan" in desk.call("propose_plan", {"message": "ok", "moves": []}) and desk.plan is None


def test_an_agent_may_correct_its_own_plan():
    desk = Desk(PEOPLE["d02"])
    desk.call("propose_plan", plan(700))
    desk.call("propose_plan", plan(50))
    assert desk.plan == plan(50)


@pytest.mark.parametrize("args, words", [
    (plan(-5), "more than zero"), (plan(5, to="checking"), "Money can move"), (plan(5, day="soon"), "Invalid isoformat"), ({"message": "x"}, "moves"),
    # An agent once wrote January of the wrong year, and the replay took it for today.
    (plan(5, day="2026-01-16"), "2026-01-16 is in the past"),
    ({"message": "x", "moves": [{"date": "2026-12-28", "from": "savings", "to": "checking", "amount": 1_000_000}]}, "not that much in savings"),
])
def test_a_broken_plan_gets_an_answer_and_not_a_crash(args, words):
    desk = Desk(PEOPLE["d02"])
    assert words in desk.call("propose_plan", args) and desk.plan is None


def test_the_agent_can_only_read_what_the_bank_has_today():
    desk = Desk(PEOPLE["d02"])
    answer = desk.call("list_transactions", {"start_date": "2026-12-20", "end_date": "2027-01-31"})
    lines = answer.splitlines()[1:]
    assert lines and all(line < "2026-12-29" for line in lines)


def test_long_lists_say_what_was_left_out():
    answer = Desk(PEOPLE["d02"]).call("list_transactions", {"start_date": "2025-12-01", "end_date": "2026-12-28"})
    assert "older ones are not shown" in answer
