# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An expense still to pay (#398, part 1): open, late or paid, and what is
still to pay on a day (for the balance sheet, #110)."""

from datetime import date

import pytest
from django.db import IntegrityError

from huismus.bank import reading
from huismus.bank.models import BankStatement, BankTransaction
from huismus.expenses import payment
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db

TODAY = date(2026, 12, 18)


def _expense(
    day=date(2026, 12, 1), cents=41250, supplier="Drukkerij Van Wijk", paid_on=None, **fields
):
    """`paid_on`: paid by hand on that day."""
    expense = create_expense(
        date=day, supplier=supplier, lines=[ExpenseLineInput("Flyers", cents, None, None, "")]
    )
    Expense.objects.filter(pk=expense.pk).update(**fields)
    expense = Expense.objects.get(pk=expense.pk)
    if paid_on is not None:
        payment.mark_paid(expense, paid_on, privately=False)
    return expense


def _bank_line(expense, day):
    statement = BankStatement.objects.create(
        filename="afschrift.sta", sha256=f"{expense.pk}", format="mt940"
    )
    line = BankTransaction.objects.create(
        statement=statement,
        fingerprint=f"regel-{expense.pk}",
        account_iban="NL91ABNA0417164300",
        booked_on=day,
        amount_cents=-expense.amount_cents,
        counterparty_name=expense.supplier,
        state=BankTransaction.State.OPEN,
    )
    return reading.link_expense(line, expense)


def test_an_expense_paid_at_once_is_paid_on_its_date():
    expense = _expense()

    assert payment.paid_on(expense) == date(2026, 12, 1)
    assert payment.status(expense, TODAY) == payment.PAID


def test_an_expense_to_pay_without_a_due_date_is_open():
    expense = _expense(to_pay=True)

    assert payment.paid_on(expense) is None
    assert payment.status(expense, TODAY) == payment.OPEN


def test_it_is_late_only_after_the_due_date():
    on_the_day = _expense(to_pay=True, due_date=TODAY)
    before = _expense(to_pay=True, due_date=date(2026, 12, 17))

    assert payment.status(on_the_day, TODAY) == payment.OPEN
    assert payment.status(before, TODAY) == payment.LATE


def test_paid_by_hand():
    expense = _expense(to_pay=True, due_date=date(2026, 12, 10))

    payment.mark_paid(expense, date(2026, 12, 16), privately=True)

    assert payment.status(expense, TODAY) == payment.PAID
    assert payment.paid_on(expense) == date(2026, 12, 16)
    paid = expense.payments.get()
    assert (paid.amount_cents, paid.privately, paid.bank_line) == (41250, True, None)


def test_mark_open_undoes_paid_by_hand():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 16), privately=True)

    payment.mark_open(expense)

    assert payment.status(expense, TODAY) == payment.OPEN
    assert not expense.payments.exists()


def test_a_bank_line_pays_it_on_the_bank_date():
    expense = _expense(to_pay=True, due_date=date(2026, 12, 10), paid_on=date(2026, 12, 12))
    line = _bank_line(expense, date(2026, 12, 14))

    assert payment.paid_on(expense) == date(2026, 12, 14)
    assert payment.status(expense, TODAY) == payment.PAID
    # The line wins over paid by hand: one payment, the line's.
    assert expense.payments.get().bank_line == line


def test_undoing_the_line_opens_it_again():
    expense = _expense(to_pay=True)
    line = _bank_line(expense, date(2026, 12, 14))

    reading.undo(line)

    assert payment.status(expense, TODAY) == payment.OPEN


def test_only_an_expense_to_pay_has_a_due_date():
    expense = _expense()

    with pytest.raises(IntegrityError):
        Expense.objects.filter(pk=expense.pk).update(due_date=TODAY)


def test_open_expenses_are_those_not_paid():
    _expense()
    open_one = _expense(to_pay=True)
    paid = _expense(to_pay=True, paid_on=date(2026, 12, 5))
    by_bank = _expense(to_pay=True)
    _bank_line(by_bank, date(2026, 12, 5))

    assert list(payment.open_expenses()) == [open_one]
    assert paid not in payment.open_expenses()


def test_open_on_a_day():
    """What was still to pay at the end of a day: entered by then, and not
    paid by then, by hand or by bank."""
    not_yet_there = _expense(day=date(2027, 1, 2), to_pay=True)
    paid_later = _expense(to_pay=True, paid_on=date(2027, 1, 5))
    paid_before = _expense(to_pay=True, paid_on=date(2026, 12, 20))
    bank_later = _expense(to_pay=True)
    _bank_line(bank_later, date(2027, 1, 8))
    still_open = _expense(to_pay=True)
    _expense()  # paid at once

    found = payment.open_on(date(2026, 12, 31))

    assert set(found) == {paid_later, bank_later, still_open}
    assert not_yet_there not in found and paid_before not in found


def test_to_do_counts_late_soon_and_without_a_due_date():
    _expense(to_pay=True, due_date=date(2026, 12, 1), cents=6050)  # late
    _expense(to_pay=True, due_date=date(2026, 12, 25), cents=1000)  # within 7 days
    _expense(to_pay=True, cents=2000)  # no due date
    _expense(to_pay=True, due_date=date(2026, 12, 26), cents=5000)  # 8 days: not yet
    _expense(to_pay=True, paid_on=date(2026, 12, 2), cents=7000)  # paid

    to_do = payment.to_do(TODAY)

    assert (to_do.count, to_do.late, to_do.cents) == (3, 1, 9050)


def test_no_to_do_without_open_expenses():
    _expense()

    assert payment.to_do(TODAY) is None


def test_bank_leaves_out_one_paid_privately_by_hand():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 16), privately=True)

    assert expense.pk not in {open_one.pk for open_one in reading.open_expenses()}


def test_paid_by_hand_not_privately_still_waits_for_its_bank_line():
    expense = _expense(to_pay=True, paid_on=date(2026, 12, 16))

    assert expense.pk in {open_one.pk for open_one in reading.open_expenses()}


def test_a_bill_below_zero_is_paid_like_any_other():
    # A supplier's credit note still to settle: its payment is below zero too.
    expense = _expense(to_pay=True, cents=-5000)

    payment.mark_paid(expense, date(2026, 12, 16), privately=False)

    assert payment.status(expense, TODAY) == payment.PAID
    assert expense.payments.get().amount_cents == -5000


def test_paid_privately_by_hand_counts_as_paid_privately():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 16), privately=True)

    assert expense.counts_as_paid_privately
