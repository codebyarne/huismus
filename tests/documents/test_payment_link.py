# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Your own payment link on an invoice (#375, SPEC.md M37): one in
Instellingen, or one per invoice that wins. It goes on the PDF as a link and
a QR code, and into the mail. An issued invoice keeps the link from its
snapshot; a credit note and a quote never get one."""

import pytest
from django.core.exceptions import ValidationError

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.core.validators import validate_payment_link
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.payment_link import payment_link_for, qr_code

from .test_pdf import _configure_settings

pytestmark = pytest.mark.django_db

SETTINGS_LINK = "https://betalen.example/huismus-demo"
OWN_LINK = "https://betaalverzoek.example/abc123?bedrag=121,00"


def _draft(kind="invoice", **fields):
    _configure_settings()
    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(kind=kind, status="draft", contact=contact, **fields)
    DocumentLine.objects.create(document=document, description="Uren", unit_price_cents=10000)
    return document


def _set_settings_link(link):
    settings = Settings.load()
    settings.payment_link = link
    settings.save()


@pytest.mark.parametrize(
    "link",
    ["https://betalen.example/x", "https://bank.example/pay?amount=12,50&ref=2026-001"],
)
def test_a_https_link_is_a_payment_link(link):
    validate_payment_link(link)


@pytest.mark.parametrize(
    "link",
    [
        "http://betalen.example/x",
        "javascript:alert(1)",
        "betalen.example/x",
        "ftp://betalen.example/x",
        "https://",
        "https://betalen example/x",
    ],
)
def test_anything_else_is_refused(link):
    with pytest.raises(ValidationError):
        validate_payment_link(link)


def test_an_issued_invoice_takes_the_link_from_the_settings():
    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    assert invoice.business_snapshot["payment_link"] == SETTINGS_LINK
    assert payment_link_for(invoice) == SETTINGS_LINK


def test_the_invoices_own_link_wins():
    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft(payment_link=OWN_LINK))
    assert payment_link_for(invoice) == OWN_LINK


def test_without_any_link_there_is_none():
    assert payment_link_for(issue(_draft())) == ""


def test_changing_the_settings_later_does_not_change_an_issued_invoice():
    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    _set_settings_link("https://anders.example/nieuw")
    invoice.refresh_from_db()
    assert payment_link_for(invoice) == SETTINGS_LINK


def test_an_invoice_issued_before_this_feature_has_no_link():
    # A snapshot from before #375 has no "payment_link" key: the invoice
    # stays as it was issued, also once a link is in the settings.
    _set_settings_link(SETTINGS_LINK)
    invoice = Document(kind="invoice", status="issued", business_snapshot={"iban": "NL00"})
    assert payment_link_for(invoice) == ""


@pytest.mark.parametrize("kind", ["credit_note", "quote"])
def test_a_credit_note_or_quote_never_has_a_link(kind):
    _set_settings_link(SETTINGS_LINK)
    document = _draft(kind=kind, payment_link=OWN_LINK)
    document.business_snapshot = {"payment_link": SETTINGS_LINK}
    assert payment_link_for(document) == ""


def test_the_qr_code_is_an_svg_of_25_mm():
    code = qr_code(SETTINGS_LINK)
    assert code.svg.startswith("data:image/svg+xml")
    assert code.width_mm == 25


def test_a_long_link_makes_the_code_bigger_not_finer():
    long_link = "https://betaal.example/" + "a" * (500 - len("https://betaal.example/"))
    code = qr_code(long_link)
    import segno

    modules, _ = segno.make(long_link, error="m").symbol_size(border=4)
    assert code.width_mm / modules >= 0.4
    assert code.width_mm > 25


def _pdf(document):
    from huismus.documents.pdf import render_pdf

    return render_pdf(document)


def _link_targets(pdf_bytes):
    from io import BytesIO

    from pypdf import PdfReader

    targets = []
    for page in PdfReader(BytesIO(pdf_bytes)).pages:
        for annotation in page.get("/Annots") or []:
            action = annotation.get_object().get("/A")
            if action and action.get("/URI"):
                targets.append(action["/URI"])
    return targets


def test_the_pdf_shows_the_link_under_the_totals():
    from .test_pdf import _pdf_text

    _set_settings_link(SETTINGS_LINK)
    pdf = _pdf(issue(_draft()))
    text = _pdf_text(pdf)
    assert "Betalen kan ook met de QR-code of met deze link:" in text
    assert SETTINGS_LINK in text
    assert SETTINGS_LINK in _link_targets(pdf)


def test_the_pdf_in_english():
    from .test_pdf import _pdf_text

    _set_settings_link(SETTINGS_LINK)
    text = _pdf_text(_pdf(issue(_draft(language="en"))))
    assert "You can also pay with the QR code or this link:" in text


def test_without_a_link_the_pdf_has_no_block():
    from .test_pdf import _pdf_text

    pdf = _pdf(issue(_draft()))
    assert "Betalen kan ook" not in _pdf_text(pdf)
    assert _link_targets(pdf) == []


def test_a_credit_note_has_no_block():
    from huismus.documents.drafts import create_credit_note

    from .test_pdf import _pdf_text

    _set_settings_link(SETTINGS_LINK)
    invoice = issue(_draft())
    credit_note = issue(
        create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    )
    assert "Betalen kan ook" not in _pdf_text(_pdf(credit_note))


def test_a_link_of_500_characters_fits_on_the_page():
    from io import BytesIO

    from pypdf import PdfReader

    long_link = "https://betaal.example/" + "a" * (500 - len("https://betaal.example/"))
    pdf = _pdf(issue(_draft(payment_link=long_link)))
    assert len(PdfReader(BytesIO(pdf)).pages) == 1
    assert long_link in _link_targets(pdf)
