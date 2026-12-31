# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools that only read: documents, contacts, expenses, reports and
what waits."""

import base64

from django.db.models import Count
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.bank import to_do as bank
from huismus.bank.models import BankStatement
from huismus.business import smtp
from huismus.business.kor_limit import kor_limit_status
from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.listing import contact_name
from huismus.documents.mailing import (
    attachment,
)
from huismus.documents.models import Document
from huismus.documents.numbering import NumberingError, next_numbers_if_issued_today
from huismus.documents.pdf import render_pdf
from huismus.documents.vat import rate_label
from huismus.expenses.models import Expense, ExpenseCategory
from huismus.overview.dashboard import outstanding_invoices
from huismus.overview.todo import current_todo
from huismus.reports import filing
from huismus.reports.periods import Period
from huismus.reports.vat_return import EXEMPT_NOTE, KOR_NOTE, NOT_COUNTED_TITLES, compute_vat_return
from huismus.reports.year_overview import compute_year_overview

from .base import (
    ToolError,
    WithContent,
    document_detail,
    document_from,
    document_summary,
    euros_text,
    iso_date,
    plain_text,
)


def get_overview(arguments):
    year = arguments.get("year") or timezone.localdate().year
    overview = compute_year_overview(year)
    outstanding = outstanding_invoices()
    data = {
        "year": year,
        "revenue": euros_text(overview.revenue_cents),
        "open_invoices": outstanding["count"],
        "outstanding": euros_text(outstanding["total_cents"]),
        "overdue_invoices": outstanding["overdue_count"],
        # Te doen on the Overzicht, the same rows (overview.todo).
        "to_do": [
            {
                "kind": item.kind,
                "title": plain_text(item.title),
                "detail": plain_text(item.detail),
                "path": item.url or item.action_url,
            }
            for item in current_todo(timezone.localdate(), outstanding).items
        ],
    }
    kor = kor_limit_status(year)
    if kor is not None:
        data["kor_limit"] = {
            "limit": euros_text(kor.limit_cents),
            "percent_of_limit": kor.percent,
            "warning_from_percent": kor.warning_percent,
            "level": kor.level,
        }
    return data


STATUS_FILTERS = {
    "draft": lambda d: d.status == "draft",
    "issued": lambda d: d.status == "issued",
    # As the screens show it: a sent quote past its date is expired.
    "sent": lambda d: d.shown_status == "sent",
    "accepted": lambda d: d.status == "accepted",
    "declined": lambda d: d.status == "declined",
    "expired": lambda d: d.shown_status == "expired",
    "open": lambda d: d.payment_state in ("unpaid", "partial"),
    "overdue": lambda d: d.is_overdue,
    "paid": lambda d: d.payment_state in ("paid", "credited"),
}


def search_documents(arguments):
    """Filtered in Python, like the invoice list (documents.listing):
    payment_state is a property, not a column."""
    documents = Document.objects.with_payment_totals().select_related("contact")
    if arguments.get("kind"):
        documents = documents.filter(kind=arguments["kind"])
    if arguments.get("year"):
        documents = documents.filter(issue_date__year=arguments["year"])
    if arguments.get("contact_id"):
        documents = documents.filter(contact_id=arguments["contact_id"])
    documents = documents.order_by("-issue_date", "-pk")
    keep = STATUS_FILTERS.get(arguments.get("status"), lambda d: True)
    query = (arguments.get("query") or "").lower()
    limit = min(arguments.get("limit") or 20, 100)
    found = []
    for document in documents:
        if not keep(document):
            continue
        if query and query not in f"{document.number} {contact_name(document)}".lower():
            continue
        found.append(document_summary(document))
        if len(found) == limit:
            break
    return {"documents": found}


def get_document(arguments):
    return document_detail(document_from(arguments))


def search_contacts(arguments):
    contacts = Contact.objects.filter(archived=False).order_by("company_name", "last_name")
    query = (arguments.get("query") or "").lower()
    limit = min(arguments.get("limit") or 20, 100)
    found = []
    for contact in contacts:
        haystack = f"{contact.display_name} {contact.first_name} {contact.last_name}"
        if query and query not in f"{haystack} {contact.email} {contact.city}".lower():
            continue
        found.append(
            {
                "id": contact.pk,
                "name": contact.display_name,
                "customer_number": contact.customer_number,
                "city": contact.city,
                "email": contact.email,
            }
        )
        if len(found) == limit:
            break
    return {"contacts": found}


def list_expenses(arguments):
    year = arguments.get("year") or timezone.localdate().year
    expenses = Expense.objects.filter(date__year=year).prefetch_related("lines__category")
    overview = compute_year_overview(year)
    result = {
        "year": year,
        # The year overview's own total: gross under the KOR, without VAT
        # and with the input VAT apart without it (SPEC.md M21, part 3).
        "total": euros_text(overview.expenses_cents),
        "total_without_vat": overview.shows_input_vat,
        "expenses": [
            {
                "date": iso_date(expense.date),
                "supplier": expense.supplier,
                "description": expense.description,
                "category": expense.category_names or None,
                "amount": euros_text(expense.amount_cents),
            }
            for expense in expenses.order_by("date", "pk")
        ],
        # The names add_expense accepts.
        "categories": [category.name for category in ExpenseCategory.objects.all()],
    }
    if overview.shows_input_vat:
        result["input_vat"] = euros_text(overview.input_vat_cents)
    return result


def get_vat_return(arguments):
    """The VAT return page (SPEC.md M21, part 5): the same boxes and the
    same "Niet meegeteld", from compute_vat_return(). Under the KOR only
    the page's notice, as the page has no figures then."""
    period = Period.parse(arguments.get("period"), today=timezone.localdate())
    report = compute_vat_return(period)
    if report.kor_on:
        note = EXEMPT_NOTE if Settings.load().vat_exempt else KOR_NOTE
        return {"kor": True, "note": str(note)}

    def document(item, *, vat=True, **extra):
        found = {
            "id": item.document.pk,
            "number": item.number,
            "date": iso_date(item.issue_date),
            "revenue": euros_text(item.revenue_cents),
        }
        if vat:
            found["vat"] = euros_text(item.tax_cents)
        return {**found, **extra}

    items = {
        "without_rows": [document(item) for item in report.without_rows],
        "other_rates": [
            document(item, rate=rate_label(item.rate_bp)) for item in report.other_rates
        ],
        "reverse_charge_elsewhere": [
            document(item, country=item.country or None) for item in report.reverse_charge_elsewhere
        ],
        # As on the page: no VAT, under the KOR it is always 0.
        "kor_documents": [document(item, vat=False) for item in report.kor_documents],
        "back_in_draft": [
            {"id": draft.pk, "number": draft.number, "date": iso_date(draft.issue_date)}
            for draft in report.back_in_draft
        ],
        "lines_missing": [
            {
                "expense_id": line.expense_id,
                # As named on the page.
                "supplier": line.expense.supplier or line.expense.description or _("Uitgave"),
                "date": iso_date(line.expense.date),
                "description": line.description,
                "amount": euros_text(line.amount_cents),
            }
            for line in report.lines_missing
        ],
    }
    data = {
        "period": str(period),
        "first_day": iso_date(period.first_day),
        "last_day": iso_date(period.last_day),
        "boxes": [
            {
                "box": box.code,
                "title": box.title,
                "revenue": euros_text(box.revenue_cents),
                "vat": euros_text(box.tax_cents),
            }
            for box in report.boxes
        ],
        "5a": euros_text(report.owed_cents),
        "5b": euros_text(report.input_vat_cents),
    }
    if report.reverse_charged_input_vat_cents:
        data["5b_reverse_charged"] = euros_text(report.reverse_charged_input_vat_cents)
    data["to_get_back" if report.balance_cents < 0 else "to_pay"] = euros_text(
        report.balance_abs_cents
    )
    # In the order of the page, which is that of NOT_COUNTED_TITLES; items
    # has a key for each of its kinds.
    data["not_counted"] = [
        {"kind": kind, "title": str(title), "items": items[kind]}
        for kind, title in NOT_COUNTED_TITLES.items()
        if items[kind]
    ]
    # Recorded as filed (issue #377): when, and what differs since.
    recorded = filing.filing_for(period)
    if recorded:
        data["filed_on"] = iso_date(timezone.localtime(recorded.filed_at).date())
        changed = filing.differences(recorded, today=timezone.localdate())
        if changed:
            data["changed_since_filing"] = [
                {
                    "box": row.code,
                    "title": row.title,
                    "part": row.part,
                    "in_return": euros_text(row.filed_cents),
                    "now": euros_text(row.now_cents),
                    "difference": euros_text(row.difference_cents),
                }
                for row in changed
            ]
    return data


