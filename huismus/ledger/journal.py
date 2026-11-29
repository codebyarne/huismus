# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bookings of a period (issue #397), derived from what is fixed
already and stored nowhere (product-owner agent 2026-11-13 for the
auditfile, and for the ledger on 2026-11-29):

- an invoice: Debiteuren to revenue and VAT per box; a credit note the
  other way round;
- a payment: Bank to Debiteuren;
- an expense: costs per category and input VAT to Bank.

Derived, because an expense can still change and "Toch bewerken" can take
an invoice back to draft: bookings stored next to them could drift apart.

Amounts come from a document's stored totals and the VAT per rate stored
when it was issued (invariant 3, CLAUDE.md hard rule 4), the same rows the
VAT return reads, in the same boxes (reports.vat_return.sales_box). An
expense's amounts are the user's own: under the KOR, or without VAT for
another reason, its VAT counts nowhere and the costs are gross (hard rule
7), as on the year overview. So the accounts add up to the cent to both
reports.

A booking line carries one signed number, debit positive.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from django.utils.translation import gettext as _

from huismus.business.models import Settings
from huismus.documents.models import Document, Payment
from huismus.expenses.models import INPUT_VAT_RATES, Expense, ExpenseCategory, VatRate
from huismus.reports.vat_return import PURCHASE_BOX_BY_RATE, customer_country, sales_box

from .accounts import (
    BANK,
    DEBTORS,
    INPUT_VAT,
    NO_CATEGORY,
    REVENUE,
    REVENUE_ELSEWHERE,
    VAT_ELSEWHERE,
    VAT_TO_PAY,
    category_account,
)

SALES, BANK_JOURNAL, PURCHASES = "VK", "BNK", "IK"


# The VAT code of input VAT: box 5b of the VAT return.
INPUT_VAT_CODE = "5b"
# The percentage of an expense line's rate, as the auditfile writes it.
PERCENT_BY_RATE = {VatRate.HIGH: "21", VatRate.LOW: "9", VatRate.ZERO: "0"}


@dataclass(frozen=True)
class VatInfo:
    """The VAT that a revenue or cost line is the base of."""

    code: str  # the box of the VAT return, or INPUT_VAT_CODE
    percent: str  # "21", "9", "0", or another rate of an old document
    cents: int  # debit positive, as the line


@dataclass
class Line:
    account: str
    cents: int  # debit positive, credit negative
    description: str = ""
    contact_id: int | None = None
    vat: VatInfo | None = None


@dataclass
class Transaction:
    journal: str
    day: date
    description: str
    reference: str
    invoice: str = ""
    lines: list[Line] = field(default_factory=list)


class UnbalancedBooking(ValueError):
    """A booking whose debit isn't its credit: a bug in Huismus."""


def _sign(document) -> int:
    return -1 if document.kind == "credit_note" else 1


def _vat_rows(document) -> list:
    """The VAT per rate stored at issue, as the VAT return reads it: none
    for a document with the KOR text, which the VAT return names apart
    under "Niet meegeteld" (reports/vat_return.py) instead of in a box.
    An import whose stored totals are not those of its lines has no rows
    (documents.totals.vat_rows)."""
    if document.kor_text_snapshot:
        return []
    return list(document.vat_rows.all())


def _percent(rate_bp: int) -> str:
    whole, remainder = divmod(rate_bp, 100)
    return f"{whole}.{remainder:02d}".rstrip("0").rstrip(".")


def _sale(document) -> Transaction:
    sign = _sign(document)
    customer = (document.contact_snapshot or {}).get("display_name", "")
    transaction = Transaction(
        SALES,
        document.issue_date,
        " ".join(filter(None, [document.get_kind_display(), document.number, customer])),
        document.number,
        invoice=document.number,
    )
    transaction.lines.append(Line(DEBTORS, sign * document.total_cents, "", document.contact_id))
    rows = _vat_rows(document)
    if rows:
        country = customer_country(document)
        for row in rows:
            code = sales_box(row.rate_bp, row.reverse_charge, country)
            vat = VatInfo(code, _percent(row.rate_bp), -sign * row.tax_cents) if code else None
            transaction.lines.append(
                Line(REVENUE.get(code, REVENUE_ELSEWHERE), -sign * row.revenue_cents, vat=vat)
            )
            transaction.lines.append(
                Line(VAT_TO_PAY.get(code, VAT_ELSEWHERE), -sign * row.tax_cents)
            )
    else:
        transaction.lines.append(Line(REVENUE_ELSEWHERE, -sign * document.subtotal_cents))
    # Whatever the rows leave of the stored total: the VAT of a document
    # without rows, or an import whose stated total is not its subtotal
    # plus VAT (a rounding cent of the package it came from).
    rest = -sum(line.cents for line in transaction.lines)
    if rest:
        transaction.lines.append(Line(VAT_ELSEWHERE, rest))
    return transaction


