# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bookings of invoices and credit notes (issue #397): Debiteuren to
revenue and VAT per box, a credit note the other way round."""

from datetime import date

from huismus.documents.models import Document

from .accounts import DEBTORS, REVENUE, REVENUE_ELSEWHERE, VAT_ELSEWHERE, VAT_TO_PAY
from .booking import SALES, Line, Transaction, VatInfo
from .vat_boxes import customer_country, sales_box


def booking_sign(document) -> int:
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
    sign = booking_sign(document)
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
            # Exempt revenue (#282) is in no box of the VAT return.
            code = None if row.vat_exempt else sales_box(row.rate_bp, row.reverse_charge, country)
            vat = VatInfo(code, _percent(row.rate_bp), -sign * row.tax_cents) if code else None
            revenue = REVENUE.get(code or "", REVENUE_ELSEWHERE)
            to_pay = VAT_TO_PAY.get(code or "", VAT_ELSEWHERE)
            transaction.lines.append(Line(revenue, -sign * row.revenue_cents, vat=vat))
            transaction.lines.append(Line(to_pay, -sign * row.tax_cents))
    else:
        transaction.lines.append(Line(REVENUE_ELSEWHERE, -sign * document.subtotal_cents))
    # Whatever the rows leave of the stored total: the VAT of a document
    # without rows, or an import whose stated total is not its subtotal
    # plus VAT (a rounding cent of the package it came from).
    rest = -sum(line.cents for line in transaction.lines)
    if rest:
        transaction.lines.append(Line(VAT_ELSEWHERE, rest))
    return transaction


def issued():
    """The invoices and credit notes that are in the books."""
    return Document.objects.filter(kind__in=("invoice", "credit_note"), status="issued")


def sale_bookings(first_day: date, last_day: date) -> list[Transaction]:
    """The invoices and credit notes of a period, by date and number."""
    documents = (
        issued()
        .filter(issue_date__range=(first_day, last_day))
        .prefetch_related("vat_rows")
        .order_by("issue_date", "number", "pk")
    )
    return [_sale(document) for document in documents]
