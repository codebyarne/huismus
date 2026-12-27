# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Quotes and invoices on the road (issue #74, step 5c;
docs/plannen/74-synchroniseren.md, "Stap 5", 5c; product-owner agent
2026-12-01 and 2026-12-03).

On a viewer: a draft made there (Document.onderweg_id) is issued, or sent
as a quote, through the ordinary issue() and send_quote(), in this
device's own series ("B-2026-003"). Only here may a viewer give a number
(sync.issuing_on_the_road); never for a draft of the main device. In the
same transaction its PDF is made and kept as the document's own (the PDF
the customer gets, also when mailed later), and the item is written.

On the main device: "uitgebracht is overnemen". The document comes in as
it was: its number, snapshots and lines; its totals again through the one
totals function (hard rule 4) and compared to the cent; its VAT per rate
as issue() stores it; its PDF as the original. Another KOR choice here
doesn't stop it: the snapshot says what it was. It waits only for its
customer of the road (who waits himself), for a newer Huismus, or when it
can't be taken in without changing it (NUMBER_TAKEN, AMOUNTS). A mail of
the road becomes an EmailLog on its document, after the document.
"""

import hashlib
import logging
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.business.models import Settings
from huismus.business.terms import Terms
from huismus.core import abilities
from huismus.core.models import Attachment
from huismus.documents.models import Document, DocumentLine, EmailLog, NumberSequence
from huismus.documents.numbering import ensure_sequence_row, uses_customer_number
from huismus.documents.totals import compute_totals
from huismus.documents.vat_snapshot import store_vat_rows
from huismus.expenses.models import Project

from . import identity, items, road_forms
from .models import RoadItem

logger = logging.getLogger("huismus.devices")

# Why a document of the road can't be issued on the viewer (design O06).
CUSTOMER_OF_THE_ROAD, NO_CUSTOMER_NUMBER = "customer_of_the_road", "no_customer_number"
# A phone that began has no main device, so no series yet (step 6e).
NO_MAIN_DEVICE = "no_main_device"
# Why an item waits on the main device (devices.intake.reason_sentence).
NUMBER_TAKEN, AMOUNTS, DOCUMENT_WAITING = "number_taken", "amounts", "document_waiting"
BROKEN = "broken"
STATUS = {items.INVOICE: "issued", items.QUOTE: "sent"}


class RoadError(Exception):
    """Issuing or sending on the road can't happen: a user-facing refusal."""


class Wait(Exception):
    """The item waits on the main device: (reason, detail)."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


# -- On a viewer -----------------------------------------------------------------------


def own_drafts():
    """The drafts this viewer made itself: never one with a number, nor one
    reopened. A document of the road the main device took over and reopened
    ("Toch bewerken") comes back in a copy as a draft with its onderweg_id,
    but it is the main device's (review of step 5c)."""
    return Document.objects.filter(
        onderweg_id__isnull=False, status="draft", number="", reopened_at__isnull=True
    )


def is_own_draft(document) -> bool:
    return (
        document.onderweg_id is not None
        and document.status == "draft"
        and not document.number
        and document.reopened_at is None
    )


def is_of_the_road(document) -> bool:
    """A draft made on this viewer, to issue or send here."""
    return identity.is_viewer() and is_own_draft(document)


def why_not(document, contact=None) -> str | None:
    """Why this draft can't be issued here, or None. With {customer} in the
    number format the customer needs his number, which only the main
    device gives (design O06; product-owner agent 2026-12-03, 6)."""
    if identity.has_begun():
        # A phone without a main device has no series yet (step 6e).
        return NO_MAIN_DEVICE
    settings = Settings.load()
    template = (
        settings.quote_number_format if document.kind == "quote" else settings.invoice_number_format
    )
    contact = contact if contact is not None else document.contact
    if contact is None or not uses_customer_number(template) or contact.customer_number:
        return None
    return CUSTOMER_OF_THE_ROAD if contact.onderweg_id else NO_CUSTOMER_NUMBER


def why_not_sentence(document, contact=None) -> str:
    reason = why_not(document, contact)
    quote = document.kind == "quote"
    if reason == NO_MAIN_DEVICE:
        if quote:
            return _("Verzenden kan zodra je computer je hoofdapparaat is.")
        return _("Uitgeven kan zodra je computer je hoofdapparaat is.")
    if reason == CUSTOMER_OF_THE_ROAD:
        if quote:
            return _(
                "Deze klant krijgt zijn klantnummer op je hoofdapparaat. Verzend de offerte als je"
                " hoofdapparaat hem heeft overgenomen."
            )
        return _(
            "Deze klant krijgt zijn klantnummer op je hoofdapparaat. Geef de factuur uit als je"
            " hoofdapparaat hem heeft overgenomen."
        )
    if reason == NO_CUSTOMER_NUMBER:
        if quote:
            return _(
                "Deze klant heeft nog geen klantnummer. Geef hem er een op je hoofdapparaat, bij"
                " Klant wijzigen. Daarna kun je hier verzenden."
            )
        return _(
            "Deze klant heeft nog geen klantnummer. Geef hem er een op je hoofdapparaat, bij"
            " Klant wijzigen. Daarna kun je hier uitgeven."
        )
    return ""