def _payment(payment) -> Transaction:
    document = payment.document
    cents = _sign(document) * payment.amount_cents
    return Transaction(
        BANK_JOURNAL,
        payment.paid_on,
        _("Betaling %(number)s") % {"number": document.number},
        document.number,
        invoice=document.number,
        lines=[
            Line(BANK, cents),
            Line(DEBTORS, -cents, "", document.contact_id),
        ],
    )


def _purchase(expense, cost_account: dict, no_vat: bool) -> Transaction:
    transaction = Transaction(
        PURCHASES,
        expense.date,
        " – ".join(filter(None, [expense.supplier, expense.description])) or _("Uitgave"),
        str(expense.pk),
    )
    lines = transaction.lines
    expense_lines = list(expense.lines.all())
    for line in expense_lines:
        account = cost_account.get(line.category_id, NO_CATEGORY)
        gross, vat = line.amount_cents, line.vat_info_cents
        counts = not no_vat and vat is not None
        if counts and line.vat_rate in INPUT_VAT_RATES:
            info = VatInfo(INPUT_VAT_CODE, PERCENT_BY_RATE[line.vat_rate], vat)
            lines.append(Line(account, gross - vat, line.description, vat=info))
            lines.append(Line(INPUT_VAT, vat, line.description))
        elif counts and line.vat_rate in PURCHASE_BOX_BY_RATE:
            # Reverse charged: what was paid has no VAT in it. The VAT is
            # owed and claimed back at once, as the VAT return counts it.
            box = PURCHASE_BOX_BY_RATE[line.vat_rate]
            lines.append(Line(account, gross, line.description))
            lines.append(Line(INPUT_VAT, vat, line.description))
            lines.append(Line(VAT_TO_PAY[box], -vat, line.description))
        else:
            lines.append(Line(account, gross, line.description))
    # The expense's own amount is what left the bank, as the year overview
    # counts it; lines that don't add up to it leave the rest uncategorised.
    rest = expense.amount_cents - sum(line.amount_cents for line in expense_lines)
    if rest:
        lines.append(Line(NO_CATEGORY, rest, _("Bedrag zonder uitgaveregel")))
    lines.append(Line(BANK, -expense.amount_cents))
    return transaction


def issued():
    """The invoices and credit notes that are in the books."""
    return Document.objects.filter(kind__in=("invoice", "credit_note"), status="issued")


def journal(first_day: date, last_day: date) -> list[Transaction]:
    """Every booking from `first_day` up to and including `last_day`:
    sales by invoice date and number, then payments, then expenses, each
    by date. A booking whose amounts are all 0 (an invoice of € 0) has no
    lines. Raises UnbalancedBooking for a booking that doesn't close."""
    sales = (
        issued()
        .filter(issue_date__range=(first_day, last_day))
        .prefetch_related("vat_rows")
        .order_by("issue_date", "number", "pk")
    )
    payments = (
        Payment.objects.filter(paid_on__range=(first_day, last_day), document__in=issued())
        .select_related("document")
        .order_by("paid_on", "pk")
    )
    expenses = (
        Expense.objects.filter(date__range=(first_day, last_day))
        .prefetch_related("lines")
        .order_by("date", "pk")
    )
    cost_account = {c.pk: category_account(c) for c in ExpenseCategory.objects.all()}
    no_vat = Settings.load().no_vat

    transactions = [_sale(document) for document in sales]
    transactions += [_payment(payment) for payment in payments]
    transactions += [_purchase(expense, cost_account, no_vat) for expense in expenses]
    for transaction in transactions:
        transaction.lines = [line for line in transaction.lines if line.cents]
        # Every booking closes by construction; one that doesn't is a bug,
        # and nothing may be read from a ledger with it.
        if sum(line.cents for line in transaction.lines):
            raise UnbalancedBooking(
                f"Boeking sluit niet: {transaction.journal} {transaction.reference}"
            )
    return transactions


def year_journal(year: int) -> list[Transaction]:
    return journal(date(year, 1, 1), date(year, 12, 31))


def balances(transactions: list[Transaction]) -> dict[str, int]:
    """The movement per account, debit positive. Accounts without a
    booking aren't in it."""
    totals: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        for line in transaction.lines:
            totals[line.account] += line.cents
    return dict(totals)


def opening_debtors(first_day: date) -> dict[int | None, int]:
    """What each customer still owed on `first_day`, from everything
    before it."""
    owed: dict[int | None, int] = defaultdict(int)
    for document in (
        issued().filter(issue_date__lt=first_day).only("kind", "total_cents", "contact_id")
    ):
        owed[document.contact_id] += _sign(document) * document.total_cents
    payments = Payment.objects.filter(paid_on__lt=first_day, document__in=issued()).select_related(
        "document"
    )
    for payment in payments:
        owed[payment.document.contact_id] -= _sign(payment.document) * payment.amount_cents
    return {contact: cents for contact, cents in owed.items() if cents}
