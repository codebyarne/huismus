# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The name on the bank account (SPEC.md M61): who the customer transfers
to, when that isn't the business name. In the payment sentence and the EPC
QR code, from the business snapshot (invariant 5). Not in the e-invoice:
test_ubl.py."""

import pytest
from django.urls import reverse

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.payment_link import epc_payload
from huismus.documents.pdf import render_pdf
from huismus.documents.reopening import reopen
from huismus.documents.snapshots import imported_business_snapshot

from .test_pdf import _configure_settings, _pdf_text

pytestmark = pytest.mark.django_db


def _set(name):
    settings = Settings.load()
    settings.account_name = name
    settings.save()


def _invoice(name="", **fields):
    _configure_settings()
    _set(name)
    contact = Contact.objects.create(
        company_name="Klant BV",
        address_line1="Kade 2",
        postal_code="3511 AB",
        city="Utrecht",
        email="klant@example.invalid",
    )
    document = Document.objects.create(kind="invoice", status="draft", contact=contact, **fields)
    DocumentLine.objects.create(document=document, description="Uren", unit_price_cents=10000)
    return issue(document)


def _sentence(invoice):
    return " ".join(_pdf_text(render_pdf(invoice)).split())


def test_the_name_on_the_account_is_in_the_payment_sentence_and_the_qr_code():
    invoice = _invoice("J. de Vries")
    text = _sentence(invoice)
    assert "t.n.v. J. de Vries onder vermelding van" in text
    assert "Voorbeeld BV" in text  # still the sender at the top
    assert epc_payload(invoice).split("\n")[5] == "J. de Vries"


def test_in_an_english_invoice_too():
    assert "J. de Vries" in _sentence(_invoice("J. de Vries", language="en"))


def test_without_it_the_business_name_stays():
    invoice = _invoice()
    assert "t.n.v. Voorbeeld BV onder vermelding van" in _sentence(invoice)
    assert epc_payload(invoice).split("\n")[5] == "Voorbeeld BV"


def test_an_issued_invoice_does_not_change():
    invoice = _invoice()
    _set("J. de Vries")
    invoice.refresh_from_db()
    assert "J. de Vries" not in _sentence(invoice)
    assert epc_payload(invoice).split("\n")[5] == "Voorbeeld BV"


def test_an_invoice_issued_before_this_version_shows_the_business_name():
    invoice = _invoice()
    snapshot = {k: v for k, v in invoice.business_snapshot.items() if k != "account_name"}
    # Not saved: an issued invoice never changes.
    invoice.business_snapshot = snapshot
    assert "t.n.v. Voorbeeld BV onder vermelding van" in _sentence(invoice)
    assert epc_payload(invoice).split("\n")[5] == "Voorbeeld BV"


def test_reopened_and_issued_again_it_keeps_the_name_it_had():
    """ "Toch bewerken" keeps the business as it was on the invoice."""
    invoice = _invoice()
    _set("J. de Vries")
    again = issue(reopen(invoice))
    assert "t.n.v. Voorbeeld BV onder vermelding van" in _sentence(again)


def test_an_imported_invoice_does_not_get_it():
    _configure_settings()
    _set("J. de Vries")
    assert imported_business_snapshot(Settings.load())["account_name"] == ""


def test_you_set_it_under_bedrijf(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("eigenaar", password="geheim-123"))
    _configure_settings()
    url = reverse("business:topic", args=["bedrijf"])
    form = client.get(url).context["form"]
    data = {name: form[name].value() or "" for name in form.fields}
    client.post(url, data | {"account_name": " J. de Vries "})
    assert Settings.load().account_name == "J. de Vries"
    # Longer than a QR code can hold: refused, not cut.
    page = client.post(url, data | {"account_name": "x" * 71})
    assert page.context["form"].errors["account_name"]
    client.post(url, data | {"account_name": ""})
    assert Settings.load().account_name == ""