def get_year_overview(arguments):
    """Rapporten → Jaaroverzicht: compute_year_overview() as it is, nothing
    counted anew."""
    year = arguments.get("year") or timezone.localdate().year
    overview = compute_year_overview(year)

    def costs(cents_without, input_vat_cents) -> dict:
        found = {"costs": euros_text(cents_without)}
        if overview.shows_input_vat:
            found["input_vat"] = euros_text(input_vat_cents)
        return found

    return {
        "year": year,
        # "Kosten" (gross) or "Kosten zonder btw", as the page says.
        "costs_label": str(overview.costs_label),
        "costs_without_vat": overview.shows_input_vat,
        "revenue": euros_text(overview.revenue_cents),
        **costs(overview.expenses_cents, overview.input_vat_cents),
        "profit": euros_text(overview.profit_cents),
        "quarters": [
            {
                "quarter": f"Q{quarter.quarter}",
                "revenue": euros_text(quarter.revenue_cents),
                **costs(quarter.expenses_cents, quarter.input_vat_cents),
                "profit": euros_text(quarter.profit_cents),
            }
            for quarter in overview.quarters
        ],
        "costs_by_category": [
            {"category": category.name, "amount": euros_text(category.amount_cents)}
            for category in overview.by_category
        ],
    }


# How many invoices or expenses to choose from a line under Te doen
# gives: the ones that fit first (bank.to_do).
BANK_CHOICES = 5


