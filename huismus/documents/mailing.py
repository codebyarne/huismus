# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mailing an issued invoice or credit note, or a sent quote (SPEC.md M10).

Mailing reads the document and never writes it: no status, number,
snapshot or total changes (invariants 1 and 4). What was sent, or tried,
goes into EmailLog.
"""

import hashlib

from django.core import mail
from django.utils import translation
from django.utils.formats import date_format

from huismus.business import smtp
from huismus.business.models import Settings
from huismus.business.terms import Terms, current
from huismus.core.templatetags.money import money
from huismus.devices import identity as device_identity

from . import mail_texts, ubl
from .in_transit import being_mailed
from .models import EmailLog
from .payment_link import payment_link_for
from .pdf import render_pdf
from .quote_acceptance import offers_accept_link, with_accept_line
from .reminders import sent_reminders

# The statuses with a PDF made from the snapshots (views.PDF_STATUSES).
MAILABLE_STATUSES = {
    "invoice": ["issued"],
    "credit_note": ["issued"],
    "quote": ["sent", "accepted", "declined", "expired"],
}


def default_recipients(document) -> str:
    """The contact's current address: where the customer gets mail now,
    which is not part of the document; for a quote the contact's address
    for quotes, if it has one. Without a contact, the address on the
    document."""
    contact = document.contact
    if contact is not None and document.kind == "quote" and contact.quote_email:
        return contact.quote_email
    if contact is not None and contact.email:
        return contact.email
    return (document.contact_snapshot or {}).get("email", "")


def long_date(value) -> str:
    """A date in words, as a mail or a message says it: "3 december 2026"."""
    return date_format(value, "j F Y")


def default_message(document, *, reminder=False) -> tuple[str, str]:
    """Subject and body to start from: the mail text from the settings for
    this kind and language, or the standard text (documents.mail_texts),
    filled in from the document. With reminder, the text of a payment
    reminder for the invoice: the first, or after that the follow-up text."""
    customer = document.contact_snapshot or {}
    values = {
        "nummer": document.number,
        "bedrijf": (document.business_snapshot or {}).get("business_name", ""),
        "bedrag": money(document.total_cents),
        "naam": customer.get("first_name") or customer.get("display_name", ""),
    }
    kind = document.kind
    values["betaallink"] = payment_link_for(document)
    if reminder:
        # The first reminder has its own text, every next one another (#376),
        # counted when the form opens: the user sends what the form shows,
        # so a second tab or a retry after a failure changes nothing sent.
        kind = "next_reminder" if sent_reminders(document).count else "reminder"
        values["openstaand"] = money(document.outstanding_cents)
        # A link of this invoice itself likely asks for its whole amount:
        # once part is paid or credited, it would ask too much (PO,
        # 2026-11-29). The standard link from the settings stays.
        if document.payment_link and document.outstanding_cents != document.total_cents:
            values["betaallink"] = ""
    with translation.override(document.language):
        if document.due_date:
            values["vervaldatum"] = long_date(document.due_date)
        if document.expiry_date:
            values["geldig_tot"] = long_date(document.expiry_date)
    business = Settings.load()
    language = document.language if document.language in mail_texts.LANGUAGES else "nl"
    subject, body = (
        getattr(business, mail_texts.field_name(kind, part, language))
        or mail_texts.standard_text(kind, part, language)
        for part in ("subject", "body")
    )
    return mail_texts.fill(subject, values), mail_texts.fill(body, values)


def attachment(document) -> tuple[str, bytes]:
    """The PDF to send, named after the number: the imported original while
    it is still the document (Document.primary_original_pdf), otherwise the
    PDF from the snapshots."""
    original = document.primary_original_pdf()
    if original is not None:
        with original.file.open("rb") as pdf:
            content = pdf.read()
    else:
        content = render_pdf(document)
    return f"{document.number}.pdf", content


def offers_e_invoice(document, *, reminder=False) -> bool:
    """Whether the mail can carry the e-invoice (documents.ubl, #169): an
    issued invoice or credit note that has one. Never a reminder: the
    customer's package would get the invoice twice."""
    return not reminder and ubl.applies(document) and ubl.problem(document) is None


def e_invoice_attachment(document, pdf: tuple[str, bytes]) -> tuple[str, bytes]:
    """The e-invoice to send or download, with `pdf` (attachment()) in it."""
    return ubl.filename(document), ubl.render_ubl(document, pdf=pdf)


def offered_terms(document, *, reminder=False) -> Terms | None:
    """The terms and conditions the mail can carry (SPEC.md M55): those in the
    settings, for a quote. A linked device only offers them when the PDF
    is in its copy: it never promises an attachment it can't name for sure."""
    if reminder or document.kind != "quote":
        return None
    terms = current()
    if terms and device_identity.is_viewer() and terms.path is None:
        return None
    return terms


def send_document(
    document,
    *,
    to: list[str],
    subject: str,
    body: str,
    bcc_self: bool,
    reminder=False,
    e_invoice=False,
    terms: Terms | None = None,
    accept_link=False,
    onderweg_id=None,
):
    """Mail the document and log the attempt, as a payment reminder if
    reminder is set; with e_invoice also its e-invoice, when it has one
    (offers_e_invoice()); with terms also that PDF, only for a quote: when
    it is gone, nothing is sent; with accept_link also the line to accept a
    quote by mail (quote_acceptance), while it can be accepted. Returns the
    EmailLog; a failure is in its `error`, not raised. onderweg_id: mailed on
    a viewer, the id of the item it becomes (issue #74, step 5c)."""
    business = Settings.load()
    sender = smtp.sender(business)
    bcc = [sender] if bcc_self else []
    name, content = f"{document.number}.pdf", b""
    xml_name, xml = "", b""
    if document.kind != "quote" or reminder:
        terms = None
    html = ""
    if accept_link and offers_accept_link(document, reminder=reminder):
        body, html = with_accept_line(document, body, sender)
    # From here until the log is written the document can't be deleted.
    with being_mailed(document):
        error = ""
        # Reading the PDF is inside the try too: an original missing from data/
        # (an OSError, like every send error) is logged, not an error page.
        try:
            name, content = attachment(document)
            message = mail.EmailMultiAlternatives(
                subject=subject,
                body=body,
                from_email=sender,
                to=to,
                bcc=bcc,
                connection=smtp.connection(business),
            )
            if html:
                message.attach_alternative(html, "text/html")
            message.attach(name, content, "application/pdf")
            # The form only has the tick when there is an e-invoice; asking
            # again keeps a reminder or a stale form from sending one.
            if e_invoice and offers_e_invoice(document, reminder=reminder):
                xml_name, xml = e_invoice_attachment(document, (name, content))
                message.attach(xml_name, xml, "application/xml")
            if terms:
                message.attach(terms.name, terms.read(), "application/pdf")
            message.send()
        except smtp.SEND_ERRORS as exc:
            error = smtp.describe_error(exc)
        return EmailLog.objects.create(
            document=document,
            to=", ".join(to),
            bcc=", ".join(bcc),
            subject=subject,
            body=body,
            attachment_name=name,
            attachment_sha256=hashlib.sha256(content).hexdigest() if content else "",
            succeeded=not error,
            error=error,
            reminder=reminder,
            e_invoice_name=xml_name,
            e_invoice_sha256=hashlib.sha256(xml).hexdigest() if xml else "",
            terms_name=terms.name if terms else "",
            terms_sha256=terms.sha256 if terms else "",
            onderweg_id=onderweg_id,
        )
