# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""VAT paid to the Belastingdienst (issue #110): a bank line marked Btw
takes off the VAT to pay, and the cents between a return and its payment
are booked as rounding."""

from datetime import date

import pytest

from huismus.bank import reading
from huismus.bank.models import BankTransaction
from huismus.ledger.accounts import (
    BANK,
    BANK_SUSPENSE,
    PRIVATE_DEPOSITS,
    PRIVATE_WITHDRAWALS,
    VAT_PAID,
    VAT_ROUNDING,
)
from huismus.ledger.journal import VAT_ACCOUNTS
from huismus.ledger.vat_bookings import proposed_returns
from huismus.ledger.vat_payments import Paid, ReturnPaid, returns_paid
from huismus.reports.models import VatPayment
from huismus.reports.profit_and_loss import compute_profit_and_loss

from ..export.test_bundle import _business, _invoice  # noqa: F401
from .test_bank import _all, _line, _statement

pytestmark = pytest.mark.django_db

State = BankTransaction.State
Q1, Q2 = date(2026, 2, 3), date(2026, 5, 3)
APRIL, JULY = date(2026, 4, 20), date(2026, 7, 20)


def roundings(*arguments):
    """Per payment that has a return the cents booked as rounding."""
    return {key: paid.rounding_cents for key, paid in returns_paid(*arguments).items()}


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


def _by_hand(day=APRIL, cents=2100, privately=False, period="2026-Q1", months=(1, 3)):
    first = date(2026, months[0], 1)
    last = date(2026, months[1], 31)
    return VatPayment.objects.create(
        period=period,
        first_day=first,
        last_day=last,
        paid_on=day,
        amount_cents=cents,
        privately=privately,
    )


def test_a_payment_with_its_period_takes_that_one_however_late():
    january = (date(2026, 1, 1), date(2026, 3, 31))
    late = Paid(1, date(2027, 5, 1), 138600, january)
    assert roundings([late], {Q1: 138650}) == {1: 50}


def test_a_payment_with_its_period_leaves_it_to_no_other():
    january = (date(2026, 1, 1), date(2026, 3, 31))
    by_hand, line = Paid(-1, JULY, 100000, january), Paid(1, APRIL, 138600)
    # Too little to be rounding: the rest stays to pay, but Q1 is taken.
    assert roundings([by_hand, line], {Q1: 138650}) == {-1: 0}


@pytest.mark.parametrize(
    ("privately", "account"), [(False, BANK), (True, PRIVATE_DEPOSITS)], ids=["bank", "private"]
)
def test_vat_paid_without_a_statement(_business, privately, account):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))  # € 21,53 VAT
    before = _all()
    _by_hand(privately=privately)

    totals = _all()

    assert sum(totals.get(number, 0) for number in VAT_ACCOUNTS) == 0
    assert totals[VAT_ROUNDING] == -53
    assert totals[account] - before.get(account, 0) == -2100


def test_vat_received_on_a_private_account(_business):  # noqa: F811
    _by_hand(cents=-5000, privately=True)
    totals = _all()
    assert totals[PRIVATE_WITHDRAWALS] == 5000
    assert totals[VAT_PAID] == -5000


def test_a_payment_by_hand_and_its_bank_line_later_count_once(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))
    _by_hand(day=date(2026, 4, 18))
    line = _line(_statement(), APRIL, -2100)
    reading.mark_vat(line)

    totals = _all()

    assert sum(totals.get(number, 0) for number in VAT_ACCOUNTS) == 0
    assert totals[VAT_ROUNDING] == -53
    assert BANK not in totals


def _waiting(day=APRIL, cents=-2100, name="Belastingdienst", **links):
    line = _line(_statement(), day, cents, **links)
    line.counterparty_name = name
    line.save()
    return line


def test_a_payment_to_the_tax_office_that_fits_is_proposed(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))
    line = _waiting()
    assert proposed_returns([line]) == {
        line.pk: ReturnPaid(date(2026, 1, 1), date(2026, 3, 31), 2153, 53)
    }


@pytest.mark.parametrize(
    "line",
    [{"name": "Telefoonwinkel"}, {"cents": -9900}, {"cents": 2100}],
    ids=["someone else", "another amount", "the other way"],
)
def test_what_does_not_fit_is_not_proposed(_business, line):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))
    assert proposed_returns([_waiting(**line)]) == {}


def test_a_paid_return_is_not_proposed_again(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))
    reading.mark_vat(_waiting())
    assert proposed_returns([_waiting(day=date(2026, 5, 1))]) == {}


def test_the_line_of_a_payment_by_hand_is_proposed(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10250, 2100),))
    _by_hand(day=date(2026, 4, 18))
    line = _waiting()
    assert proposed_returns([line])[line.pk].difference_cents == 53


def test_a_bank_line_stands_for_one_payment_by_hand():
    from huismus.ledger.vat_bookings import _vat_by_hand
    from huismus.reports.models import VatPayment

    from .test_bank import _line, _statement

    for month in (5, 6):
        VatPayment.objects.create(
            period=f"2025-0{month}",
            first_day=date(2025, month, 1),
            last_day=date(2025, month, 28),
            paid_on=date(2025, 7, 1),
            amount_cents=2100,
        )
    line = _line(_statement(), date(2025, 7, 2), -2100)
    by_hand, on_a_line = _vat_by_hand([line])
    assert [paid.period for paid in by_hand] == ["2025-06"]
    assert on_a_line[line.pk].period == "2025-05"
    assert len(_vat_by_hand([])[0]) == 2


def test_a_payment_by_hand_keeps_its_return_once_it_is_on_a_statement():
    from huismus.bank.models import BankTransaction
    from huismus.ledger.vat_bookings import vat_returns_paid
    from huismus.reports.models import VatPayment

    from .test_bank import _line, _statement

    # Three quarters late: by itself Huismus wouldn't look that far back.
    VatPayment.objects.create(
        period="2025-Q1",
        first_day=date(2025, 1, 1),
        last_day=date(2025, 3, 31),
        paid_on=date(2025, 11, 1),
        amount_cents=2100,
    )
    line = _line(_statement(), date(2025, 11, 3), -2100)
    line.state = BankTransaction.State.VAT
    line.save()
    [(paid, payment)] = vat_returns_paid(date(2025, 12, 31))
    assert payment == line
    assert (paid.first, paid.last) == (date(2025, 1, 1), date(2025, 3, 31))
