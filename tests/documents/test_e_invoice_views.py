# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The e-invoice (#169, SPEC.md M39) on the document's page and in the
mail: a download next to the PDF, a second attachment with a checkbox, and
when there is none the sentence of documents.ubl.problem() instead."""

import base64
import datetime
import hashlib

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from lxml import etree

from huismus.business import smtp
from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine, EmailLog
from huismus.documents.quoting import send_quote

pytestmark = pytest.mark.django_db

CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"


@pytest.fixture
def client_in(client):
    user = get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.force_login(user)
    return client


@pytest.fixture(autouse=True)
def business_settings():
    smtp.set_password("test-app-password-not-real")
    business = Settings.load()
    for key, value in {
        "business_name": "Voorbeeld BV",
        "address_line1": "Hoofdstraat 1",
        "postal_code": "1234 AB",
        "city": "Amsterdam",
        "kvk_number": "12345678",
        "vat_number": "NL000099998B57",
        "iban": "NL91ABNA0417164300",
        "email": "info@example.invalid",
        "smtp_provider": "gmail",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_security": "starttls",
        "smtp_username": "voorbeeld@example.invalid",
    }.items():
        setattr(business, key, value)
    business.save()
    return business


def _contact(**fields):
    values = {
        "company_name": "Uitgeverij Kiezel",
        "email": "sanne@example.invalid",
        "address_line1": "Kerkstraat 2",
        "postal_code": "5678 CD",
        "city": "Zwolle",
        "country": "NL",
    }
    values.update(fields)
    return Contact.objects.create(**values)


def _draft(kind="invoice", contact=None, **fields):
    document = Document.objects.create(
        kind=kind,
        status="draft",
        contact=contact or _contact(),
        **{
            "issue_date": datetime.date(2026, 3, 1),
            "due_date": datetime.date(2026, 3, 15),
            **fields,
        },
    )
    DocumentLine.objects.create(
        document=document,
        position=0,
        description="Uren",
        quantity="10",
        unit_price_cents=8500,
        tax_rate_bp=2100,
    )
    return document


def _invoice(**fields):
    return issue(_draft(**fields))


def _post(client, document, url_name="documents:mail", **data):
    fields = {"to": "sanne@example.invalid", "subject": "Factuur", "body": "Zie bijlage.", **data}
    return client.post(reverse(url_name, args=[document.pk]), fields)


# --- mailing ---


def test_the_mail_page_offers_the_e_invoice_ticked(client_in):
    invoice = _invoice()
    page = client_in.get(reverse("documents:mail", args=[invoice.pk])).content.decode()
    assert f"Ook de e-factuur meesturen ({invoice.number}.xml)" in page
    assert 'name="e_invoice"' in page
    assert "checked" in page.split('name="e_invoice"')[1].split(">")[0]


def test_mailing_with_the_e_invoice_sends_both_files(client_in):
    invoice = _invoice()
    _post(client_in, invoice, e_invoice="on")
    [message] = mail.outbox
    [(pdf_name, pdf, pdf_type), (xml_name, xml, xml_type)] = message.attachments
    assert (pdf_name, pdf_type) == (f"{invoice.number}.pdf", "application/pdf")
    assert (xml_name, xml_type) == (f"{invoice.number}.xml", "application/xml")
    tree = etree.fromstring(xml)
    assert tree.findtext(f"{{{CBC}}}ID") == invoice.number
    # The PDF inside is the PDF attached.
    inside = tree.find(f".//{{{CBC}}}EmbeddedDocumentBinaryObject")
    assert base64.b64decode(inside.text) == pdf
    log = EmailLog.objects.get()
    assert log.e_invoice_name == f"{invoice.number}.xml"
    assert log.e_invoice_sha256 == hashlib.sha256(xml).hexdigest()
    assert log.attachment_sha256 == hashlib.sha256(pdf).hexdigest()


def test_without_the_tick_only_the_pdf_goes(client_in):
    invoice = _invoice()
    _post(client_in, invoice)
    [message] = mail.outbox
    assert [name for name, _content, _type in message.attachments] == [f"{invoice.number}.pdf"]
    assert EmailLog.objects.get().e_invoice_name == ""


def test_a_credit_note_goes_with_its_e_invoice(client_in):
    invoice = _invoice()
    credit_note = issue(_draft(kind="credit_note", related_document=invoice))
    _post(client_in, credit_note, e_invoice="on")
    [message] = mail.outbox
    assert message.attachments[1][0] == f"{credit_note.number}.xml"
    assert b"<CreditNote" in message.attachments[1][1]


def test_a_reminder_never_has_an_e_invoice(client_in):
    invoice = _invoice(due_date=datetime.date(2026, 3, 2))
    url = reverse("documents:reminder", args=[invoice.pk])
    page = client_in.get(url).content.decode()
    assert 'name="e_invoice"' not in page
    _post(client_in, invoice, url_name="documents:reminder", e_invoice="on")
    [message] = mail.outbox
    assert len(message.attachments) == 1


def test_a_quote_never_has_an_e_invoice(client_in):
    quote = send_quote(_draft(kind="quote"))
    page = client_in.get(reverse("quotes:mail", args=[quote.pk])).content.decode()
    assert "e-factuur" not in page.lower()
    _post(client_in, quote, url_name="quotes:mail", e_invoice="on")
    assert len(mail.outbox[0].attachments) == 1


def test_without_an_e_invoice_the_mail_page_says_why_and_sends_the_pdf(client_in):
    invoice = _invoice(contact=_contact(city=""))
    page = client_in.get(reverse("documents:mail", args=[invoice.pk])).content.decode()
    assert 'name="e_invoice"' not in page
    assert "Geen e-factuur: het adres of het land van Uitgeverij Kiezel ontbrak" in page
    _post(client_in, invoice, e_invoice="on")
    assert len(mail.outbox[0].attachments) == 1


# --- the document's page and the download ---


def test_the_page_has_the_e_invoice_under_the_pdf(client_in):
    invoice = _invoice()
    page = client_in.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
    # Named like the PDF above it.
    assert f"{invoice.get_kind_display()}-{invoice.number}.xml" in page
    assert f"{invoice.get_kind_display()}-{invoice.number}.pdf" in page
    assert "E-factuur (UBL), voor het boekhoudpakket van je klant" in page
    assert reverse("documents:e_invoice", args=[invoice.pk]) in page


def test_without_an_e_invoice_the_page_says_why_without_a_link(client_in):
    business = Settings.load()
    business.vat_number = ""
    business.save()
    invoice = _invoice()
    page = client_in.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
    assert "Geen e-factuur: je btw-nummer ontbrak" in page
    # The name on a line of its own (#463).
    assert (
        f'"f-text"><span class="f-name">{invoice.get_kind_display()}-{invoice.number}.xml' in page
    )
    assert reverse("documents:e_invoice", args=[invoice.pk]) not in page


def test_the_download_is_an_attachment_named_after_the_number(client_in):
    invoice = _invoice()
    response = client_in.get(reverse("documents:e_invoice", args=[invoice.pk]))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/xml"
    assert response["Content-Disposition"] == f'attachment; filename="{invoice.number}.xml"'
    assert etree.fromstring(response.content).findtext(f"{{{CBC}}}ID") == invoice.number


def test_there_is_no_download_without_an_e_invoice(client_in):
    invoice = _invoice(contact=_contact(country=""))
    assert client_in.get(reverse("documents:e_invoice", args=[invoice.pk])).status_code == 404
    draft = _draft()
    assert client_in.get(reverse("documents:e_invoice", args=[draft.pk])).status_code == 404


def test_the_download_needs_a_login(client):
    invoice = _invoice()
    response = client.get(reverse("documents:e_invoice", args=[invoice.pk]))
    assert response.status_code == 302
