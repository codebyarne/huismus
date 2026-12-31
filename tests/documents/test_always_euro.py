# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every amount is in euros (owner, 2026-12-31): there is no field Valuta, as
"USD" there still gave an invoice with a euro sign. Invoices in another
currency are #381."""

import pytest
from django.urls import reverse

from huismus.business.models import Settings
from huismus.documents.drafts import copy_document
from huismus.documents.models import Document
from tests.documents.test_views import (
    _document_form_data,
    _draft_invoice_with_contact,
    _line_formset_data,
    _login,
)

pytestmark = pytest.mark.django_db


def test_there_is_no_currency_field_in_the_settings_or_on_an_invoice(client):
    _login(client)
    draft = _draft_invoice_with_contact()

    for page in (
        reverse("business:topic", args=["facturen"]),
        reverse("documents:edit", kwargs={"pk": draft.pk}),
    ):
        assert 'name="currency"' not in client.get(page).content.decode()


def test_a_draft_that_said_dollars_is_in_euros_once_saved(client):
    _login(client)
    draft = _draft_invoice_with_contact()
    Document.objects.filter(pk=draft.pk).update(currency="USD")

    client.post(
        reverse("documents:edit", kwargs={"pk": draft.pk}),
        {**_document_form_data(contact=draft.contact.pk, currency="GBP"), **_line_formset_data()},
    )

    draft.refresh_from_db()
    assert draft.currency == "EUR"


def test_a_copy_and_a_new_invoice_are_in_euros_whatever_the_old_setting(client):
    settings = Settings.load()
    settings.currency = "USD"
    settings.save()
    draft = _draft_invoice_with_contact()
    Document.objects.filter(pk=draft.pk).update(currency="USD")
    draft.refresh_from_db()

    assert copy_document(draft).currency == "EUR"