def bank_line_data(line) -> dict:
    return {
        "id": line.pk,
        "date": iso_date(line.booked_on),
        # Positive: money in, for an invoice; negative: out, for an expense.
        "amount": euros_text(line.amount_cents),
        "direction": "out" if line.is_outgoing else "in",
        "name": line.counterparty_name,
        "description": line.description,
        "reference": line.reference,
    }


def _bank_choice(choice, *, outgoing: bool) -> dict:
    """An open invoice (money in) or an expense without a bank line (out)."""
    if not outgoing:
        return {
            "invoice_id": choice.pk,
            "number": choice.number,
            "customer": choice.customer,
            "outstanding": euros_text(choice.outstanding_cents),
        }
    return {
        "expense_id": choice.pk,
        "date": iso_date(choice.date),
        "supplier": choice.supplier,
        "description": choice.description,
        "amount": euros_text(choice.gross_cents),
    }


def _waiting_line(item) -> dict:
    found = bank_line_data(item.line)
    if item.proposal is not None:
        found["proposal"] = _bank_choice(item.proposal, outgoing=item.line.is_outgoing)
        if not item.line.is_outgoing and item.difference_cents:
            # More (positive) or less (negative) than what is open on it.
            found["difference"] = euros_text(item.difference_cents)
    elif item.vat_return is not None:
        found["proposal"] = vat_return_data(item)
    else:
        found["choices"] = [
            _bank_choice(choice, outgoing=item.line.is_outgoing)
            for choice in item.choices[:BANK_CHOICES]
        ]
    return found


def vat_return_data(item) -> dict:
    """VAT to or from the Belastingdienst, as the bank page proposes it (#110)."""
    return {
        "vat_return": item.vat_return_name or _("Btw uit je beginbalans"),
        "vat_amount": euros_text(item.vat_owed_cents),
    }


def booked_line_data(line) -> dict:
    found = {**bank_line_data(line), "state": str(line.get_state_display())}
    payments = line.invoice_payments
    if len(payments) == 1:
        document = payments[0].document
        found["invoice"] = {"id": document.pk, "number": document.number}
    elif payments:
        # One transfer for several invoices (#255).
        found["invoices"] = [
            {"id": p.document.pk, "number": p.document.number, "paid": euros_text(p.amount_cents)}
            for p in payments
        ]
    elif line.expense_id:
        found["expense_id"] = line.expense_id
    elif line.loan is not None:
        found["loan"] = line.loan.name
    return found