def is_offline() -> bool:
    """This viewer's last round couldn't reach the cloud (design O01b, O03).
    False when devices.json can't be read: then nothing says offline."""
    from . import state as device_state

    try:
        return device_state.load().offline
    except device_state.DeviceStateError:
        return False


def editor_context(document, contact) -> dict:
    """What the editor shows on a viewer (step 5c): read-only for a draft of
    the main device; for one made here, "Alleen op dit apparaat", the
    issue dialog with this device's series (O02), why Uitgeven is off
    (O06), and a customer the main device no longer has. Nothing on the
    main device."""
    from . import drafts

    if not identity.is_viewer():
        return {"read_only": False, "on_the_road": False}
    own = document.pk is None or is_own_draft(document)
    if not own:
        return {"read_only": True, "on_the_road": False}
    offline = is_offline()
    return {
        "read_only": False,
        "on_the_road": True,
        "road_letter": identity.this_device_letter(),
        "road_why_not": why_not_sentence(document, contact),
        "road_customer_gone": drafts.customer_gone(document),
        "road_offline": offline,
    }


def without_files_state(document) -> dict | None:
    """What a viewer without PDFs shows at Pdf and Mailen (step 6b,
    design ronde-74-ipad, P02 to P08): the PDF from the copy (or the
    original), a mail asked of the main device, and the last mail when it
    failed there. None where this installation makes its own files."""
    if abilities.makes_pdf() or not identity.is_viewer():
        return None
    from . import copy_pdfs, outbox

    last = document.emails.filter(reminder=False).order_by("-sent_at", "-pk").first()
    return {
        "pdf_here": document.attachments.filter(kind="original_pdf").exists()
        or copy_pdfs.find(document) is not None,
        "mail_asked": outbox.mail_asked(document),
        "mail_failed": last if last is not None and not last.succeeded else None,
    }


def _render(document) -> bytes:
    from huismus.documents.pdf import render_pdf

    return render_pdf(document)


def issue_on_the_road(document, *, pdf=_render) -> Document:
    """Uitgeven on a viewer (design O02). IssueError from issue() as at
    home; RoadError when this draft isn't this device's to issue."""
    from huismus.documents.issuing import issue

    return _on_the_road(document, issue, pdf)


def send_on_the_road(document, *, pdf=_render) -> Document:
    """Verzenden of a quote on a viewer. QuoteError from send_quote()."""
    from huismus.documents.quoting import send_quote

    return _on_the_road(document, send_quote, pdf)


def _on_the_road(document, act, pdf) -> Document:
    from . import outbox, sync

    if not is_of_the_road(document):
        raise RoadError(_("Uitgeven doe je op je hoofdapparaat."))
    if why_not(document):
        raise RoadError(why_not_sentence(document))
    # One cut off before: its item goes or counts first (outbox.settle).
    outbox.settle()
    outbox.raise_sequences()
    written = None
    try:
        with transaction.atomic():
            with sync.issuing_on_the_road():
                act(document)
            made = None
            if abilities.makes_pdf():
                content = pdf(document)
                made = (f"{document.number}.pdf", content)
                Attachment.objects.create(
                    document=document,
                    file=ContentFile(content, name=made[0]),
                    kind="original_pdf",
                    sha256=hashlib.sha256(content).hexdigest(),
                )
            # Without one (the app for iPhone and iPad, step 6b) the main
            # device makes it from the snapshots, and puts it in the copy.
            # Pending until the number is committed: never sent, never
            # counted before (hard rule 3: no gap, never twice).
            written = outbox.add_document(document, made, _sequence(document))
    except Exception:
        if written is not None:
            written.unlink(missing_ok=True)
        raise
    # Committed: the item may go, and the series counts it (also when a
    # copy comes in without it). Cut off right here, outbox.settle() does
    # this the next time.
    outbox.finalize(written)
    return document


