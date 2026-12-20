# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one place that writes an expense's lines and its totals.

An expense has lines, as in Moneybird (huismus-intern/besluiten.md,
2026-11-02). Its amount is the sum of the lines' gross amounts, its VAT
the sum of what the lines state for information (invariant 7: never
subtracted). Every writer (the form, both imports, the demo data) goes
through save_lines() or, many at once, create_expenses(), so
Expense.amount_cents can't drift from its lines.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db import transaction

from huismus.documents.totals import round_half_up_cents

from .models import Expense, ExpenseCategory, ExpenseLine, ExpensePayment, Project, UsedFor


@dataclass(frozen=True)
class ExpenseLineInput:
    description: str
    amount_cents: int  # gross
    vat_info_cents: int | None
    category: ExpenseCategory | None
    vat_rate: str = ""  # a VatRate, or "" (see ExpenseLine.vat_rate)
    # The investment the line is part of (#124), kept when the lines are
    # replaced.
    asset_id: int | None = None
    used_for: str = UsedFor.TAXED  # a UsedFor (#282)
    project: Project | None = None  # what the costs were for (#234)


def expense_totals(lines) -> tuple[int, int | None]:
    """(amount, VAT) of an expense with these lines: plain sums. The VAT
    is None when no line states any."""
    vats = [line.vat_info_cents for line in lines if line.vat_info_cents is not None]
    return sum(line.amount_cents for line in lines), (sum(vats) if vats else None)


def save_lines(expense, lines: list[ExpenseLineInput]) -> None:
    """Replaces all lines of a saved expense (their ids change) and stores
    its totals, in one transaction, so it never ends up with no lines."""
    with transaction.atomic():
        expense.lines.all().delete()
        ExpenseLine.objects.bulk_create(
            ExpenseLine(
                expense=expense,
                position=position,
                description=line.description,
                amount_cents=line.amount_cents,
                vat_info_cents=line.vat_info_cents,
                vat_rate=line.vat_rate,
                used_for=line.used_for,
                category=line.category,
                project=line.project,
                asset_id=line.asset_id,
            )
            for position, line in enumerate(lines)
        )
        expense.amount_cents, expense.vat_info_cents = expense_totals(lines)
        expense.save(update_fields=["amount_cents", "vat_info_cents", "updated_at"])


def create_expense(lines: list[ExpenseLineInput], *, paid_on: date | None = None, **fields):
    """A new expense with these lines; `fields`: date, supplier, description,
    source, external_id, and to_pay and due_date (#398). `paid_on`: one
    still to pay that was paid on that day (an import), as one payment for
    its whole amount."""
    with transaction.atomic():
        expense = Expense.objects.create(amount_cents=0, **fields)
        save_lines(expense, lines)
        if paid_on is not None:
            ExpensePayment.objects.create(
                expense=expense, paid_on=paid_on, amount_cents=expense.amount_cents
            )
    return expense


def create_expenses(expenses: list[tuple[list[ExpenseLineInput], dict]]) -> None:
    """Many new expenses at once, each as create_expense() makes it: a
    (lines, fields) pair per expense. Two inserts in all instead of a few
    per expense, for the demo data's hundreds (#395). bulk_create() gives
    the new expenses their ids, in this order (SQLite 3.35+, as Django
    5 needs), so each line goes to its own expense."""
    new = []
    paid_on = []
    for lines, fields in expenses:
        amount_cents, vat_info_cents = expense_totals(lines)
        fields = dict(fields)
        paid_on.append(fields.pop("paid_on", None))
        new.append(Expense(**fields, amount_cents=amount_cents, vat_info_cents=vat_info_cents))
    with transaction.atomic():
        created = Expense.objects.bulk_create(new)
        ExpensePayment.objects.bulk_create(
            ExpensePayment(expense=expense, paid_on=day, amount_cents=expense.amount_cents)
            for expense, day in zip(created, paid_on, strict=True)
            if day is not None
        )
        ExpenseLine.objects.bulk_create(
            ExpenseLine(
                expense=expense,
                position=position,
                description=line.description,
                amount_cents=line.amount_cents,
                vat_info_cents=line.vat_info_cents,
                vat_rate=line.vat_rate,
                used_for=line.used_for,
                category=line.category,
                project=line.project,
            )
            for expense, (lines, _fields) in zip(created, expenses, strict=True)
            for position, line in enumerate(lines)
        )


def split_gross(total_cents: int, subtotals: list[int]) -> list[int]:
    """`total_cents` (gross, what was paid) over lines in proportion to
    their subtotals, half-up per line, with the cents left by rounding on
    the last line, so the lines always add up to exactly the total. For
    Moneybird's incoming documents, whose lines have no gross amount
    (huismus/imports/commit.py)."""
    weight = sum(subtotals)
    if weight == 0:
        return [0] * (len(subtotals) - 1) + [total_cents]
    shares = [
        round_half_up_cents(Decimal(total_cents) * subtotal / weight) for subtotal in subtotals[:-1]
    ]
    return [*shares, total_cents - sum(shares)]