def list_bank(arguments):
    """Bank: the page's three sections, from the page's own functions."""
    to_do, unknown = bank.to_do_and_unknown()
    statement = BankStatement.objects.first()
    limit = min(arguments.get("limit") or 20, 100)
    return {
        "to_do": [_waiting_line(item) for item in to_do],
        # As the page: the booked lines of the latest statement.
        "latest_statement": None
        if statement is None
        else {
            "name": statement.filename,
            "read": iso_date(timezone.localdate(statement.created_at)),
        },
        "booked": [booked_line_data(line) for line in bank.booked_lines(statement)],
        "not_recognised": [bank_line_data(item.line) for item in unknown[:limit]],
        "not_recognised_total": len(unknown),
        "path": reverse("bank:statement"),
    }


def list_categories(arguments):
    """Uitgaven → Categorieën, with the same count per category."""
    # order_by() by hand: a GROUP BY drops Meta.ordering (issue #427).
    categories = ExpenseCategory.objects.annotate(
        expense_count=Count("lines__expense", distinct=True)
    ).order_by("sort_order", "name")
    return {
        "categories": [
            {"id": category.pk, "name": category.name, "expenses": category.expense_count}
            for category in categories
        ],
        "path": reverse("expenses:category_list"),
    }


def get_document_pdf(arguments):
    """The PDF the app gives: for an issued invoice, credit note or a sent
    quote the one of the PDF button, which is the imported original while
    it is still the document (mailing.attachment, Document.primary_original_pdf);
    for a draft the editor's preview, marked VOORBEELD."""
    document = document_from(arguments)
    data = {"id": document.pk, "kind": document.kind, "status": document.shown_status}
    if document.status == "draft":
        content = render_pdf(document, preview=True)
        data["preview"] = True
        # None until it is issued; a draft reopened with "Toch bewerken" keeps its own.
        data["number"] = document.number or None
        data["note"] = _(
            "Dit is een concept: de PDF heeft VOORBEELD op elke pagina. "
            "Stuur hem niet als factuur naar je klant."
        )
        name = f"concept-{document.pk}.pdf"
    else:
        name, content = attachment(document)
        data["number"] = document.number
        data["preview"] = False
        data["made_by"] = "original" if document.primary_original_pdf() else "huismus"
    related = document.related_document
    if document.kind == "credit_note" and related is not None:
        data["corrects_invoice"] = related.number
    data["name"] = name
    return WithContent(
        data,
        [
            {
                "type": "resource",
                "resource": {
                    "uri": f"huismus://documents/{document.pk}/{name}",
                    "mimeType": "application/pdf",
                    "blob": base64.b64encode(content).decode("ascii"),
                },
            }
        ],
    )


def get_settings(arguments):
    """What an assistant needs to work well, and nothing more: no address,
    registration numbers, bank account, mail server, passwords, keys or
    backups (huismus-intern/besluiten.md, 2026-11-22)."""
    settings = Settings.load()
    try:
        numbers = next_numbers_if_issued_today(settings)
    except NumberingError as error:
        # The number format can't make a number: say why, don't hide it.
        raise ToolError(str(error)) from error
    return {
        "business_name": settings.business_name,
        "kor": settings.kor_enabled,
        "no_vat_for_another_reason": settings.vat_exempt,
        "default_language": settings.default_language,
        "currency": settings.currency,
        "payment_terms_days": settings.default_payment_terms_days,
        "numbering_restarts_yearly": settings.number_reset_yearly,
        # Nothing is reserved: issuing today would give these. Credit
        # notes share the invoices' sequence (NumberSequence, and
        # documents.drafts.peek_number_for).
        "next_number_if_issued_now": {
            "invoice": numbers["invoice"],
            "credit_note": numbers["invoice"],
            "quote": numbers["quote"],
        },
        "mail_set_up": smtp.is_configured(settings) and not smtp.password_is_missing(settings),
    }
