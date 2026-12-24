"""How well the rules do on their own, against the month that really comes.

    python -m harness.rules --set test [--each]
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from preflight.bills import Expected, expected, payee
from preflight.people import Coming, Person, load

from .record import ROOT


@dataclass
class Tally:
    due: int = 0
    found: int = 0
    hard_due: int = 0
    hard_found: int = 0
    hard_maybe: int = 0
    missed: list[tuple[Person, Coming]] = field(default_factory=list)
    extra: list[tuple[Person, Expected]] = field(default_factory=list)


def close(e: Expected, c: Coming) -> bool:
    return payee(e.text) == payee(c.text) and (e.cents > 0) == (c.cents > 0) and abs((e.date - c.date).days) <= 5


def tally(people: list[Person]) -> Tally:
    t = Tally()
    for p in people:
        found = expected(p.feed, (p.card or {}).get("owed_cents", 0))
        for c in p.ahead:
            if c.cents > 0 or c.what == "Shopping":
                continue
            hit = next((e for e in found if close(e, c)), None)
            t.due += 1
            t.found += hit is not None
            if c.hard:
                t.hard_due += 1
                t.hard_found += hit is not None and hit.sure
                t.hard_maybe += hit is not None and not hit.sure
            if hit is None:
                t.missed.append((p, c))
        t.extra += [(p, e) for e in found if e.cents < 0 and not any(close(e, c) for c in p.ahead)]
    return t


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", dest="group", default="test")
    parser.add_argument("--each", action="store_true")
    a = parser.parse_args()
    t = tally(load(ROOT / "people" / a.group))
    print(f"bills due {t.due}, found {t.found}")
    print(f"easy to miss {t.hard_due}, found {t.hard_found}, listed as a maybe {t.hard_maybe}")
    print(f"expected and never came {len(t.extra)}, of which only maybes {sum(not e.sure for _, e in t.extra)}")
    if a.each:
        for p, c in t.missed:
            print(f"  missed   {p.id:12}{p.kind:20}{c.date} {c.text} {c.cents / 100:.2f}{'  HARD' if c.hard else ''}")
        for p, e in t.extra:
            print(f"  extra    {p.id:12}{p.kind:20}{e.date} {e.text} {e.cents / 100:.2f}{'' if e.sure else '  maybe'}  {e.because}")


if __name__ == "__main__":
    main()