def mail_on_the_road(send) -> EmailLog:
    """Mailen on a viewer (design K09, O03): send(onderweg_id) mails as at
    home (documents.mailing.send_document) and logs the attempt with the id
    of its item, which goes to the main device's administration: gelukt or
    not, as a mail sent there would be."""
    from . import outbox

    log = send(uuid.uuid4())
    outbox.add_mail(log)
    return log


def _sequence(document) -> dict:
    """The sequence the number came from, and how far it is now."""
    settings = Settings.load()
    kind = "quote" if document.kind == "quote" else "invoice"
    year = document.issue_date.year if settings.number_reset_yearly else None
    value = NumberSequence.objects.get(series=identity.this_series(), kind=kind, year=year)
    return {"kind": kind, "year": year, "value": value.last_value}


def raise_sequence(series: str, sequence) -> None:
    """The series' counter at least at `sequence` (kind, year, value): never
    a number of it twice. Changes nothing for anything else."""
    kind, year, value = (
        (sequence.get("kind"), sequence.get("year"), sequence.get("value"))
        if isinstance(sequence, dict)
        else (None, None, None)
    )
    if (
        kind not in ("invoice", "quote")
        or type(value) is not int
        or value < 1
        or (year is not None and type(year) is not int)
    ):
        # Only from an item that isn't Huismus's own: nothing to count.
        logger.warning("Reeksteller van %s niet te lezen: %r", series, sequence)
        return
    ensure_sequence_row(kind, year, series=series)
    NumberSequence.objects.filter(series=series, kind=kind, year=year, last_value__lt=value).update(
        last_value=value
    )


# -- On the main device ----------------------------------------------------------------


def reason_sentence(reason: str, detail: str) -> str | None:
    """The sentences of step 5c for O08, or None for another reason."""
    feedback = _("Huismus past een uitgegeven document niet aan. Meld het met de knop Feedback.")
    if reason == NUMBER_TAKEN:
        return (
            _("Nummer %(number)s staat hier al bij een ander document.") % {"number": detail}
            + " "
            + feedback
        )
    if reason == AMOUNTS:
        return _("De bedragen kloppen niet met de regels.") + " " + feedback
    if reason == BROKEN:
        return f"{detail} {feedback}".strip()
    if reason == DOCUMENT_WAITING:
        return _("%(name)s is nog niet overgenomen. De mail volgt vanzelf zodra dat gebeurt.") % {
            "name": detail
        }
    return None


def make(item: dict, files: list[tuple[str, bytes]], *, pk: int | None = None):
    """What an invoice, quote or mail item becomes here. Wait with the
    reason; road_forms.Defer when what it needs isn't read yet. Inside the
    caller's transaction: a Wait leaves nothing behind. pk: on a viewer
    putting its own document back (devices.outbox), the id it had."""
    if item.get("kind") == items.MAIL:
        return _make_mail(item)
    if item.get("kind") == items.MAIL_REQUEST:
        # Sent, never made: intake._take_in_mail_request.
        raise ValueError("een mailopdracht gaat via intake")
    if item.get("kind") == items.DRAFT:
        return _make_draft(item)
    return _make_document(item, files, pk=pk)


def _make_draft(item: dict) -> Document:
    """A draft of a phone that began (step 6e): a draft of this device's
    own now, to finish and issue here in the main series. Not "of the
    road" (no onderweg_id): the phone reads it as any draft of home."""
    fields = items.body(item)
    contact = _customer(fields) if isinstance(fields.get("customer"), dict) else None
    document = Document(
        kind="quote" if fields.get("document_kind") == "quote" else "invoice",
        status="draft",
        contact=contact,
        **{name: _date(fields.get(name)) for name in items.DOCUMENT_DATES},
    )
    for name in items.DRAFT_FIELDS:
        value = fields.get(name)
        if name == "prices_include_vat":
            document.prices_include_vat = value is True
        elif isinstance(value, str):
            setattr(document, name, value)
    try:
        document.full_clean(exclude=["contact", "related_document", "status"])
    except ValidationError as error:
        raise Wait(BROKEN, " ".join(error.messages)) from None
    document.save()
    raw = fields.get("lines")
    lines = _make_lines(document, raw) if raw else []
    totals = compute_totals(lines, prices_include_vat=document.prices_include_vat)
    for line, cents in zip(lines, totals.line_totals_cents, strict=True):
        line.line_total_cents = cents
        line.save()
    document.subtotal_cents = totals.subtotal_cents
    document.tax_cents = totals.tax_cents
    document.total_cents = totals.total_cents
    document.save()
    return document


def _date(value):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise Wait(BROKEN, _("Een datum klopt niet: %(value)s.") % {"value": value}) from None


def _cents(value) -> int:
    if type(value) is not int:
        raise Wait(AMOUNTS)
    return value


