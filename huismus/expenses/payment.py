# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether an expense is paid, and how much is still open (#398;
product-owner agent 2026-12-18 and 2026-12-19, huismus-intern/besluiten.md).

An expense paid at once (`to_pay` off, every expense from before #398) is
paid on its own date, as it always was. One still to pay is paid by its
payments (ExpensePayment), in parts or at once: by hand, privately or not,
or by a bank line. What they don't cover is open; it is late once its due
date has passed (the due date is the last day to pay). It is paid when they
cover its amount, on the day of the last one. A payment never goes past
what is open: Betaald refuses more, a larger bank line pays what is open
(bank.reading).

The one place that reads `to_pay`, `due_date` and the payments together:
the expense page, the list, Te doen, Bank and the ledger ask here. Amounts
never change for it (CLAUDE.md rule 7).
"""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import F, OuterRef, Q, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from .models import Expense, ExpensePayment

OPEN, PARTLY, LATE, PAID = "open", "partly", "late", "paid"

# Te doen names an expense still to pay from this many days before its due
# date (product-owner agent 2026-12-18, point 3).
SOON_DAYS = 7


class PaymentRefused(ValueError):
    """Betaald with an amount that doesn't fit: nothing, or more than is open."""

    NOT_ABOVE_ZERO, MORE_THAN_OPEN = "not_above_zero", "more_than_open"

    def __init__(self, reason: str, open_cents: int):
        super().__init__(reason)
        self.reason = reason
        self.open_cents = open_cents


def paid_cents(expense: Expense) -> int:
    """What its payments add up to. Prefetch "payments" for a list."""
    return sum(p.amount_cents for p in expense.payments.all())


def open_cents(expense: Expense) -> int:
    """What is still to pay: nothing for an expense paid at once. Below zero
    for a supplier's credit note still to settle (its payments are too)."""
    if not expense.to_pay:
        return 0
    return expense.amount_cents - paid_cents(expense)


def paid_on(expense: Expense) -> date | None:
    """The day it was paid in full, or None while something is open."""
    if not expense.to_pay:
        return expense.date
    payments = list(expense.payments.all())
    if not payments or open_cents(expense):
        return None
    return max(p.paid_on for p in payments)


def status(expense: Expense, today: date) -> str:
    """PAID, or else LATE after its due date, PARTLY with a payment, OPEN.
    Te laat goes first: it says what to do (design ronde-398-deelbetalingen)."""
    if paid_on(expense) is not None:
        return PAID
    if expense.due_date is not None and expense.due_date < today:
        return LATE
    if paid_cents(expense):
        return PARTLY
    return OPEN


def _paid_by(day: date | None):
    """What an expense's payments add up to (by the end of `day`, when
    given), as a subquery on Expense."""
    payments = ExpensePayment.objects.filter(expense=OuterRef("pk"))
    if day is not None:
        payments = payments.filter(paid_on__lte=day)
    total = payments.order_by().values("expense").annotate(total=Sum("amount_cents"))
    return Coalesce(Subquery(total.values("total")), Value(0))


def with_open_cents(expenses: QuerySet[Expense], day: date | None = None) -> QuerySet[Expense]:
    """open_cents() as an annotation, `open_cents`: still to pay only, the
    amount less what was paid (by the end of `day`), and above or below
    zero."""
    return (
        expenses.filter(to_pay=True)
        .annotate(open_cents=F("amount_cents") - _paid_by(day))
        .exclude(open_cents=0)
    )


def open_expenses() -> QuerySet[Expense]:
    """Every expense with something still to pay today, oldest due first,
    each with its `open_cents`."""
    return with_open_cents(Expense.objects.all()).order_by("due_date", "date", "pk")


def open_on(day: date) -> QuerySet[Expense]:
    """What was still to pay at the end of `day`, and how much (`open_cents`):
    entered by then, less what was paid by then, by hand or by bank (for
    the balance sheet, #110)."""
    return with_open_cents(Expense.objects.filter(date__lte=day), day)


def check_amount(still_open: int, amount: int) -> None:
    """Betaald's rules for an amount: above zero, at most what is open. For
    a supplier's credit note still to settle both are below zero."""
    sign = -1 if still_open < 0 else 1
    if amount * sign <= 0:
        raise PaymentRefused(PaymentRefused.NOT_ABOVE_ZERO, still_open)
    if amount * sign > still_open * sign:
        raise PaymentRefused(PaymentRefused.MORE_THAN_OPEN, still_open)


def mark_paid(
    expense: Expense, day: date, *, privately: bool, amount_cents: int | None = None
) -> ExpensePayment:
    """Paid by hand on `day`: what is open, or a part of it (Betaald).
    Not privately, a bank line can still come and take its place
    (bank.reading.link_expense). Refuses nothing or more than is open."""
    still_open = open_cents(expense)
    amount = still_open if amount_cents is None else amount_cents
    check_amount(still_open, amount)
    return ExpensePayment.objects.create(
        expense=expense, paid_on=day, amount_cents=amount, privately=privately
    )


def undo(paid: ExpensePayment) -> None:
    """Terugdraaien of a payment by hand: what it paid is open again. A
    bank line's payment goes on Bank (Terugdraaien there)."""
    if paid.bank_line_id is not None:
        raise ValueError("A bank line's payment is undone on Bank.")
    paid.delete()


def refused_amount_change(expense: Expense, new_amount_cents: int) -> int | None:
    """The form's check when the amount of an expense still to pay changes
    (product-owner agent 2026-12-19): what was paid already, when the new
    amount is below it; else None. The payments stay; more becomes open.
    One payment by hand for the whole amount moves with it instead."""
    paid = paid_cents(expense)
    if not paid or _the_one_by_hand(expense, expense.amount_cents) is not None:
        return None
    sign = -1 if paid < 0 else 1
    return paid if new_amount_cents * sign < paid * sign else None


def follow_amount(expense: Expense, old_amount_cents: int) -> None:
    """After a new amount is saved: the one payment by hand for the whole
    old amount moves with it, so a typo fixed keeps it paid. Others stay as
    they are; a bank line is on the statement and never moves."""
    paid = _the_one_by_hand(expense, old_amount_cents)
    if paid is not None:
        paid.amount_cents = expense.amount_cents
        paid.save(update_fields=["amount_cents", "updated_at"])


def _the_one_by_hand(expense: Expense, amount_cents: int) -> ExpensePayment | None:
    """Its only payment, when that is by hand (privately or not) for
    exactly `amount_cents`."""
    payments = list(expense.payments.all())
    if len(payments) == 1 and payments[0].bank_line_id is None:
        if payments[0].amount_cents == amount_cents:
            return payments[0]
    return None


@dataclass(frozen=True)
class ToPaySummary:
    count: int
    late: int
    cents: int  # still open, gross as stored


def to_do(today: date) -> ToPaySummary | None:
    """The one row on Te doen: what is late, due within SOON_DAYS, or open
    without a due date, and how much of it is open. None when there is
    nothing to pay."""
    due = open_expenses().filter(
        Q(due_date__isnull=True) | Q(due_date__lte=today + timedelta(days=SOON_DAYS))
    )
    # `open_cents` is an annotation of with_open_cents(), unknown to the stubs.
    rows = list(due.values_list("due_date", "open_cents"))  # type: ignore[misc]
    if not rows:
        return None
    late = sum(1 for due_date, _ in rows if due_date is not None and due_date < today)
    return ToPaySummary(count=len(rows), late=late, cents=sum(cents for _, cents in rows))
