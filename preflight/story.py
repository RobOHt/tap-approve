"""One finished run as plain data for the page, the same shape for a recorded run and a live one."""
from __future__ import annotations

from .bills import outlook
from .desk import missed_it, parse_moves, what_happens
from .people import DAYS_AHEAD, TODAY, Person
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
        "ahead": [{"day": (c.date - TODAY).days, "text": c.text, "what": c.what, "cents": c.cents, **({"hard": True} if c.hard else {}), **({"shop": True} if c.what == "Shopping" else {})} for c in p.ahead],
        "days": [d.cents for d in base.days],
        "hard_seen": [{"date": r.date.isoformat(), "text": r.text, "cents": r.cents} for r in hard[-3:]],
    }


def foresee(p: Person, moves: list[Move]) -> dict:
    """The first day below zero that the rules can see coming, or the lowest day if there is none.

    This is the line on the approve screen. Nothing here knows the month ahead.
    """
    look = outlook(p.feed, (p.card or {}).get("owed_cents", 0))
    sure, all_ = (play(p.available, look.coming(maybes), moves) for maybes in (False, True))
    leans_on_maybe = not sure.overdrawn and bool(all_.overdrawn)
    day = all_.overdrawn if leans_on_maybe else sure.overdrawn or sure.lowest
    bills = look.bills_until(day.date, leans_on_maybe)
    return {
        "day": (day.date - TODAY).days, "cents": day.cents,
        "by": {"text": bills[0].text, "cents": bills[0].cents} if bills and day.cents < 0 else None,
        # Set when it leans on something that came only once, this time last year.
        "maybe": leans_on_maybe,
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
