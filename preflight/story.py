"""One finished run as plain data for the page, the same shape for a recorded run and a live one."""
from __future__ import annotations

from .bills import outlook
from .desk import missed_it, parse_moves, what_happens
from .people import DAYS_AHEAD, TODAY, Person
from .replay import Move, as_events, can_move_today, play


def person_card(p: Person) -> dict:
    """What the page shows about somebody before any plan."""
    hard = [r for r in p.feed if r.id in p.hard_rows]
    base = play(p.available, p.ahead)
    return {
        "id": p.id, "name": p.name, "who": p.who, "kind": p.kind, "clue": p.clue,
        "checking": p.checking, "available": p.available, "savings": p.savings, "card": p.card,
        "could_move": can_move_today(p.available, p.ahead),
        "ahead": [{"day": (c.date - TODAY).days, "text": c.text, "what": c.what, "cents": c.cents, **({"hard": True} if c.hard else {}), **({"shop": True} if c.what == "Shopping" else {})} for c in p.ahead],
        "days": [d.cents for d in base.days],
        "hard_seen": [{"date": r.date.isoformat(), "text": r.text, "cents": r.cents} for r in hard[-3:]],
    }


def foresee(p: Person, moves: list[Move]) -> dict:
    """The line on the approve screen. Nothing here knows the month ahead.

    It gives the first day below zero that the rules can see coming, or the lowest
    day if there is none. Something that came only once, this time last year, may
    or may not come again. The rules can't know and the customer does, so if it
    would sink the plan, the line asks.
    """
    look = outlook(p.feed, p.card, careful=False)
    sure, with_maybes = (play(p.available, look.coming(maybes), moves) for maybes in (False, True))
    day = sure.overdrawn or sure.lowest
    bills = look.bills_until(day.date)
    ask = None
    if not sure.overdrawn and with_maybes.overdrawn:
        once = min((e for e in look.expected if not e.sure and e.date <= with_maybes.overdrawn.date), key=lambda e: e.cents)
        came = next(r for r in p.feed if r.text == once.text and r.cents == once.cents)
        ask = {"text": once.text, "cents": once.cents, "date": came.date.isoformat()}
    return {
        "day": (day.date - TODAY).days, "cents": day.cents,
        "by": {"text": bills[0].text, "cents": bills[0].cents} if bills and day.cents < 0 else None,
        "ask": ask,
    }


def outcome(p: Person, plan: dict | None, steps: list[dict]) -> dict:
    month = what_happens(p, plan)
    moves = parse_moves(plan) if plan else []
    seen = {r for s in steps for r in s["rows"]}
    dates = [r.date for r in p.feed if r.id in seen]
    over = month.overdrawn
    return {
        "days": [d.cents for d in month.days],
        "moves": [{"day": max(0, (m.date - TODAY).days), "from": m.source, "to": m.target, "cents": m.cents} for m in moves],
        "lands": [{"day": (e.date - TODAY).days, "text": e.what, "what": "The plan", "cents": e.cents} for e in as_events(moves) if (e.date - TODAY).days <= DAYS_AHEAD],
        "message": plan["message"] if plan else None,
        "foresee": foresee(p, moves),
        "rows_read": len(seen),
        "read_from": min(dates).isoformat() if dates else None,
        "saw_it": bool(p.hard_rows & seen),
        "missed_it": missed_it(p, plan),
        "overdrawn": {"day": (over.date - TODAY).days, "cents": over.cents, "by": min((e for e in over.events), key=lambda e: e.cents).text if over.events else None} if over else None,
    }
