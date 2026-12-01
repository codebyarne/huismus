# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools for what happens to a document after it is made: payments,
reminders, quotes, copies, deleting and reopening."""

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.core import form_messages
from huismus.documents.drafts import (
    copy_document,
    deletable_drafts,
    delete_draft,
)
from huismus.documents.forms import PAYMENT_METHOD_CHOICES, PaymentForm
from huismus.documents.listing import contact_name
from huismus.documents.mailing import (
    default_message,
    default_recipients,
    send_document,
)
from huismus.documents.models import Document
from huismus.documents.payments import record_payment
from huismus.documents.quoting import (
    QuoteError,
    accept_quote,
    convert_to_invoice,
    decline_quote,
    expire_quote,
)
from huismus.documents.reminders import sent_reminders
from huismus.documents.reopening import NOTHING_TO_UNDO, ReopenError, reopen, undo_reopen
from huismus.expenses import adding
from huismus.expenses.models import Expense

from .base import ToolError, document_detail, document_from, euros_text, iso_date
from .confirm import mail_ready
from .expenses import category_from, expense_from


def preview_delete(arguments):
    """What delete_draft, delete_expense or delete_category will remove."""
    what = arguments.get("what")
    if what == "draft":
        document = _deletable_draft(arguments)
        return {
            "action": "delete_draft",
            "id": document.pk,
            "kind": document.kind,
            "customer": contact_name(document),
            "total": euros_text(document.total_cents),
            "after": _("Het concept heeft nog geen nummer. Het gaat weg en komt niet terug."),
        }
    if what == "expense":
        expense = expense_from(arguments)
        receipts_with_it = expense.attachments.count()
        found = {
            "action": "delete_expense",
            "id": expense.pk,
            "date": iso_date(expense.date),
            "supplier": expense.supplier,
            "amount": euros_text(expense.amount_cents),
            "attachments": receipts_with_it,
        }
        notes = []
        if receipts_with_it:
            notes.append(_("Het bonnetje gaat mee weg. Dat is je bewijs van de uitgave."))
        if hasattr(expense, "bank_transaction"):
            notes.append(_("De afschrijving op de bank staat daarna weer bij Te doen."))
        found["after"] = " ".join(str(note) for note in notes) or _(
            "De uitgave gaat weg en komt niet terug."
        )
        return found
    if what == "category":
        category = category_from(arguments)
        used = Expense.objects.filter(lines__category=category).distinct().count()
        if used:
            raise ToolError(str(adding.CATEGORY_IN_USE))
        return {"action": "delete_category", "id": category.pk, "name": category.name}
    raise ToolError(_("Verwijderen kan bij een concept, een uitgave of een categorie."))


def _invoice_for_payment(arguments) -> Document:
    return document_from(arguments, kind="invoice", status="issued")


def _payment_form(arguments) -> PaymentForm:
    """The form of "Betaling registreren", as the user fills it in."""
    form = PaymentForm(
        {
            "paid_on": arguments.get("paid_on") or timezone.localdate().isoformat(),
            "amount_cents": str(arguments.get("amount", "")),
            "method": arguments.get("method") or PAYMENT_METHOD_CHOICES[0][0],
            "note": arguments.get("note") or "",
        }
    )
    if not form.is_valid():
        raise ToolError(form_messages.as_text(form))
    return form


def payment_effect(invoice, cents) -> dict:
    left = invoice.outstanding_cents - cents
    if left < 0:
        return {"overpaid": euros_text(-left)}
    return {"outstanding_after": euros_text(left)}


def preview_payment(arguments):
    invoice = _invoice_for_payment(arguments)
    form = _payment_form(arguments)
    cents = form.cleaned_data["amount_cents"]
    return {
        "action": "record_payment",
        "id": invoice.pk,
        "number": invoice.number,
        "customer": contact_name(invoice),
        "amount": euros_text(cents),
        "paid_on": iso_date(form.cleaned_data["paid_on"]),
        "method": form.cleaned_data["method"],
        "outstanding_now": euros_text(invoice.outstanding_cents),
        **payment_effect(invoice, cents),
    }


def record_payment_tool(arguments):
    invoice = _invoice_for_payment(arguments)
    record_payment(invoice, _payment_form(arguments))
    return {
        **document_detail(Document.objects.with_payment_totals().get(pk=invoice.pk)),
        "path": reverse("documents:edit", kwargs={"pk": invoice.pk}),
    }


def _reminder(arguments) -> tuple[Document, str, str, str]:
    """As the button Herinnering sturen: only an invoice that is overdue
    (documents.views.document_reminder), then the same checks as mailing."""
    invoice = document_from(arguments, kind="invoice", status="issued")
    if invoice.days_overdue is None:
        raise ToolError(
            _("Factuur %(number)s is niet te laat. Er is geen herinnering gestuurd.")
            % {"number": invoice.number}
        )
    mail_ready(invoice)
    subject, body = default_message(invoice, reminder=True)
    return invoice, default_recipients(invoice), subject, body


def preview_reminder(arguments):
    invoice, to, subject, _body = _reminder(arguments)
    return {
        "action": "send_reminder",
        "id": invoice.pk,
        "number": invoice.number,
        "to": to,
        "subject": subject,
        "outstanding": euros_text(invoice.outstanding_cents),
        "days_overdue": invoice.days_overdue,
        # Which reminder this would be: 1, or 2, 3… with the follow-up text (#376).
        "reminder_number": sent_reminders(invoice).next_number,
        "attachment": f"{invoice.number}.pdf",
    }


def send_reminder(arguments):
    invoice, to, subject, body = _reminder(arguments)
    log = send_document(invoice, to=[to], subject=subject, body=body, bcc_self=False, reminder=True)
    if not log.succeeded:
        raise ToolError(f"{log.plain_error} {log.error}")
    return {"id": invoice.pk, "number": invoice.number, "to": to, "sent": True}


QUOTE_ANSWERS = {"accepted": accept_quote, "declined": decline_quote, "expired": expire_quote}


def answer_quote(arguments):
    quote = document_from(arguments, kind="quote")
    answer = QUOTE_ANSWERS.get(arguments.get("answer"))
    if answer is None:
        raise ToolError(_("Een offerte is geaccepteerd, afgewezen of verlopen."))
    try:
        answer(quote)
    except QuoteError as refusal:
        raise ToolError(str(refusal)) from refusal
    return document_detail(Document.objects.with_payment_totals().get(pk=quote.pk))


def _with_path(document) -> dict:
    url = "quotes:edit" if document.kind == "quote" else "documents:edit"
    return {
        **document_detail(Document.objects.with_payment_totals().get(pk=document.pk)),
        "path": reverse(url, kwargs={"pk": document.pk}),
    }


def convert_quote(arguments):
    try:
        invoice = convert_to_invoice(document_from(arguments, kind="quote"))
    except QuoteError as refusal:
        raise ToolError(str(refusal)) from refusal
    return _with_path(invoice)


def copy_document_tool(arguments):
    return _with_path(copy_document(document_from(arguments, kind__in=["invoice", "quote"])))


def _deletable_draft(arguments) -> Document:
    document = document_from(arguments, status="draft")
    if not deletable_drafts().filter(pk=document.pk).exists():
        raise ToolError(
            _(
                "Dit concept heeft al een nummer, dus het kan niet weg. "
                "Zet het terug of geef het opnieuw uit."
            )
        )
    return document


def delete_draft_tool(arguments):
    document = _deletable_draft(arguments)
    answer = {"id": document.pk, "kind": document.kind, "deleted": True}
    delete_draft(document)
    return answer


def _reopenable(arguments) -> Document:
    return document_from(arguments, kind__in=["invoice", "credit_note"])


def preview_reopen(arguments):
    """What Toch bewerken, or undoing it, will do, in the words of the
    detail page's dialog."""
    document = _reopenable(arguments)
    found = {"id": document.pk, "kind": document.kind, "number": document.number or None}
    if document.status == "issued":
        if document.kind == "credit_note":
            advice = _(
                "%(number)s is uitgegeven. Een uitgegeven creditnota corrigeer je meestal "
                "met een nieuw document: dan blijft wat je klant kreeg zoals het was, en "
                "staat de correctie er apart naast."
            )
        else:
            advice = _(
                "%(number)s is uitgegeven. Een uitgegeven factuur corrigeer je meestal "
                "met een creditnota: dan blijft wat je klant kreeg zoals het was, en "
                "staat de correctie er apart naast."
            )
        return {
            **found,
            "action": "reopen_document",
            "advice": advice % {"number": document.number},
            "after": _(
                "Hij is weer een concept, met hetzelfde nummer. Pas aan wat nodig is "
                "en geef hem opnieuw uit."
            ),
        }
    if document.before_reopening is None:
        raise ToolError(str(NOTHING_TO_UNDO))
    return {
        **found,
        "action": "undo_reopen",
        "after": _(
            "Wat je sinds Toch bewerken veranderde, gaat weg. Het document staat weer "
            "zoals je klant het kreeg."
        ),
    }


def reopen_document(arguments):
    document = _reopenable(arguments)
    try:
        reopen(document)
    except ReopenError as refusal:
        raise ToolError(str(refusal)) from refusal
    return _with_path(document)


def undo_reopen_tool(arguments):
    document = _reopenable(arguments)
    if document.status != "draft":
        raise ToolError(str(NOTHING_TO_UNDO))
    try:
        undo_reopen(document)
    except ReopenError as refusal:
        raise ToolError(str(refusal)) from refusal
    return _with_path(document)