def _customer(fields: dict):
    ref = fields.get("customer") if isinstance(fields.get("customer"), dict) else {}
    contact, wait = road_forms.customer(ref)
    if wait and wait[0] == road_forms.CUSTOMER_WAITING:
        raise Wait(*wait)
    # Gone here (never deleted, but say a backup is older): issued is issued,
    # its snapshot holds the customer.
    return contact


def _make_document(item: dict, files, *, pk: int | None = None) -> Document:
    kind, fields = item["kind"], items.body(item)
    contact = _customer(fields)
    number = str(fields.get("number") or "")[:50]
    if not number or fields.get("status") != STATUS[kind]:
        raise Wait(BROKEN, _("Het document heeft geen nummer."))
    kinds = ["quote"] if kind == items.QUOTE else ["invoice", "credit_note"]
    if Document.objects.filter(kind__in=kinds, number=number).exists():
        raise Wait(NUMBER_TAKEN, number)
    document = Document(
        pk=pk,
        kind="quote" if kind == items.QUOTE else "invoice",
        status="draft",
        contact=contact,
        onderweg_id=item["id"],
        **{name: _date(fields.get(name)) for name in items.DOCUMENT_DATES},
    )
    # The totals come from compute_totals below; the snapshots are JSON, the
    # flag a bool; every other field of DOCUMENT_FIELDS is text.
    for name in items.DOCUMENT_FIELDS:
        if name in ("subtotal_cents", "tax_cents", "total_cents"):
            continue
        value = fields.get(name)
        if name in ("contact_snapshot", "business_snapshot"):
            setattr(document, name, value if isinstance(value, dict) else None)
        elif name == "prices_include_vat":
            document.prices_include_vat = value is True
        elif value is not None:
            setattr(document, name, str(value))
    try:
        document.full_clean(exclude=["contact", "related_document", "status"])
    except ValidationError as error:
        raise Wait(BROKEN, " ".join(error.messages)) from None
    # First as a draft: its lines can only be added to a draft (the triggers
    # of hard rule 2); issued in the second save below, as issue() does.
    document.save()
    lines = _make_lines(document, fields.get("lines"))
    totals = compute_totals(lines, prices_include_vat=document.prices_include_vat)
    stored = [_cents(line.get("line_total_cents")) for line in fields["lines"]]
    if (
        list(totals.line_totals_cents) != stored
        or totals.subtotal_cents != _cents(fields.get("subtotal_cents"))
        or totals.tax_cents != _cents(fields.get("tax_cents"))
        or totals.total_cents != _cents(fields.get("total_cents"))
    ):
        raise Wait(AMOUNTS)
    for line, cents in zip(lines, totals.line_totals_cents, strict=True):
        line.line_total_cents = cents
        line.save()
    if document.kind == "invoice":
        store_vat_rows(
            document,
            lines,
            subtotal_cents=totals.subtotal_cents,
            tax_cents=totals.tax_cents,
            prices_include_vat=document.prices_include_vat,
        )
    document.subtotal_cents = totals.subtotal_cents
    document.tax_cents = totals.tax_cents
    document.total_cents = totals.total_cents
    document.status = STATUS[kind]
    document.save()
    # The item's one file is its PDF (items.document_item). Without one that
    # is a PDF, Pdf and Mailen make it from the snapshots, as for any
    # document here: issued is issued, it doesn't wait for that.
    for _name, content in files[:1]:
        if content.startswith(b"%PDF"):
            Attachment.objects.create(
                document=document,
                file=ContentFile(content, name=f"{number}.pdf"),
                kind="original_pdf",
                sha256=hashlib.sha256(content).hexdigest(),
            )
    raise_sequence(item["letter"], fields.get("sequence"))
    return document


def _make_lines(document, raw) -> list[DocumentLine]:
    if not isinstance(raw, list) or not raw:
        raise Wait(AMOUNTS)
    lines = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise Wait(AMOUNTS)
        quantity = entry.get("quantity")
        try:
            quantity = None if quantity is None else Decimal(str(quantity))
        except InvalidOperation:
            raise Wait(AMOUNTS) from None
        rate = entry.get("tax_rate_bp")
        if type(rate) is not int or rate < 0:
            raise Wait(AMOUNTS)
        line = DocumentLine(
            document=document,
            position=entry.get("position") if type(entry.get("position")) is int else index,
            description=str(entry.get("description") or ""),
            quantity=quantity,
            unit=str(entry.get("unit") or "")[:20],
            unit_price_cents=_cents(entry.get("unit_price_cents")),
            tax_rate_bp=rate,
            reverse_charge=entry.get("reverse_charge") is True,
            vat_exempt=entry.get("vat_exempt") is True,
            # By name (#550); one this Huismus doesn't have, or an app from
            # before it that sends none: the line has no project.
            project=Project.named(str(entry.get("project") or "")),
        )
        line.save()
        lines.append(line)
    return lines


