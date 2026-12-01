# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The e-invoice (#169, SPEC.md M39) as a user meets it: the download under
the PDF on the invoice's page, and the tick on the mail page."""

import pytest
from django.core import mail
from lxml import etree
from playwright.sync_api import expect

from huismus.business import smtp
from huismus.business.models import Settings
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine

pytestmark = pytest.mark.django_db(transaction=True)

CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"


def _invoice(contact):
    business = Settings.load()
    business.vat_number = "NL000099998B57"
    business.smtp_provider = "gmail"
    business.smtp_host = "smtp.gmail.com"
    business.smtp_port = 587
    business.smtp_security = "starttls"
    business.smtp_username = "voorbeeld@example.invalid"
    business.save()
    smtp.set_password("test-app-password-not-real")
    contact.email = "korrel@example.invalid"
    contact.save()
    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(
        document=draft,
        description="Uren",
        quantity="2",
        unit="uur",
        unit_price_cents=8500,
        tax_rate_bp=2100,
    )
    return issue(draft)


@pytest.mark.parametrize("width", [390, 1440])
def test_download_the_e_invoice_and_mail_without_it(app, contact, width):
    app.set_viewport_size({"width": width, "height": 900})
    invoice = _invoice(contact)
    app.goto(f"{app.base}/facturen/{invoice.pk}/")
    row = app.locator("#e-factuur")
    expect(row).to_contain_text(f"{invoice.number}.xml")
    expect(row).to_contain_text("E-factuur (UBL), voor het boekhoudpakket van je klant")
    with app.expect_download() as download:
        row.click()
    assert download.value.suggested_filename == f"{invoice.number}.xml"
    # Saved, not shown: the phone and the desktop apps go by this header.
    response = app.request.get(f"{app.base}/facturen/{invoice.pk}/e-factuur/")
    assert response.headers["content-disposition"] == (
        f'attachment; filename="{invoice.number}.xml"'
    )
    tree = etree.fromstring(download.value.path().read_bytes())
    assert tree.findtext(f"{{{CBC}}}ID") == invoice.number

    app.goto(f"{app.base}/facturen/{invoice.pk}/mailen/")
    tick = app.get_by_label(f"Ook de e-factuur meesturen ({invoice.number}.xml)")
    expect(tick).to_be_checked()
    tick.uncheck()
    app.get_by_role("button", name="Versturen").click()
    expect(app.get_by_text("Gemaild naar korrel@example.invalid.", exact=True)).to_be_visible()
    [message] = mail.outbox
    assert [name for name, _content, _type in message.attachments] == [f"{invoice.number}.pdf"]


def test_mail_with_the_e_invoice(app, contact):
    invoice = _invoice(contact)
    app.goto(f"{app.base}/facturen/{invoice.pk}/mailen/")
    app.get_by_role("button", name="Versturen").click()
    expect(app.get_by_text("Gemaild naar korrel@example.invalid.", exact=True)).to_be_visible()
    [message] = mail.outbox
    assert [name for name, _content, _type in message.attachments] == [
        f"{invoice.number}.pdf",
        f"{invoice.number}.xml",
    ]


def test_without_an_e_invoice_the_page_says_why(app, contact):
    contact.city = ""
    contact.save()
    invoice = _invoice(contact)
    contact.refresh_from_db()
    app.goto(f"{app.base}/facturen/{invoice.pk}/")
    expect(app.locator("#e-factuur")).to_contain_text(
        "Geen e-factuur: het adres of het land van Bakkerij De Korrel ontbrak"
    )
    expect(app.locator("a#e-factuur")).to_have_count(0)
