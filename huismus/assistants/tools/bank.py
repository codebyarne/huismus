# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools for the buttons of the bank page (bank.to_do, bank.reading)."""

from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.bank import reading as bank_reading
from huismus.bank.models import BankTransaction
from huismus.bank.to_do import proposed_vat
from huismus.documents.listing import contact_name
from huismus.documents.models import Document

from .base import ToolError, document_from, euros_text, iso_date
from .documents import payment_effect
from .expenses import expense_from
from .read import bank_line_data, booked_line_data, vat_return_data


def _bank_transaction(arguments) -> BankTransaction:
    line_id = arguments.get("id")
    line = BankTransaction.objects.filter(pk=line_id).first() if isinstance(line_id, int) else None
    if line is None:
        raise ToolError(_("Deze bankregel staat niet in Huismus."))
    return line


def _chosen(line, arguments):
    """The invoice (money in) or expense (money out) the assistant chose,
    as the page's choice; None when it chose nothing."""
    if line.is_outgoing:
        if arguments.get("expense_id") is None:
            return None
        return expense_from(arguments, "expense_id")
    if arguments.get("invoice_id") is None:
        return None
    return document_from({"id": arguments["invoice_id"]}, kind="invoice", status="issued")


def _proposal(line):
    if line.state != BankTransaction.State.PROPOSED:
        return None
    return line.proposed_expense if line.is_outgoing else line.proposed_document


def _undone(payment) -> dict:
    """What undoing a bank booking does to one invoice."""
    invoice = Document.objects.with_payment_totals().get(pk=payment.document_id)
    return {
        "invoice": {"id": invoice.pk, "number": invoice.number},
        "payment_removed": euros_text(payment.amount_cents),
        "outstanding_after": euros_text(invoice.outstanding_cents + payment.amount_cents),
    }


def preview_bank_booking(arguments):
    """What confirm_bank_match, book_bank_line or undo_bank_booking will do
    with this line, decided in this order: a booked line can only be
    undone; a waiting line is booked on the invoice or expense given, or
    else on Huismus's proposal; anything else (skipped) is refused."""
    line = _bank_transaction(arguments)
    found = {"line": bank_line_data(line)}
    if line.can_undo:
        if line.is_private or line.is_vat:
            return {
                **found,
                "action": "undo_bank_booking",
                "after": _("De regel staat weer bij Te doen of Niet herkend."),
            }
        if line.is_outgoing:
            return {
                **found,
                "action": "undo_bank_booking",
                "expense_id": line.expense_id,
                "after": _(
                    "Alleen de koppeling gaat weg. De uitgave blijft staan en de "
                    "afschrijving staat weer bij Te doen."
                ),
            }
        payments = line.invoice_payments
        if len(payments) > 1:
            # One transfer for several invoices (#255): every payment goes.
            return {
                **found,
                "action": "undo_bank_booking",
                "invoices": [_undone(payment) for payment in payments],
                "after": _(
                    "De betalingen gaan van alle facturen van deze overboeking af. "
                    "De regel staat weer bij Te doen."
                ),
            }
        undone = _undone(payments[0])
        return {
            **found,
            "action": "undo_bank_booking",
            "invoice": undone["invoice"],
            "payment_removed": undone["payment_removed"],
            "outstanding_after": undone["outstanding_after"],
            "after": _("De betaling gaat van de factuur af. De regel staat weer bij Te doen."),
        }
    if not BankTransaction.objects.waiting().filter(pk=line.pk).exists():
        raise ToolError(_("Deze bankregel staat niet bij Te doen."))
    target = _chosen(line, arguments)
    action = "book_bank_line"
    if target is None:
        if vat := proposed_vat(line):
            return {**found, "action": "confirm_bank_match", **vat_return_data(vat)}
        target = _proposal(line)
        action = "confirm_bank_match"
    if target is None:
        raise ToolError(_NO_CHOICE[line.is_outgoing])
    if line.is_outgoing:
        return {
            **found,
            "action": action,
            "expense": {
                "id": target.pk,
                "date": iso_date(target.date),
                "supplier": target.supplier,
                "amount": euros_text(target.amount_cents),
            },
        }
    invoice = Document.objects.with_payment_totals().get(pk=target.pk)
    return {
        **found,
        "action": action,
        "invoice": {
            "id": invoice.pk,
            "number": invoice.number,
            "customer": contact_name(invoice),
            "outstanding_now": euros_text(invoice.outstanding_cents),
        },
        **payment_effect(invoice, line.amount_cents),
    }


# The page's own words when nothing is chosen (bank.views.book).
_NO_CHOICE = {True: gettext_lazy("Kies een uitgave."), False: gettext_lazy("Kies een factuur.")}
_ALREADY = {
    True: gettext_lazy("Deze afschrijving of uitgave is al geboekt."),
    False: gettext_lazy("Deze bijschrijving is al geboekt."),
}
_PAID_PRIVATELY = gettext_lazy(
    "Deze uitgave is privé betaald, dus niet van de zakelijke rekening. Kies een andere uitgave."
)


def _book_to(line, target) -> dict:
    """As the page's _book and _link, with the page's words for a refusal:
    a line booked already, an expense with a bank line already, or one paid
    privately. The other refusals (a line in the wrong direction, an
    invoice not issued) can't happen here: _chosen and _proposal pick by
    direction, and _chosen only takes an issued invoice."""
    try:
        if line.is_outgoing:
            bank_reading.link_expense(line, target)
        else:
            bank_reading.book(line, target)
    except bank_reading.BookingRefused as refusal:
        if refusal.reason == refusal.PAID_PRIVATELY:
            raise ToolError(str(_PAID_PRIVATELY)) from refusal
        raise ToolError(str(_ALREADY[line.is_outgoing])) from refusal
    line.refresh_from_db()
    return {**booked_line_data(line), "path": reverse("bank:statement")}


def confirm_bank_match(arguments):
    line = _bank_transaction(arguments)
    if proposed_vat(line):
        bank_reading.mark_vat(line)
        line.refresh_from_db()
        return {**booked_line_data(line), "path": reverse("bank:statement")}
    target = _proposal(line)
    if target is None:
        raise ToolError(
            _("Huismus heeft voor deze regel geen voorstel. Kies een factuur of uitgave.")
        )
    return _book_to(line, target)


def book_bank_line(arguments):
    line = _bank_transaction(arguments)
    target = _chosen(line, arguments)
    if target is None:
        raise ToolError(str(_NO_CHOICE[line.is_outgoing]))
    return _book_to(line, target)


def skip_bank_line(arguments):
    line = _bank_transaction(arguments)
    try:
        bank_reading.skip(line)
    except bank_reading.BookingRefused as refusal:
        raise ToolError(_("Deze bankregel staat niet bij Te doen.")) from refusal
    line.refresh_from_db()
    return {**bank_line_data(line), "state": str(line.get_state_display())}


def restore_bank_line(arguments):
    line = _bank_transaction(arguments)
    try:
        bank_reading.unskip(line)
    except bank_reading.BookingRefused as refusal:
        raise ToolError(_("Deze bankregel is niet overgeslagen.")) from refusal
    line.refresh_from_db()
    return {**bank_line_data(line), "state": str(line.get_state_display())}


def undo_bank_booking(arguments):
    line = _bank_transaction(arguments)
    try:
        bank_reading.undo(line)
    except bank_reading.BookingRefused as refusal:
        raise ToolError(_("Deze betaling was al teruggedraaid.")) from refusal
    line.refresh_from_db()
    return {**bank_line_data(line), "state": str(line.get_state_display())}
