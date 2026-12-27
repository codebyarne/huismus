# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools that issue, send or delete: what the assistant's app asks the
user to confirm first."""

from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.business import smtp
from huismus.business.kor_limit import kor_limit_crossed_by
from huismus.business.models import Settings
from huismus.documents.drafts import (
    peek_number_for,
)
from huismus.documents.issuing import IssueError, issue
from huismus.documents.listing import contact_name
from huismus.documents.mailing import (
    MAILABLE_STATUSES,
    default_message,
    default_recipients,
    offered_terms,
    send_document,
)
from huismus.documents.models import Document
from huismus.documents.quote_acceptance import offers_accept_link, plain_line
from huismus.documents.quoting import (
    QuoteError,
    send_quote,
)
from huismus.documents.totals import compute_totals

from .base import ToolError, document_detail, document_from, euros_text, iso_date


def _kor_line(document, subtotal_cents) -> str | None:
    """The issue dialog's KOR-limit line (huismus/templates/documents/
    _issue_summary.html), with the same texts."""
    if document.kind != "invoice":
        return None
    issue_date = document.issue_date or timezone.localdate()
    crossed = kor_limit_crossed_by(issue_date.year, subtotal_cents)
    if crossed is None:
        return None
    values = {
        "revenue": euros_text(crossed.revenue_cents),
        "limit": euros_text(crossed.limit_cents),
        "percent": crossed.percent,
    }
    if crossed.level == "over":
        return (
            _("Met deze factuur kom je op %(revenue)s, boven je KOR-grens van %(limit)s.") % values
        )
    return (
        _("Met deze factuur kom je op %(revenue)s: %(percent)s%% van je KOR-grens van %(limit)s.")
        % values
    )


def preview_issue(arguments):
    document = document_from(arguments, status="draft")
    settings = Settings.load()
    # As issue() will compute them, like the issue dialog in the editor.
    totals = compute_totals(document.lines.all(), prices_include_vat=document.prices_include_vat)
    issue_date = document.issue_date or timezone.localdate()
    year = issue_date.year if settings.number_reset_yearly else None
    if document.kind == "quote":
        after = _(
            "Daarna kun je hem mailen of de PDF downloaden. De offerte kun je daarna nog aanpassen."
        )
        action = "send_quote"
    else:
        after = _(
            "Daarna ligt het document vast en kun je het niet meer verwijderen. "
            "Corrigeren doe je met een creditnota."
        )
        action = "issue_document"
    return {
        "action": action,
        "id": document.pk,
        "kind": document.kind,
        "customer": contact_name(document),
        "total": euros_text(totals.total_cents),
        "number": peek_number_for(document, settings, year),
        "issue_date": iso_date(issue_date),
        "after": after,
        "kor_limit": _kor_line(document, totals.subtotal_cents),
    }


def issue_document(arguments):
    document = document_from(arguments, kind__in=["invoice", "credit_note"], status="draft")
    try:
        issue(document)
    except IssueError as refusal:
        raise ToolError(str(refusal)) from refusal
    return document_detail(Document.objects.with_payment_totals().get(pk=document.pk))


def send_quote_tool(arguments):
    document = document_from(arguments, kind="quote", status="draft")
    try:
        send_quote(document)
    except QuoteError as refusal:
        raise ToolError(str(refusal)) from refusal
    return document_detail(Document.objects.with_payment_totals().get(pk=document.pk))


# What preview_mail and mail_document take besides the id (tools.catalog).
MAIL_OPTIONS = {
    "terms": {
        "type": "boolean",
        "description": (
            "Only for a quote: also send the user's terms and conditions, when they are in the "
            "settings. Default true; false leaves them out."
        ),
    },
    "accept_link": {
        "type": "boolean",
        "description": (
            "Only for a quote that can still be accepted: add a line with a link that lets the "
            "customer accept it by mail. Default true; false leaves it out."
        ),
    },
}


def _mailable(arguments) -> tuple[Document, str, str, str]:
    document = document_from(arguments)
    if document.status not in MAILABLE_STATUSES[document.kind]:
        raise ToolError(
            _(
                "Alleen een uitgegeven factuur of creditnota, of een verzonden offerte, "
                "kun je mailen."
            )
        )
    mail_ready(document)
    to = default_recipients(document)
    if not to:
        raise ToolError(_("Deze klant heeft geen e-mailadres in Huismus."))
    subject, body = default_message(document)
    return document, to, subject, body


def mail_ready(document):
    """Mailing is set up, and the customer has an address."""
    business = Settings.load()
    if smtp.password_is_missing(business):
        raise ToolError(
            _(
                "Je mailwachtwoord ontbreekt in Huismus. Vul het in bij Instellingen → Mailen. "
                "Een back-up neemt het niet mee."
            )
        )
    if not smtp.is_configured(business):
        raise ToolError(
            _("Mailen is nog niet ingesteld. Dat doe je in Huismus, onder Instellingen → Mailen.")
        )
    if not default_recipients(document):
        raise ToolError(_("Deze klant heeft geen e-mailadres in Huismus."))


def _terms_for(document, arguments):
    """The terms and conditions that go along with a quote, unless the
    assistant leaves them out (SPEC.md M55)."""
    terms = offered_terms(document) if arguments.get("terms", True) else None
    if terms and terms.path is None:
        raise ToolError(
            _(
                "Je algemene voorwaarden staan niet meer in Huismus. Zet de pdf opnieuw bij "
                "Instellingen › Mailen, of mail de offerte zonder voorwaarden."
            )
        )
    return terms


def _accept_link_for(document, arguments) -> bool:
    """The line to accept a quote by mail, unless the assistant leaves it
    out (#559)."""
    return arguments.get("accept_link", True) and offers_accept_link(document)


def preview_mail(arguments):
    document, to, subject, _body = _mailable(arguments)
    terms = _terms_for(document, arguments)
    return {
        "action": "mail_document",
        "id": document.pk,
        "number": document.number,
        "to": to,
        "subject": subject,
        "attachment": f"{document.number}.pdf",
        "terms_and_conditions": terms.name if terms else None,
        "accept_line": plain_line(document) if _accept_link_for(document, arguments) else None,
    }


def mail_document(arguments):
    document, to, subject, body = _mailable(arguments)
    terms = _terms_for(document, arguments)
    log = send_document(
        document,
        to=[to],
        subject=subject,
        body=body,
        bcc_self=False,
        terms=terms,
        accept_link=_accept_link_for(document, arguments),
    )
    if not log.succeeded:
        raise ToolError(f"{log.plain_error} {log.error}")
    return {"id": document.pk, "number": document.number, "to": to, "sent": True}
