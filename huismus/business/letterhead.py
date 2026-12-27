# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The user's own letterhead: a PDF of one or two pages that goes behind
every new invoice, credit note and quote (SPEC.md M56).

The file is in data/briefpapier/, named after its content
(business.kept_pdfs). A document keeps the sha256 in its business snapshot,
so it points at exactly the PDF it was issued with, and that file never
changes (invariant 4). How it gets behind the pages: business.letterhead_pdf."""

import logging

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from . import kept_pdfs, letterhead_pdf
from .models import Settings

logger = logging.getLogger(__name__)

FOLDER = "briefpapier"
MAX_BYTES = 5 * 1024 * 1024


class Letterhead(kept_pdfs.KeptPdf):
    folder = FOLDER

    @property
    def has_two_pages(self) -> bool:
        path = self.path
        return path is not None and letterhead_pdf.page_count(path.read_bytes()) == 2


def current(settings: Settings | None = None) -> Letterhead | None:
    """The letterhead in the settings, also when its file is gone; None when
    there is none."""
    settings = settings or Settings.load()
    if not settings.letterhead_sha256:
        return None
    return Letterhead(settings.letterhead_name, settings.letterhead_sha256)


def of_document(document) -> Letterhead | None:
    """The letterhead the document was issued with; None when it had none.
    Only from its own snapshot: never the one in the settings now, not even
    where the logo falls back on it (documents.pdf.logo_of). A draft that
    was never issued has no snapshot: it gets the one of now, as it will
    when it is issued."""
    if document.business_snapshot is None and document.status == "draft":
        return current()
    sha256 = (document.business_snapshot or {}).get("letterhead_sha256")
    return Letterhead("", str(sha256)) if sha256 else None


def is_gone(document) -> bool:
    """The PDF of this document lacks the letterhead it was issued with,
    because that file is no longer in data/. Also of one reopened with "Toch
    bewerken"; not of a draft that was never issued, nor when the original
    PDF is still the document: that one is as it was."""
    if document.business_snapshot is None:
        return False
    letterhead = of_document(document)
    if letterhead is None or letterhead.path is not None:
        return False
    return document.primary_original_pdf() is None


def behind(document, pdf: bytes) -> bytes:
    """The document's PDF with its letterhead behind it. Without one, or
    when its file is gone (is_gone says so on the
    screen), the PDF as it is."""
    letterhead = of_document(document)
    path = letterhead.path if letterhead else None
    return letterhead_pdf.lay_behind(pdf, path.read_bytes()) if path else pdf


def file_name(path: str) -> str:
    """What the browser calls the file at this address under data/ when the
    user saves it: their own name for the letterhead of now. "" for any
    other file."""
    letterhead = current()
    if letterhead and path == kept_pdfs.relative_path(FOLDER, letterhead.sha256):
        return letterhead.name
    return ""


def validate(uploaded) -> None:
    """Refuses what can't go behind an invoice, when it is chosen instead of
    at the first invoice: it is laid behind an empty page here."""
    kept_pdfs.validate(uploaded, MAX_BYTES)
    content = uploaded.read()
    uploaded.seek(0)
    try:
        letterhead_pdf.lay_behind(letterhead_pdf.empty_page(), content)
    except letterhead_pdf.NotA4Error:
        raise ValidationError(
            _("Je briefpapier moet A4 staand zijn. Kies een andere pdf.")
        ) from None
    except letterhead_pdf.TooManyPagesError:
        raise ValidationError(
            _("Je briefpapier heeft meer dan twee pagina's. Kies een pdf met één of twee pagina's.")
        ) from None
    except letterhead_pdf.UnusableError:
        # With its traceback, in case it is Huismus and not the PDF.
        logger.warning("Letterhead refused: the PDF can't be used", exc_info=True)
        raise ValidationError(
            _("Huismus kan deze pdf niet gebruiken. Sla hem opnieuw op als pdf, zonder wachtwoord.")
        ) from None


def store(name: str, content: bytes) -> Letterhead:
    """Keep the PDF in data/, once per content."""
    return Letterhead(*kept_pdfs.store(FOLDER, name, content))


def discard(old: Letterhead) -> None:
    """Drop the file of a letterhead that was replaced or removed, unless a
    document was issued with it. With another device linked it stays too:
    an invoice made on the road may still be on its way here."""
    from huismus.devices.models import MAIN_LETTER, Device
    from huismus.documents.models import Document

    if Document.objects.filter(business_snapshot__letterhead_sha256=old.sha256).exists():
        return
    if Device.objects.exclude(letter=MAIN_LETTER).filter(unlinked_at=None).exists():
        return
    if old.path is not None:
        old.path.unlink()
