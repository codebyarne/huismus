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
from .snapshots import business_snapshot, payee_name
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
    if lines is None:
        lines = list(document.lines.all())
    page = render_html(document, lines=lines, preview=preview)
    return letterhead.behind(document, pdf_of(document, page, lines))


def pdf_of(document, page: str, lines) -> bytes:
    """The PDF of render_html()'s page, with room for the whole footer."""
    # Imported here: the app for iPhone and iPad has no WeasyPrint and never
    # gets here (core.abilities; issue #74, step 6b).
    from weasyprint import CSS, HTML

    bottom = _bottom_margin_mm(document, lines)
    margin = CSS(string=f"@page {{ margin-bottom: {bottom}mm !important }}")
    return HTML(string=page).write_pdf(stylesheets=[margin])


# The room for the text at the bottom of every page (invoice.css). A footer
# of up to seven lines of 15pt fits in the usual 42 mm.
USUAL_BOTTOM_MM = 42
FOOTER_LINE_MM = 15 * 25.4 / 72
FOOTER_LINES_THAT_FIT = 7
# Above the text (padding) and below it, to the edge of the paper.
FOOTER_AROUND_MM = 2.5 + 8
# Half a page of footer at most: the lines need room too.
MOST_BOTTOM_MM = 150
MOST_FOOTER_CHARACTERS = 6000
MOST_FOOTER_BREAKS = 40


def _bottom_margin_mm(document, lines) -> float:
    """How much room the footer needs (#566). A long one ran off the paper,
    and what comes last in it went first: the KOR text. CSS can't let the
    margin of a page grow with its content, so the footer is first laid out
    on its own, on pages of one line high: the pages are its lines."""
    from weasyprint import HTML

    with translation.override(document.language):
        footer = render_to_string(
            "pdf/_page_footer.html",
            {
                "document": document,
                "business": document.business_snapshot,
                "payee_name": payee_name(document),
                "leaves_out_vat": leaves_out_vat(document, lines),
            },
        )
    # Longer than the most room there is: no need to count on (a page per
    # line, so a very long text would take minutes).
    if len(footer) > MOST_FOOTER_CHARACTERS or footer.count("<br>") > MOST_FOOTER_BREAKS:
        return MOST_BOTTOM_MM
    # The width of the page between its margins: 210 - 2 x 13 mm.
    style = (
        "@page { size: 184mm 15pt; margin: 0 } body { margin: 0; orphans: 1; widows: 1;"
        ' font: 10pt/15pt Helvetica, Arial, "Liberation Sans", sans-serif }'
    )
    lines = len(HTML(string=f"<style>{style}</style>{footer}").render().pages)
    if lines <= FOOTER_LINES_THAT_FIT:
        return USUAL_BOTTOM_MM
    return min(FOOTER_AROUND_MM + lines * FOOTER_LINE_MM, MOST_BOTTOM_MM)


def leaves_out_vat(document, lines) -> bool:
    """Whether the PDF shows only the lines and one total (#595): there is
    no VAT anywhere on the document, so it says nothing about VAT but the
    text of the exemption, right under the total
    (docs/invoice-requirements.md, the KOR). Plain 0%
    and reverse charge do need the rate and the VAT amount, and so does a
    credit note under the KOR of an invoice with VAT. Only a document whose
    snapshot says so: one issued before keeps its PDF."""
    if not (document.business_snapshot or {}).get("short_without_vat"):
        return False
    if document.tax_cents or any(line.tax_rate_bp or line.reverse_charge for line in lines):
        return False
    all_exempt = bool(lines) and all(line.vat_exempt for line in lines)
    return bool(document.kor_text_snapshot) or all_exempt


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
        "payee_name": payee_name(document),
        "logo": logo if logo is not None else logo_of(document),
        "preview": preview,
        # "21% btw € 47,57" under the subtotal, one per rate (documents.totals).
        "tax_per_rate": tax_rows(document, lines),
        "leaves_out_vat": leaves_out_vat(document, lines),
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
