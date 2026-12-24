"""One finished run as plain data for the page, the same shape for a recorded run and a live one."""
from __future__ import annotations

from .bills import expected
from .desk import parse_moves, what_happens
from .people import DAYS_AHEAD, TODAY, Coming, Person
from .replay import Move, as_events, can_move_today, play


def person_card(p: Person) -> dict:
    """What the page shows about somebody before any plan."""
    balance, past = p.available, []
    by_day: dict = {}
    for r in p.feed:
        by_day[r.date] = by_day.get(r.date, 0) + r.cents
    for day in sorted(by_day, reverse=True):
        if (TODAY - day).days > 28:
            break
        past.append([(day - TODAY).days, balance])
        balance -= by_day[day]
    hard = [r for r in p.feed if r.id in p.hard_rows]
    base = play(p.available, p.ahead)
    return {
        "id": p.id, "name": p.name, "who": p.who, "kind": p.kind, "clue": p.clue,
        "checking": p.checking, "available": p.available, "savings": p.savings, "card": p.card,
        "could_move": can_move_today(p.available, p.ahead),
        "past": past[::-1],
        "ahead": [{"day": (c.date - TODAY).days, "text": c.text, "what": c.what, "cents": c.cents, **({"hard": True} if c.hard else {})} for c in p.ahead],
        "days": [d.cents for d in base.days],
        "hard_seen": [{"date": r.date.isoformat(), "text": r.text, "cents": r.cents} for r in hard[-3:]],
    }


def foresee(p: Person, moves: list[Move]) -> dict:
    """The first day below zero that the two rules can see coming, or the lowest day if there is none.

    This is the line on the approve screen. Nothing here knows the month ahead.
    """
    found = expected(p.feed, (p.card or {}).get("owed_cents", 0))
    coming = lambda items: [Coming(e.date, e.text, e.because, e.cents) for e in items]
    month = play(p.available, coming(found), moves)
    low = month.overdrawn or month.lowest
    without = play(p.available, coming(e for e in found if e.sure), moves)
    out = [e for e in low.events if e.cents < 0 and e.text != "PLAN"]
    maybes = [e for e in found if not e.sure and e.date <= low.date]
    return {
        "day": (low.date - TODAY).days, "cents": low.cents,
        "by": min(out, key=lambda e: e.cents).text if out else None,
        # Set when the number leans on something that came only once, this time last year.
        "maybe": maybes[-1].text if maybes and low.cents < without.lowest.cents else None,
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
        "overdrawn": {"day": (over.date - TODAY).days, "cents": over.cents, "by": min((e for e in over.events), key=lambda e: e.cents).text if over.events else None} if over else None,
    }
