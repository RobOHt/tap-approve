"""The rules that find what is coming."""
from datetime import date, timedelta

import pytest

from preflight.bills import a_day, expected, outlook, payee
from preflight.people import TODAY, Row


def feed(*rows):
    return [Row(i, date.fromisoformat(d), text, round(dollars * 100)) for i, (d, text, dollars) in enumerate(sorted(rows))]


def every(text, dollars, *days):
    return [(d, text, dollars) for d in days]


def found(rows, card=None):
    return [(e.date.isoformat(), e.cents / 100, e.sure) for e in expected(feed(*rows), card)]


def test_store_numbers_do_not_split_a_payee():
    assert payee("KROGER #0418") == payee("KROGER #0977") == "KROGER"
    assert payee("CHECK 1187") == payee("CHECK 1188") == "CHECK"


def test_a_monthly_bill_comes_again_and_waits_for_a_bank_day():
    assert found(every("OAKWOOD RENT", -1450, "2026-10-01", "2026-11-02", "2026-12-01")) == [("2027-01-04", -1450, True)]


def test_a_bill_twice_a_year_needs_only_two_charges():
    assert found(every("PROGRESSIVE *INSURANCE", -1086, "2026-01-06", "2026-07-06")) == [("2027-01-06", -1086, True)]


def test_uneven_dates_are_found_from_last_year():
    tax = every("IRS USATAXPYMT", -2840, "2026-01-15", "2026-04-15", "2026-06-15", "2026-09-15")
    assert found(tax) == [("2027-01-15", -2840, True)]


def test_a_charge_seen_once_last_january_is_only_a_maybe():
    assert found(every("WAKE COUNTY TAX", -2740, "2026-01-05")) == [("2027-01-05", -2740, False)]


def test_a_bill_that_stopped_is_left_out():
    assert found(every("FORD CREDIT", -452, "2026-08-18", "2026-09-18", "2026-10-19", "2026-11-18")) == []


def test_pay_that_stopped_is_left_out():
    days = [(date(2026, 11, 27) - timedelta(days=14 * k)).isoformat() for k in range(6)]
    assert found(every("HARBOR PAYROLL", 1880, *days)) == []


def test_shops_are_not_bills():
    days = ["2026-11-02", "2026-11-05", "2026-11-13", "2026-11-14", "2026-11-22", "2026-12-01", "2026-12-04", "2026-12-15", "2026-12-20"]
    assert found([(d, "KROGER #0418", -20 - 7 * k) for k, d in enumerate(days)]) == []


def test_the_careful_amount_is_the_largest_recent_bill_and_the_smallest_recent_pay():
    power = [("2026-10-09", "DUKE ENERGY", -96), ("2026-11-09", "DUKE ENERGY", -141), ("2026-12-09", "DUKE ENERGY", -118)]
    assert found(power) == [("2027-01-11", -141, True)]
    pay = [("2026-10-30", "PAYROLL", 2010), ("2026-11-30", "PAYROLL", 1950), ("2026-12-28", "PAYROLL", 2040)]
    assert all(amount == 1950 for _, amount, _ in found(pay))


PAID = [("2026-09-04", -1044), ("2026-10-05", -986), ("2026-11-04", -912), ("2026-12-04", -999)]


@pytest.mark.parametrize("name, text", [
    ("Rewards card", "CARD SERVICES AUTOPAY"), ("Amex Blue Cash Preferred", "AMEX EPAYMENT ACH PMT"), ("Citi Double Cash", "CITI AUTOPAY PAYMENT"),
    ("Chase Sapphire Preferred", "CHASE CREDIT CRD AUTOPAY"), ("Capital One SavorOne", "CAPITAL ONE CRCARDPMT"),
])
def test_a_card_paid_in_full_takes_what_is_owed_now(name, text):
    assert found([(d, text, c) for d, c in PAID], {"name": name, "owed_cents": 287300}) == [("2027-01-04", -2873, True)]


