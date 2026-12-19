# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether an expense is paid (#398; product-owner agent 2026-12-18 and
2026-12-19, huismus-intern/besluiten.md).

An expense paid at once (`to_pay` off, every expense from before #398) is
paid on its own date, as it always was. One still to pay is paid by its
payments (ExpensePayment): by hand, privately or not, or by a bank line.
Until they cover its amount it is open, or late once its due date has
passed: the due date is the last day to pay. A bank line wins over paid by
hand (not privately): linking it replaces that payment (bank.reading).

The one place that reads `to_pay`, `due_date` and the payments together:
the expense page, the list, Te doen, Bank and the ledger ask here. Amounts
never change for it (CLAUDE.md rule 7).
"""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Exists, OuterRef, Q, QuerySet, Sum

from .models import Expense, ExpensePayment

OPEN, LATE, PAID = "open", "late", "paid"

# Te doen names an expense still to pay from this many days before its due
# date (product-owner agent 2026-12-18, point 3).
SOON_DAYS = 7


def paid_on(expense: Expense) -> date | None:
    """The day it was paid, or None while it is still to pay. Part 1 pays
    an expense in one payment for its whole amount (editing.save_expense
    keeps it so), so its payment is the day. Prefetch "payments" for a
    list."""
    if not expense.to_pay:
        return expense.date
    return max((p.paid_on for p in expense.payments.all()), default=None)


def status(expense: Expense, today: date) -> str:
    if paid_on(expense) is not None:
        return PAID
    if expense.due_date is not None and expense.due_date < today:
        return LATE
    return OPEN


def unpaid(day: date | None = None) -> Q:
    """paid_on() as a query: still to pay, without a payment (by the end
    of `day`, when given). Part 1 pays an expense in one payment for its
    whole amount, so any payment pays it."""
    payments = ExpensePayment.objects.filter(expense=OuterRef("pk"))
    if day is not None:
        payments = payments.filter(paid_on__lte=day)
    return Q(to_pay=True) & ~Q(Exists(payments))


def open_expenses() -> QuerySet[Expense]:
    """Every expense still to pay today, oldest due first."""
    return Expense.objects.filter(unpaid()).order_by("due_date", "date", "pk")


def open_on(day: date) -> QuerySet[Expense]:
    """What was still to pay at the end of `day`: entered by then, and not
    paid by then, by hand or by bank (for the balance sheet, #110)."""
    return Expense.objects.filter(unpaid(day), date__lte=day)


def hand_payment(expense: Expense) -> ExpensePayment | None:
    """Its payment by hand, if it has one (Betaald)."""
    return expense.payments.filter(bank_line__isnull=True).first()


def mark_paid(expense: Expense, day: date, *, privately: bool) -> ExpensePayment:
    """Paid by hand on `day`, for its whole amount, privately or not. Not
    privately, a bank line can still come and take its place (point 6).
    Replaces an earlier payment by hand."""
    mark_open(expense)
    return ExpensePayment.objects.create(
        expense=expense, paid_on=day, amount_cents=expense.amount_cents, privately=privately
    )


def mark_open(expense: Expense) -> None:
    """Undo paid by hand: open again, as it was entered. A bank line's
    payment goes on Bank (Terugdraaien there)."""
    expense.payments.filter(bank_line__isnull=True).delete()


@dataclass(frozen=True)
class ToPaySummary:
    count: int
    late: int
    cents: int  # gross, as stored


def to_do(today: date) -> ToPaySummary | None:
    """The one row on Te doen: what is late, due within SOON_DAYS, or open
    without a due date. None when there is nothing to pay."""
    due = open_expenses().filter(
        Q(due_date__isnull=True) | Q(due_date__lte=today + timedelta(days=SOON_DAYS))
    )
    count = due.count()
    if not count:
        return None
    late = due.filter(due_date__lt=today).count()
    cents = due.aggregate(total=Sum("amount_cents"))["total"] or 0
    return ToPaySummary(count=count, late=late, cents=cents)
