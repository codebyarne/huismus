# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether an expense is paid (#398, part 1; product-owner agent
2026-12-18, huismus-intern/besluiten.md).

An expense paid at once (`to_pay` off, every expense from before #398) is
paid on its own date, as it always was. One still to pay is paid on the
date of its bank line, or on `paid_on` when the user marked it paid by
hand; a bank line wins, as it is what the bank says. Until then it is open,
or late once its due date has passed: the due date is the last day to pay.

The one place that reads `to_pay`, `due_date` and `paid_on` together: the
expense page, the list, Te doen and the ledger ask here. Amounts never
change for it (CLAUDE.md rule 7).
"""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Q, QuerySet, Sum

from .models import Expense

OPEN, LATE, PAID = "open", "late", "paid"

# Te doen names an expense still to pay from this many days before its due
# date (product-owner agent 2026-12-18, point 3).
SOON_DAYS = 7


def _bank_line(expense: Expense):
    # Without a line Django raises RelatedObjectDoesNotExist, an
    # AttributeError. A list selects it (select_related) to ask per row.
    return getattr(expense, "bank_transaction", None)


def paid_on(expense: Expense) -> date | None:
    """The day it was paid, or None while it is still to pay."""
    if not expense.to_pay:
        return expense.date
    line = _bank_line(expense)
    if line is not None:
        return line.booked_on
    return expense.paid_on


def status(expense: Expense, today: date) -> str:
    if paid_on(expense) is not None:
        return PAID
    if expense.due_date is not None and expense.due_date < today:
        return LATE
    return OPEN


def unpaid(day: date | None = None) -> Q:
    """paid_on() as a query: still to pay, with no bank line and no
    paid_on (by the end of `day`, when given). The one place outside
    paid_on() that says what paid is; the ledger asks it too."""
    if day is None:
        return Q(to_pay=True, paid_on__isnull=True, bank_transaction__isnull=True)
    not_by_hand = Q(paid_on__isnull=True) | Q(paid_on__gt=day)
    not_by_bank = Q(bank_transaction__isnull=True) | Q(bank_transaction__booked_on__gt=day)
    return Q(to_pay=True) & not_by_hand & not_by_bank


def open_expenses() -> QuerySet[Expense]:
    """Every expense still to pay today, oldest due first."""
    return Expense.objects.filter(unpaid()).order_by("due_date", "date", "pk")


def open_on(day: date) -> QuerySet[Expense]:
    """What was still to pay at the end of `day`: entered by then, and not
    paid by then, by hand or by bank (for the balance sheet, #110)."""
    return Expense.objects.filter(unpaid(day), date__lte=day)


def mark_paid(expense: Expense, day: date, *, privately: bool) -> None:
    """Paid by hand on `day`, privately or not. Not privately, a bank line
    can still come and take over its date (point 6)."""
    expense.paid_on = day
    expense.paid_privately = privately
    expense.save(update_fields=["paid_on", "paid_privately", "updated_at"])


def mark_open(expense: Expense) -> None:
    """Undo paid by hand: open again, as it was entered."""
    expense.paid_on = None
    expense.paid_privately = False
    expense.save(update_fields=["paid_on", "paid_privately", "updated_at"])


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