def test_a_card_paid_a_little_at_a_time_takes_the_same_as_always():
    paid = every("CAPITAL ONE CRCARDPMT", -125, "2026-10-13", "2026-11-13", "2026-12-14")
    assert found(paid, {"name": "Capital One Quicksilver", "owed_cents": 231640}) == [("2027-01-13", -125, True)]


def test_a_mortgage_at_the_same_bank_is_not_the_card():
    home = every("CHASE MORTGAGE", -1290, "2026-10-01", "2026-11-02", "2026-12-01")
    assert found(home, {"name": "Chase Freedom Unlimited", "owed_cents": 128455}) == [("2027-01-04", -1290, True)]


def test_social_security_on_the_second_wednesday():
    # November 11 is a bank holiday, so that one came a day early.
    pay = every("SSA TREAS 310 XXSOC SEC", 1886, "2026-08-12", "2026-09-09", "2026-10-14", "2026-11-10", "2026-12-09")
    assert found(pay) == [("2027-01-13", 1886, True)]


def test_pay_on_the_fifth_and_the_twentieth_is_not_every_two_weeks():
    pay = every("PIEDMONT OUTDOOR SALARY", 2522.85, "2026-09-04", "2026-09-18", "2026-10-05", "2026-10-20", "2026-11-05", "2026-11-20", "2026-12-04", "2026-12-18")
    assert found(pay) == [("2027-01-05", 2522.85, True), ("2027-01-20", 2522.85, True)]


def test_pay_on_the_fifteenth_and_the_last_day():
    pay = every("HALVORSEN LAW PAYROLL", 2150, "2026-07-15", "2026-07-31", "2026-08-14", "2026-08-31", "2026-09-15", "2026-09-30", "2026-10-15", "2026-10-30", "2026-11-13", "2026-11-30", "2026-12-15")
    assert found(pay) == [("2026-12-31", 2150, True), ("2027-01-15", 2150, True)]


def test_a_holiday_does_not_shift_the_paydays_after_it():
    # Every second Friday. Christmas Day was one, so that paycheck came on Thursday.
    pay = every("GEM AIR HEATING PAYROLL", 1290, "2026-10-30", "2026-11-13", "2026-11-27", "2026-12-11", "2026-12-24")
    assert found(pay) == [("2027-01-08", 1290, True), ("2027-01-22", 1290, True)]


def test_nothing_is_expected_in_the_past():
    assert all(date.fromisoformat(d) > TODAY for d, _, _ in found(every("RENT", -900, "2026-10-28", "2026-11-28", "2026-12-28")))


def test_everyday_spending_goes_by_the_dearest_of_three_months():
    rows = [((TODAY - timedelta(days=k)).isoformat(), "KROGER #0418", -30 if 30 <= k < 60 else -10) for k in (1, 2, 5, 9, 11, 32, 35, 36, 41, 58, 61, 62, 70, 85)]
    assert a_day(feed(*rows)) == 5 * 30_00 // 30


def test_bills_and_large_single_purchases_are_not_everyday_spending():
    shops = [((TODAY - timedelta(days=k)).isoformat(), "KROGER #0418", -20) for k in (1, 2, 5, 9, 11)]
    rent = every("OAKWOOD RENT", -1450, "2026-10-01", "2026-11-02", "2026-12-01")
    sofa = every("LEVIN FURNITURE", -1186, "2026-12-12")
    assert a_day(feed(*shops)) == a_day(feed(*shops, *rent, *sofa))


def test_the_outlook_puts_the_rare_bill_first():
    rows = [*every("OAKWOOD RENT", -1450, "2026-10-01", "2026-11-02", "2026-12-01"), *every("PROGRESSIVE *INSURANCE", -1086, "2026-01-06", "2026-07-06")]
    assert [e.text for e in outlook(feed(*rows)).bills_until(date(2027, 1, 8))] == ["PROGRESSIVE *INSURANCE", "OAKWOOD RENT"]
