# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every word in the table of lines stays within its own column (#579):
"vrijgesteld" stuck out on the right of the VAT column. Measured on the
page WeasyPrint lays out, for every word that column can hold."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from weasyprint import HTML
from weasyprint.formatting_structure import boxes

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.pdf import render_html

pytestmark = pytest.mark.django_db

# Rounding in the layout, in CSS pixels.
SLACK = 0.1


def _invoice(language: str, cents: int, quantity: str, include_vat: bool, **line) -> Document:
    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Amsterdam"
    settings.iban = "NL91ABNA0417164300"
    settings.vat_number = "NL123456789B01"
    settings.vat_mixed = True
    settings.exempt_text = "Vrijgesteld van btw."
    settings.reverse_charge_text = "Btw verlegd."
    settings.save()
    contact = Contact.objects.create(company_name="Klant BV", vat_number="NL987654321B01")
    document = Document.objects.create(
        kind="invoice",
        status="draft",
        contact=contact,
        language=language,
        prices_include_vat=include_vat,
    )
    for extra in ({"tax_rate_bp": 2100}, {"tax_rate_bp": 0} | line):
        DocumentLine.objects.create(
            document=document,
            description="Begeleiding",
            quantity=quantity,
            unit_price_cents=cents,
            **extra,
        )
    return issue(document)


def _sticking_out(html: str) -> list[str]:
    """The words in the table of lines that end outside their cell."""
    found = []
    for page in HTML(string=html).render().pages:
        for cell in page._page_box.descendants():
            if not isinstance(cell, boxes.TableCellBox):
                continue
            left = cell.content_box_x()
            right = left + cell.width
            for text in cell.descendants():
                if isinstance(text, boxes.TextBox) and (
                    text.position_x < left - SLACK or text.position_x + text.width > right + SLACK
                ):
                    found.append(text.text)
    return found


@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize("include_vat", [False, True])
@pytest.mark.parametrize(("cents", "quantity"), [(8500, "1"), (12345678, "2.5")])
@pytest.mark.parametrize("line", [{"vat_exempt": True}, {"reverse_charge": True}, {}])
def test_every_word_stays_within_its_column(language, include_vat, cents, quantity, line):
    document = _invoice(language, cents, quantity, include_vat, **line)

    assert _sticking_out(render_html(document)) == []


@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize(("cents", "quantity"), [(1234567890, None), (12345678, "2.5")])
def test_every_word_stays_within_its_column_without_vat(language, cents, quantity):
    """The two forms of a document without VAT (#595), with a long description."""
    document = _invoice(language, cents, quantity, False)
    # In memory only: the page is measured, the issued invoice stays as it is.
    lines = [
        SimpleNamespace(
            description="Begeleiding van een heel lang traject met veel woorden " * 6,
            quantity=Decimal(quantity) if quantity else None,
            unit="dagdelen" if quantity else "",
            unit_price_cents=cents,
            line_total_cents=cents * 2,
            tax_rate_bp=0,
            reverse_charge=False,
            vat_exempt=True,
        )
    ]
    document.tax_cents, document.total_cents = 0, cents * 2
    html = render_html(document, lines=lines)

    assert 'class="lines without-vat' in html
    assert _sticking_out(html) == []
