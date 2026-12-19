# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An expense still to pay (#398): open, partly paid, late or paid, in
parts by hand or by bank (part 2), and what is still to pay on a day (for
the balance sheet, #110)."""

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


def _bank_line(expense, day, cents=None):
    """A line going out for `cents` (default: the whole amount), linked."""
    statement, _ = BankStatement.objects.get_or_create(
        filename="afschrift.sta", sha256="afschrift", format="mt940"
    )
    line = BankTransaction.objects.create(
        statement=statement,
        fingerprint=f"regel-{BankTransaction.objects.count()}",
        account_iban="NL91ABNA0417164300",
        booked_on=day,
        amount_cents=-(expense.amount_cents if cents is None else cents),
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


def test_undo_opens_it_again():
    expense = _expense(to_pay=True)
    paid = payment.mark_paid(expense, date(2026, 12, 16), privately=True)

    payment.undo(paid)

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


# Part 2: in parts.


def test_a_part_paid_by_hand_leaves_the_rest_open():
    expense = _expense(to_pay=True, due_date=date(2026, 12, 31))

    payment.mark_paid(expense, date(2026, 12, 16), privately=False, amount_cents=20000)

    assert payment.paid_cents(expense) == 20000
    assert payment.open_cents(expense) == 21250
    assert payment.paid_on(expense) is None
    assert payment.status(expense, TODAY) == payment.PARTLY


def test_late_goes_before_partly_paid():
    expense = _expense(to_pay=True, due_date=date(2026, 12, 10))
    payment.mark_paid(expense, date(2026, 12, 16), privately=False, amount_cents=20000)

    assert payment.status(expense, TODAY) == payment.LATE


def test_the_payments_together_pay_it_on_the_day_of_the_last():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 16), privately=False, amount_cents=20000)

    payment.mark_paid(expense, date(2026, 12, 17), privately=True)  # the rest

    assert expense.payments.last().amount_cents == 21250
    assert payment.open_cents(expense) == 0
    assert payment.paid_on(expense) == date(2026, 12, 17)
    assert payment.status(expense, TODAY) == payment.PAID


@pytest.mark.parametrize("cents", [0, -100])
def test_betaald_refuses_nothing(cents):
    expense = _expense(to_pay=True)

    with pytest.raises(payment.PaymentRefused) as refused:
        payment.mark_paid(expense, TODAY, privately=False, amount_cents=cents)

    assert refused.value.reason == payment.PaymentRefused.NOT_ABOVE_ZERO
    assert not expense.payments.exists()


def test_betaald_refuses_more_than_is_open():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, TODAY, privately=False, amount_cents=20000)

    with pytest.raises(payment.PaymentRefused) as refused:
        payment.mark_paid(expense, TODAY, privately=False, amount_cents=21251)

    assert refused.value.reason == payment.PaymentRefused.MORE_THAN_OPEN
    assert refused.value.open_cents == 21250


def test_undo_takes_back_one_payment():
    expense = _expense(to_pay=True)
    first = payment.mark_paid(expense, TODAY, privately=False, amount_cents=10000)
    payment.mark_paid(expense, TODAY, privately=True, amount_cents=5000)

    payment.undo(first)

    assert payment.paid_cents(expense) == 5000
    assert payment.open_cents(expense) == 36250


def test_a_bank_lines_payment_is_not_undone_here():
    expense = _expense(to_pay=True)
    _bank_line(expense, TODAY, cents=10000)

    with pytest.raises(ValueError):
        payment.undo(expense.payments.get())


def test_a_smaller_bank_line_pays_a_part():
    expense = _expense(to_pay=True)

    first = _bank_line(expense, date(2026, 12, 5), cents=10000)
    second = _bank_line(expense, date(2026, 12, 15), cents=31250)

    assert [(p.amount_cents, p.bank_line) for p in expense.payments.all()] == [
        (10000, first),
        (31250, second),
    ]
    assert payment.paid_on(expense) == date(2026, 12, 15)
    assert list(expense.bank_lines.order_by("pk")) == [first, second]


def test_a_larger_bank_line_pays_what_is_open():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, TODAY, privately=True, amount_cents=10000)

    _bank_line(expense, TODAY, cents=50000)

    assert expense.payments.get(bank_line__isnull=False).amount_cents == 31250
    assert payment.open_cents(expense) == 0


def test_a_bank_line_takes_the_place_of_its_payment_by_hand():
    """The dialog promises it: paid from the business account, the line
    comes later and is that same payment (product-owner agent 2026-12-19)."""
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 10), privately=False, amount_cents=5000)
    payment.mark_paid(expense, date(2026, 12, 12), privately=False, amount_cents=5000)
    payment.mark_paid(expense, date(2026, 12, 12), privately=True, amount_cents=10000)
    open_before = payment.open_cents(expense)

    line = _bank_line(expense, date(2026, 12, 14), cents=5000)

    assert payment.open_cents(expense) == open_before
    by_hand = expense.payments.filter(bank_line__isnull=True)
    # The oldest of the two went; the private one stays.
    assert [(p.paid_on, p.privately) for p in by_hand] == [
        (date(2026, 12, 12), False),
        (date(2026, 12, 12), True),
    ]
    assert expense.payments.get(bank_line=line).amount_cents == 5000


def test_bank_waits_for_a_bill_partly_paid_privately():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, TODAY, privately=True, amount_cents=10000)

    found = {e.pk: e for e in reading.open_expenses()}

    assert found[expense.pk].amounts == {31250}


def test_bank_waits_for_the_line_of_a_payment_by_hand():
    expense = _expense(to_pay=True, paid_on=date(2026, 12, 16))  # all of it, not privately

    found = {e.pk: e for e in reading.open_expenses()}

    assert found[expense.pk].amounts == {41250}


def test_bank_leaves_out_a_bill_paid_by_bank():
    expense = _expense(to_pay=True)
    _bank_line(expense, TODAY)

    assert expense.pk not in {e.pk for e in reading.open_expenses()}


def test_open_on_a_day_gives_what_was_open():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 20), privately=False, amount_cents=10000)
    _bank_line(expense, date(2027, 1, 4), cents=20000)

    assert payment.open_on(date(2026, 12, 19)).get().open_cents == 41250
    assert payment.open_on(date(2026, 12, 31)).get().open_cents == 31250
    assert payment.open_on(date(2027, 1, 4)).get().open_cents == 11250


def test_to_do_counts_what_is_open():
    expense = _expense(to_pay=True, cents=10000)
    payment.mark_paid(expense, TODAY, privately=False, amount_cents=2500)
    _expense(to_pay=True, cents=1000)

    assert payment.to_do(TODAY).cents == 8500


def test_a_new_amount_below_what_was_paid_is_refused():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, TODAY, privately=False, amount_cents=20000)

    assert payment.refused_amount_change(expense, 19999) == 20000
    assert payment.refused_amount_change(expense, 20000) is None


def test_one_payment_for_the_whole_amount_moves_with_it():
    expense = _expense(to_pay=True, paid_on=TODAY)

    assert payment.refused_amount_change(expense, 100) is None
    Expense.objects.filter(pk=expense.pk).update(amount_cents=100)
    expense.refresh_from_db()
    payment.follow_amount(expense, 41250)

    assert expense.payments.get().amount_cents == 100


def test_a_bank_line_never_moves_with_the_amount():
    expense = _expense(to_pay=True)
    _bank_line(expense, TODAY)

    assert payment.refused_amount_change(expense, 100) == 41250
    payment.follow_amount(expense, 99)  # not its amount: nothing happens
    assert expense.payments.get().amount_cents == 41250
