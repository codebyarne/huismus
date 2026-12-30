# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""VAT paid to the Belastingdienst (issue #110): a bank line marked Btw
takes off the VAT to pay, and the cents between a return and its payment
are booked as rounding."""

from datetime import date

import pytest

from huismus.bank import reading
from huismus.bank.models import BankTransaction
from huismus.ledger.accounts import BANK_SUSPENSE, VAT_PAID, VAT_ROUNDING
from huismus.ledger.journal import VAT_ACCOUNTS
from huismus.ledger.vat_payments import Paid, roundings
from huismus.reports.profit_and_loss import compute_profit_and_loss

from ..export.test_bundle import _business, _invoice  # noqa: F401
from .test_bank import _all, _line, _statement

pytestmark = pytest.mark.django_db

State = BankTransaction.State
Q1, Q2 = date(2026, 2, 3), date(2026, 5, 3)
APRIL, JULY = date(2026, 4, 20), date(2026, 7, 20)


def test_whole_euros_for_a_quarter():
    assert roundings([Paid(1, APRIL, 138600)], {Q1: 138650}) == {1: 50}


def test_a_refund_goes_the_other_way():
    assert roundings([Paid(1, APRIL, -20100)], {Q1: -20050}) == {1: 50}


def test_more_than_a_few_euros_is_no_rounding():
    assert roundings([Paid(1, APRIL, 130000)], {Q1: 138650}) == {}


def test_a_period_is_paid_once():
    payments = [Paid(1, APRIL, 138600), Paid(2, date(2026, 4, 21), 138600)]
    assert roundings(payments, {Q1: 138650}) == {1: 50}


def test_a_quarter_paid_late_still_finds_its_quarter():
    assert roundings([Paid(1, JULY, 138600)], {Q1: 138650, Q2: 5000}) == {1: 50}


def test_a_month_and_a_year_are_found_too():
    assert roundings([Paid(1, date(2026, 6, 20), 7000)], {Q2: 7030}) == {1: 30}
    days = {Q1: 100040, Q2: 50000, date(2026, 8, 1): 25000, date(2026, 11, 1): 30000}
    assert roundings([Paid(1, date(2027, 1, 20), 205000)], days) == {1: 40}


def test_a_quarter_without_vat_takes_no_small_payment():
    assert roundings([Paid(1, APRIL, 300)], {}) == {}


def test_the_opening_balance_stands_for_every_period_before_it():
    opening = (date(2026, 4, 1), 90040)
    assert roundings([Paid(1, APRIL, 90000)], {Q1: 138650}, opening) == {1: 40}


def test_a_vat_line_empties_the_vat_to_pay_and_books_the_cents(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))  # € 21,53 VAT
    line = _line(_statement(), APRIL, -2100)
    profit = compute_profit_and_loss(2026).profit_cents

    reading.mark_vat(line)
    totals = _all()

    assert sum(totals.get(number, 0) for number in VAT_ACCOUNTS) == 0
    assert totals[VAT_ROUNDING] == -53
    assert totals.get(BANK_SUSPENSE, 0) == 0
    assert compute_profit_and_loss(2026).profit_cents == profit + 53


def test_undo_puts_the_vat_back(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))
    line = _line(_statement(), APRIL, -2100)
    reading.mark_vat(line)

    line.refresh_from_db()
    reading.undo(line)

    totals = _all()
    assert VAT_PAID not in totals and VAT_ROUNDING not in totals
    assert totals[BANK_SUSPENSE] == 2100


def test_a_quarter_in_which_the_balance_sheet_begins_is_one_payment():
    # Still to pay on 1 February, plus what came in the rest of the quarter.
    owed = {date(2026, 1, 10): 9900, date(2026, 3, 1): 5030}
    payment = Paid(1, date(2026, 4, 20), 15000)
    assert roundings([payment], owed, (date(2026, 2, 1), 10000)) == {1: 30}
