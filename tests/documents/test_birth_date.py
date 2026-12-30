# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A customer's date of birth on the invoice (SPEC.md M54): kept in the
snapshot of new invoices and credit notes, never on a quote or an import."""

from datetime import date, timedelta
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from pypdf import PdfReader

from huismus.business.models import Settings
from huismus.contacts.forms import ContactForm
from huismus.contacts.models import Contact
from huismus.documents.detail import contact_changed_since_issue
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.pdf import render_pdf
from huismus.documents.quoting import send_quote
from huismus.documents.ubl import render_ubl
from huismus.imports.commit import snapshot_as_stated

pytestmark = pytest.mark.django_db

BORN = date(1985, 3, 14)


@pytest.fixture(autouse=True)
def business_settings():
    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Amsterdam"
    settings.kvk_number = "12345678"
    settings.iban = "NL91ABNA0417164300"
    settings.email = "info@example.invalid"
    settings.save()
    return settings


@pytest.fixture
def client_in(client):
    client.force_login(get_user_model().objects.create_user(username="f", password="s3cret-pass"))
    return client


def _customer(birth_date=BORN, **fields):
    return Contact.objects.create(
        first_name="Noor", last_name="de Wit", city="Utrecht", birth_date=birth_date, **fields
    )


def _draft(kind="invoice", contact=None, **fields):
    document = Document.objects.create(
        kind=kind, status="draft", contact=contact or _customer(), **fields
    )
    DocumentLine.objects.create(document=document, description="Gesprek", unit_price_cents=9500)
    return document


def _text(document) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_pdf(document))).pages)


@pytest.mark.parametrize("kind", ["invoice", "credit_note"])
def test_it_is_on_a_new_invoice_and_credit_note(kind):
    related = issue(_draft()) if kind == "credit_note" else None
    document = issue(_draft(kind, related_document=related))

    assert document.contact_snapshot["birth_date"] == "1985-03-14"
    assert document.customer_birth_date == BORN
    assert "Geboortedatum" in _text(document) and "14-03-1985" in _text(document)


def test_in_the_language_of_the_document_and_next_to_a_reference():
    text = _text(issue(_draft(language="en", reference="Traject najaar")))
    assert "Date of birth" in text and "Traject najaar" in text


def test_a_customer_without_one_leaves_the_invoice_as_it_was():
    document = issue(_draft(contact=_customer(birth_date=None)))
    assert "birth_date" not in document.contact_snapshot
    assert "Geboortedatum" not in _text(document)


def test_an_issued_invoice_keeps_the_date_it_was_issued_with():
    document = issue(_draft())
    Contact.objects.update(birth_date=date(1990, 1, 1))
    document = Document.objects.get(pk=document.pk)
    assert document.customer_birth_date == BORN
    assert contact_changed_since_issue(document)


def test_filled_in_later_an_own_invoice_says_the_customer_changed():
    document = issue(_draft(contact=_customer(birth_date=None)))
    Contact.objects.update(birth_date=BORN)
    document = Document.objects.get(pk=document.pk)
    assert document.customer_birth_date is None
    assert contact_changed_since_issue(document)


def test_never_on_a_quote_nor_in_its_snapshot():
    quote = send_quote(_draft("quote"))
    assert "birth_date" not in quote.contact_snapshot
    assert "14-03-1985" not in _text(quote)
    assert not contact_changed_since_issue(quote)


def test_an_imported_document_does_not_get_it():
    contact = _customer()
    snapshot = snapshot_as_stated(contact, {})
    assert "birth_date" not in snapshot
    # Unsaved: only what the page asks of it.
    imported = Document(kind="invoice", source="csv", contact=contact, contact_snapshot=snapshot)
    assert not contact_changed_since_issue(imported)


def test_an_imported_draft_issued_here_gets_it_and_is_not_called_changed():
    draft = _draft()
    Document.objects.filter(pk=draft.pk).update(source="moneybird")
    document = issue(Document.objects.get(pk=draft.pk))
    assert document.customer_birth_date == BORN
    assert not contact_changed_since_issue(document)


def test_not_a_field_of_the_e_invoice():
    contact = _customer(address_line1="Laan 12", postal_code="3511 AA")
    Settings.objects.update(vat_number="NL000099998B57")
    assert b"1985" not in render_ubl(issue(_draft(contact=contact)), pdf=("f.pdf", b"%PDF-"))


def test_the_invoice_page_shows_it(client_in):
    draft = _draft()
    page = client_in.get(reverse("documents:edit", args=[issue(draft).pk])).content.decode()
    shown = date_format(BORN, "SHORT_DATE_FORMAT")
    # With the customer, not between the dates of the invoice.
    address = page.split('class="doc-address"')[1].split("</div>")[0]
    assert f"Geboortedatum: {shown}" in address


def test_a_broken_value_from_another_device_shows_nothing():
    for value in ("onzin", "1985-13-45", 5, None):
        document = Document(kind="invoice", contact_snapshot={"birth_date": value})
        assert document.customer_birth_date is None


def test_the_customer_form_takes_it_and_refuses_a_date_in_the_future():
    tomorrow = timezone.localdate() + timedelta(days=1)
    form = ContactForm({"last_name": "de Wit", "country": "NL", "birth_date": tomorrow})
    assert form.errors["birth_date"] == ["Deze geboortedatum ligt in de toekomst. Kijk hem na."]
    form = ContactForm({"last_name": "de Wit", "country": "NL", "birth_date": "1985-03-14"})
    assert form.is_valid() and form.save().birth_date == BORN


def test_the_customer_page_shows_the_field_with_its_value(client_in):
    contact = _customer()
    page = client_in.get(reverse("contacts:edit", args=[contact.pk])).content.decode()
    assert 'value="1985-03-14"' in page
    assert page.count('name="birth_date"') == 1
    # In view, so it doesn't open the fold below it.
    assert page.index('name="birth_date"') < page.index('id="meer-gegevens">')


def test_a_new_customer_shows_the_field_once_a_customer_has_one(client_in):
    def page():
        return client_in.get(reverse("contacts:create")).content.decode()

    before = page()
    assert before.count('name="birth_date"') == 1
    assert before.index('id="meer-gegevens"') < before.index('name="birth_date"')

    _customer()

    after = page()
    assert after.count('name="birth_date"') == 1
    assert after.index('name="birth_date"') < after.index('id="meer-gegevens"')


def test_not_in_the_customer_list_or_its_search(client_in):
    _customer()
    assert "1985" not in client_in.get(reverse("contacts:list")).content.decode()
    found = client_in.get(reverse("contacts:list"), {"q": "1985"}).content.decode()
    assert "de Wit" not in found
