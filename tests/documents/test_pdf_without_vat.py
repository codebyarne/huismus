# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A document without any VAT (#595): the lines and one total on the PDF,
without a subtotal, a VAT row or a VAT column. Every other document, and
every document issued before, keeps the layout it had."""

import io
import re

import pytest
from pypdf import PdfReader

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.pdf import render_html, render_pdf
from huismus.documents.preview import fill_in
from huismus.documents.quoting import send_quote
from huismus.documents.reopening import reopen
from huismus.documents.snapshots import imported_business_snapshot
from tests.documents.test_pdf import _configure_settings

pytestmark = pytest.mark.django_db

EXEMPT = {"tax_rate_bp": 0, "vat_exempt": True}
ZERO = {"tax_rate_bp": 0}
REVERSED = {"tax_rate_bp": 0, "reverse_charge": True}
HIGH = {"tax_rate_bp": 2100}


def _settings(**fields):
    settings = _configure_settings()
    values = {
        "kor_enabled": False,
        "vat_exempt": False,
        "vat_mixed": False,
        "kor_text": "Tekst bij de KOR.",
        "exempt_text": "Tekst bij vrijgesteld.",
        "reverse_charge_text": "Tekst bij verlegd.",
        "vat_number": "NL123456789B01",
    }
    for name, value in (values | fields).items():
        setattr(settings, name, value)
    settings.save()
    return settings


def _draft(*lines, **fields):
    contact = Contact.objects.create(company_name="Klant BV", vat_number="NL987654321B01")
    document = Document.objects.create(
        **({"kind": "invoice", "status": "draft", "contact": contact} | fields)
    )
    for position, line in enumerate(lines):
        DocumentLine.objects.create(
            document=document,
            position=position,
            **({"description": "Ontwerp", "unit_price_cents": 45000} | line),
        )
    return document


def _table(document) -> str:
    """The text in the table of lines, one space between the words."""
    html = render_html(document).split('<table class="lines', 1)[1].split("</table>", 1)[0]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split(">", 1)[1])).strip()


SITUATIONS = [
    ({"kor_enabled": True}, ZERO, "Tekst bij de KOR."),
    ({"vat_exempt": True}, ZERO, "Tekst bij vrijgesteld."),
    ({"vat_mixed": True}, EXEMPT, "Tekst bij vrijgesteld."),
]


@pytest.mark.parametrize(("choice", "line", "text"), SITUATIONS)
def test_one_line_without_vat_has_its_amount_and_one_total(choice, line, text):
    _settings(**choice)
    document = issue(_draft(line))
    assert _table(document) == f"Omschrijving Bedrag Ontwerp € 450,00 Totaal € 450,00 {text}"
    # Right under the total, and not again at the bottom of the page.
    assert render_html(document).count(text) == 1


@pytest.mark.parametrize(("choice", "line", "text"), SITUATIONS)
def test_with_a_quantity_the_price_and_the_total_stay(choice, line, text):
    _settings(**choice)
    document = issue(_draft(line, line | {"quantity": "2.5", "unit": "uur"}))
    assert _table(document) == (
        "Omschrijving Bedrag Totaal Ontwerp € 450,00 € 450,00 "
        f"2,5 uur Ontwerp € 450,00 € 1.125,00 Totaal € 1.575,00 {text}"
    )


def test_a_quote_and_a_credit_note_too():
    _settings(kor_enabled=True)
    quote = send_quote(_draft(ZERO, kind="quote"))
    assert _table(quote) == (
        "Omschrijving Bedrag Ontwerp € 450,00 Totaal € 450,00 Tekst bij de KOR."
    )
    # Nothing left for the bottom of the page, so no empty rule there.
    assert 'class="page-footer"' not in render_html(quote)
    invoice = issue(_draft(ZERO))
    credit = issue(
        _draft(ZERO, kind="credit_note", contact=invoice.contact, related_document=invoice)
    )
    assert re.sub("[-−]", "-", _table(credit)).count("-") == 2
    assert "Subtotaal" not in _table(credit)


def test_in_english():
    _settings(kor_enabled=True)
    table = _table(issue(_draft(ZERO, language="en")))
    assert table.startswith("Description Amount Ontwerp")
    assert "VAT" not in table and "Subtotal" not in table


def test_prices_including_vat_say_nothing_about_vat_when_there_is_none():
    _settings(vat_mixed=True)
    document = issue(_draft(EXEMPT, prices_include_vat=True))
    assert "btw" not in _table(document)


def test_with_vat_next_to_it_the_text_stays_at_the_bottom():
    _settings(vat_mixed=True)
    document = issue(_draft(EXEMPT, HIGH))
    assert "Tekst bij vrijgesteld." not in _table(document)
    assert render_html(document).count("Tekst bij vrijgesteld.") == 1


def test_a_very_long_text_is_on_the_paper_whole():
    words = [f"woord{n}" for n in range(1500)]
    _settings(kor_enabled=True, kor_text=" ".join(words))
    reader = PdfReader(io.BytesIO(render_pdf(issue(_draft(ZERO)))))
    text = " ".join(" ".join(page.extract_text() for page in reader.pages).split())
    assert set(words) <= set(text.split())


@pytest.mark.parametrize("count", range(16, 30))
def test_the_text_is_on_the_page_of_the_total(count):
    _settings(kor_enabled=True)
    reader = PdfReader(io.BytesIO(render_pdf(issue(_draft(*[ZERO] * count)))))
    total = f"{count * 450:,}".replace(",", ".") + ",00"
    page = next(p.extract_text() for p in reader.pages if "Tekst bij de KOR." in p.extract_text())
    assert re.search(rf"Totaal\s+€\s*{re.escape(total)}\s+Tekst bij de KOR\.", page)


@pytest.mark.parametrize("lines", [(ZERO,), (REVERSED,), (EXEMPT, HIGH), (EXEMPT, ZERO), (HIGH,)])
def test_any_other_document_keeps_the_subtotal_and_the_vat(lines):
    """0% and reverse charge need the rate and the VAT on the invoice
    (docs/invoice-requirements.md)."""
    _settings(vat_mixed=True)
    table = _table(issue(_draft(*lines)))
    assert table.startswith("Omschrijving Bedrag Totaal Btw")
    assert "Subtotaal" in table


def test_a_credit_note_under_the_kor_of_an_invoice_with_vat_keeps_its_vat():
    _settings()
    invoice = issue(_draft(HIGH))
    _settings(kor_enabled=True)
    credit = _draft(HIGH, kind="credit_note", contact=invoice.contact, related_document=invoice)
    table = _table(issue(credit))
    assert "Subtotaal" in table and "21% btw" in table


def _issued_before(document):
    """As issued by a version that didn't have the flag yet."""
    snapshot = {k: v for k, v in document.business_snapshot.items() if k != "short_without_vat"}
    document.business_snapshot = snapshot
    return document


