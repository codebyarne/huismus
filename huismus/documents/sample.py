# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A made-up invoice with the user's own look, for Instellingen › Huisstijl
(SPEC.md M58): the logo, letterhead and footer as they will be after Opslaan.

Nothing is saved and no number is taken, as with the preview of a draft
(documents.preview), which fills in this invoice too. The customer and the
lines are invented; the business details and texts are the user's own."""

from decimal import Decimal
from types import SimpleNamespace

from django.utils import timezone, translation
from django.utils.translation import gettext as _

from huismus.business import letterhead_pdf
from huismus.business.models import Settings

from .models import Document
from .pdf import render_html
from .preview import fill_in

# Enough lines for a second page, also with a long footer.
WEEKS = 24


def sample_pdf(
    settings: Settings, letterhead: bytes | None, *, long: bool = False, preview: bool = False
) -> bytes:
    """The invoice as a PDF. settings: as they would be saved, not
    necessarily saved; long: over two pages; preview: "VOORBEELD" on every
    page, for a PDF someone can keep."""
    from weasyprint import HTML  # not in the app for iPhone and iPad, see documents.pdf

    document = Document(kind="invoice", status="draft", language=settings.default_language)
    document.prices_include_vat = settings.default_prices_include_vat
    document.footer_text = settings.default_footer_text
    document.issue_date = timezone.localdate()
    with translation.override(document.language):
        lines = _lines(settings, long=long)
        fill_in(document, lines, settings)
        document.contact_snapshot = {
            "display_name": _("Voorbeeldklant"),
            "address_line1": _("Voorbeeldstraat 10"),
            "postal_code": "1234 AB",
            "city": _("Voorbeeldstad"),
        }
    # The logo of these settings, or none: not the saved one that a document
    # without a logo falls back on (documents.pdf.logo_of).
    logo = document.business_snapshot
    page = render_html(document, lines=lines, preview=preview, logo=logo)
    pdf = HTML(string=page).write_pdf()
    return letterhead_pdf.lay_behind(pdf, letterhead) if letterhead else pdf


def _lines(settings: Settings, *, long: bool) -> list[SimpleNamespace]:
    lines = [
        _line(settings, _("Ontwerp van een folder"), 45000),
        _line(settings, _("Overleg"), 8500, quantity=2, unit=_("uur")),
        _line(settings, _("Drukwerk"), 12500),
    ]
    if settings.vat_mixed:
        lines.append(_line(settings, _("Vrijgesteld werk"), 20000, vat_exempt=True))
    if long:
        lines += [
            _line(settings, _("Werk in week %(week)s") % {"week": week}, 8500)
            for week in range(1, WEEKS + 1)
        ]
    return lines


def _line(settings, description, cents, *, quantity=1, unit="", vat_exempt=False):
    return SimpleNamespace(
        description=description,
        quantity=Decimal(quantity),
        unit=unit,
        unit_price_cents=cents,
        tax_rate_bp=0 if settings.no_vat or vat_exempt else 2100,
        reverse_charge=False,
        vat_exempt=vat_exempt,
    )