def _make_mail(item: dict) -> EmailLog:
    fields = items.body(item)
    ref = fields.get("document") if isinstance(fields.get("document"), dict) else {}
    name = str(ref.get("name", ""))[:100]
    document = _document(ref, name)
    try:
        sent_at = datetime.fromisoformat(str(fields.get("sent_at")))
    except ValueError:
        sent_at = timezone.now()
    if timezone.is_naive(sent_at):
        sent_at = timezone.make_aware(sent_at)
    values = {
        key: str(fields.get(key) or "") for key in items.MAIL_FIELDS if key not in ("succeeded",)
    }
    values["subject"] = values["subject"][:300]
    values["attachment_name"] = values["attachment_name"][:200]
    values["attachment_sha256"] = values["attachment_sha256"][:64]
    values["e_invoice_name"] = values["e_invoice_name"][:200]
    values["e_invoice_sha256"] = values["e_invoice_sha256"][:64]
    values["terms_name"] = _file_name(values["terms_name"])
    values["terms_sha256"] = values["terms_sha256"][:64]
    return EmailLog.objects.create(
        document=document,
        sent_at=sent_at,
        succeeded=fields.get("succeeded") is True,
        onderweg_id=item["id"],
        **values,
    )


def mail_request(item: dict):
    """A viewer that makes no files asked for a mail (step 6b): what to
    mail, as send(): Wait or road_forms.Defer before anything is sent.
    intake takes the item in first and sends after (send_document): at
    most one mail per item, also when two rounds read it at once."""
    from huismus.documents.mailing import MAILABLE_STATUSES

    fields = items.body(item)
    ref = fields.get("document") if isinstance(fields.get("document"), dict) else {}
    name = str(ref.get("name", ""))[:100]
    document = _document(ref, name)
    if document.status not in MAILABLE_STATUSES.get(document.kind, ()):
        raise Wait(BROKEN, _("%(name)s kan niet gemaild worden.") % {"name": name})
    to = fields.get("to")
    if not isinstance(to, list) or not to or len(to) > 50:
        raise Wait(BROKEN, _("Het mailadres klopt niet."))
    try:
        for address in to:
            validate_email(str(address))
    except ValidationError:
        raise Wait(BROKEN, _("Het mailadres klopt niet.")) from None
    return document, dict(
        to=[str(address) for address in to],
        subject=str(fields.get("subject") or "")[:300],
        body=str(fields.get("body") or ""),
        bcc_self=fields.get("bcc_self") is True,
        e_invoice=fields.get("e_invoice") is True,
        terms=_terms(fields.get("terms")),
        # Missing in the request of an older app: no line it never showed.
        accept_link=fields.get("accept_link") is True,
        onderweg_id=uuid.UUID(item["id"]),
    )


def _file_name(name: str) -> str:
    """A file name of another device, that will be in a header of a mail or
    a download. Django does this for the name of an upload."""
    return "".join(char for char in name if char.isprintable())[:200]


def _terms(asked) -> Terms | None:
    """The terms and conditions a mail request names. Their sha256 becomes a
    path only when it is one (business.terms.Terms.path)."""
    if not isinstance(asked, dict):
        return None
    return Terms(_file_name(str(asked.get("name") or "")), str(asked.get("sha256") or "")[:64])


def _document(ref: dict, name: str) -> Document:
    """The document a mail item names; Defer while its item isn't read."""
    if "item" in ref:
        item_id = road_forms.uuid_or_none(ref["item"])
        found = item_id and Document.objects.filter(onderweg_id=item_id).first()
        if found:
            return found
        row = item_id and RoadItem.objects.filter(item_id=item_id).first()
        if not row:
            raise road_forms.Defer
        raise Wait(DOCUMENT_WAITING, name)
    found = Document.objects.filter(pk=road_forms.int_or_none(ref.get("id"))).first()
    if found is None:
        raise Wait(BROKEN, _("%(name)s bestaat hier niet meer.") % {"name": name})
    return found


def document_ready(row: RoadItem) -> bool:
    """A mail that waited for its document: is it in now?"""
    ref = items.body(row.data).get("document") or {}
    item_id = road_forms.uuid_or_none(ref.get("item"))
    return bool(item_id) and Document.objects.filter(onderweg_id=item_id).exists()