def test_a_document_issued_before_keeps_its_layout():
    _settings(kor_enabled=True)
    table = _table(_issued_before(issue(_draft(ZERO))))
    assert table.startswith("Omschrijving Bedrag Totaal Btw")
    assert "Subtotaal" in table and "0% btw" in table


def test_an_imported_document_keeps_its_layout():
    settings = _settings(kor_enabled=True)
    assert imported_business_snapshot(settings)["short_without_vat"] is False


@pytest.mark.parametrize("before", [True, False])
def test_a_reopened_document_keeps_its_layout_in_the_preview_and_issued_again(before, monkeypatch):
    """ "Toch bewerken" keeps the business snapshot of the first issue."""
    _settings(kor_enabled=True)
    with monkeypatch.context() as patch:
        if before:
            from huismus.documents import issuing

            made = issuing.business_snapshot
            patch.setattr(
                issuing,
                "business_snapshot",
                lambda settings: {
                    k: v for k, v in made(settings).items() if k != "short_without_vat"
                },
            )
        document = issue(_draft(ZERO))
    reopen(document)
    document.refresh_from_db()

    shown = Document.objects.get(pk=document.pk)
    lines = list(shown.lines.all())
    fill_in(shown, lines, Settings.load())
    assert ("Subtotaal" in _table(shown)) is before

    assert ("Subtotaal" in _table(issue(document))) is before
