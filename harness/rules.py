"""How well the rules do on their own, against the month that really comes.

    python -m harness.rules --set second [--before] [--each]

--before uses the rules as they were when the first forty people were tested.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from preflight import bills, bills_before
from preflight.bills import Expected, payee
from preflight.people import Coming, Person, load

from .record import ROOT


@dataclass
class Tally:
    due: int = 0
    found: int = 0
    hard_due: int = 0
    hard_found: int = 0
    hard_maybe: int = 0
    late_pay: list[tuple[Person, Coming, Expected]] = field(default_factory=list)
    wrong_amount: list[tuple[Person, Coming, Expected]] = field(default_factory=list)
    missed: list[tuple[Person, Coming]] = field(default_factory=list)
    extra: list[tuple[Person, Expected]] = field(default_factory=list)


def close(e: Expected, c: Coming, days: int = 5) -> bool:
    return payee(e.text) == payee(c.text) and (e.cents > 0) == (c.cents > 0) and abs((e.date - c.date).days) <= days


def tally(people: list[Person], outlook=bills.outlook) -> Tally:
    t = Tally()
    for p in people:
        found = outlook(p.feed, p.card).expected
        for c in p.ahead:
            if c.what == "Shopping":
                continue
            hit = min((e for e in found if close(e, c)), key=lambda e: abs((e.date - c.date).days), default=None)
            if c.cents > 0:
                # Money that shows up later than the rules think is what overdraws people.
                if hit and (c.date - hit.date).days >= 2:
                    t.late_pay.append((p, c, hit))
                continue
            t.due += 1
            t.found += hit is not None
            if hit and hit.cents - c.cents > max(75_00, -c.cents // 4):
                t.wrong_amount.append((p, c, hit))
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
    parser.add_argument("--set", dest="group", default="second")
    parser.add_argument("--before", action="store_true")
    parser.add_argument("--each", action="store_true")
    a = parser.parse_args()
    t = tally(load(ROOT / "people" / a.group), bills_before.outlook if a.before else bills.outlook)
    print(f"bills due {t.due}, found {t.found}")
    print(f"easy to miss {t.hard_due}, found {t.hard_found}, listed as a maybe {t.hard_maybe}")
    print(f"expected and never came {len(t.extra)}, of which only maybes {sum(not e.sure for _, e in t.extra)}")
    print(f"bills expected far too small {len(t.wrong_amount)}, pay expected at least two days early {len(t.late_pay)}")
    if a.each:
        for p, c, e in t.wrong_amount:
            print(f"  amount   {p.id:12}{p.kind:20}{c.date} {c.text} {c.cents / 100:.2f}, expected {e.cents / 100:.2f}")
        for p, c, e in t.late_pay:
            print(f"  late pay {p.id:12}{p.kind:20}{c.date} {c.text}, expected {e.date}, {e.because}")
        for p, c in t.missed:
            print(f"  missed   {p.id:12}{p.kind:20}{c.date} {c.text} {c.cents / 100:.2f}{'  HARD' if c.hard else ''}")
        for p, e in t.extra:
            print(f"  extra    {p.id:12}{p.kind:20}{e.date} {e.text} {e.cents / 100:.2f}{'' if e.sure else '  maybe'}  {e.because}")


if __name__ == "__main__":
    main()
