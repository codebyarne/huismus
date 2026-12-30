# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""PDF rendering (SPEC.md section 8), for documents that have their
snapshots: issued invoices and credit notes, and quotes once sent. A draft
has no number/totals/snapshots yet.

Renders entirely from the document's own fields and its business/contact/
KOR-text snapshots (invariant 4), never from live Settings or Contact
data (except the logo, see logo_of() and SPEC.md invariant 4). The logo is
embedded in business_snapshot as a data: URI; the only file read is the
letterhead that the snapshot names by its sha256 (business.letterhead).
"""

from django.template.loader import render_to_string
from django.utils import translation

from huismus.business import letterhead
from huismus.business.models import Settings

from .payment_link import epc_payload, payment_link_for, qr_code
from .snapshots import business_snapshot
from .totals import tax_rows


def logo_of(document) -> dict:
    """The snapshot's logo, or the current one if the snapshot has none.

    Documents imported (or sent) before a logo was set have no logo in
    their snapshot. The logo is branding, not content: it is the only live
    value the PDF reads, and only to fill that gap. Everything else stays
    snapshot-only (invariant 5)."""
    snapshot = document.business_snapshot or {}
    if snapshot.get("logo_base64"):
        return snapshot
    return business_snapshot(Settings.load())


def render_pdf(document, *, lines=None, preview: bool = False) -> bytes:
    """In the document's own language (SPEC.md section 8), whatever the
    language of the request that asks for it.

    `lines` and `preview` are for documents.preview only: the lines of a
    document that is not saved, and a "VOORBEELD" mark on every page. A
    saved document renders its own lines."""
    # Imported here: the app for iPhone and iPad has no WeasyPrint and never
    # gets here (core.abilities; issue #74, step 6b).
    from weasyprint import HTML

    page = render_html(document, lines=lines, preview=preview)
    return letterhead.behind(document, HTML(string=page).write_pdf())


def render_html(document, *, lines=None, preview: bool = False, logo: dict | None = None) -> str:
    """The page the PDF is made of. On its own only where no PDF can be
    made: the preview of a draft in the app for iPhone and iPad (issue
    #74, step 6b, design P09). `logo` is for documents.sample only: the
    snapshot whose logo it gets, instead of logo_of()."""
    if lines is None:
        lines = list(document.lines.all())
    context = {
        "document": document,
        "lines": lines,
        "logo": logo if logo is not None else logo_of(document),
        "preview": preview,
        # "21% btw € 47,57" under the subtotal, one per rate (documents.totals).
        "tax_per_rate": tax_rows(document, lines),
    }
    # Under the totals one QR code (#375): your own payment link, or else
    # the code with your IBAN and the amount (EPC). Never both.
    link = payment_link_for(document)
    if link:
        context["payment_link"] = link
        context["payment_qr"] = qr_code(link)
    elif epc := epc_payload(document):
        context["payment_qr"] = qr_code(epc)
    with translation.override(document.language):
        return render_to_string("pdf/invoice.html", context)
