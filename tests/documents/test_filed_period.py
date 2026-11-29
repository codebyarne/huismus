# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An invoice in a period whose VAT return the user recorded (issue #377):
the editor and the "Toch bewerken" dialog say so. Nothing is refused."""

from datetime import UTC, date, datetime

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from huismus.reports.filing import file_return
from huismus.reports.periods import Period
from tests.reports.test_vat_return import _invoice, _settings

pytestmark = pytest.mark.django_db

SAYS = "Je deed al aangifte over 3e kwartaal 2025."


@pytest.fixture(autouse=True)
def logged_in(client):
    _settings(kor=False)
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")


def _record():
    file_return(
        Period.parse("2025-Q3", today=date(2026, 1, 10)), now=datetime(2025, 10, 14, tzinfo=UTC)
    )


def _page(client, document):
    return client.get(reverse("documents:edit", kwargs={"pk": document.pk})).content.decode()


def test_toch_bewerken_says_the_return_no_longer_matches(client):
    invoice = _invoice(date(2025, 8, 1), (10000, 2100, False))
    _record()

    assert "Pas je hem aan, dan klopt die aangifte niet meer." in _page(client, invoice)


def test_the_editor_says_it_for_a_reopened_invoice(client):
    invoice = _invoice(date(2025, 8, 1), (10000, 2100, False))
    _record()
    client.post(reverse("documents:reopen", kwargs={"pk": invoice.pk}))

    page = _page(client, invoice)
    assert SAYS in page
    assert "Geef je dit uit, dan klopt die aangifte niet meer." in page


def test_a_3b_invoice_counts_on_its_delivery_date(client):
    invoice = _invoice(
        date(2025, 10, 2), (10000, 0, True), country="DE", delivered=date(2025, 9, 20)
    )
    plain = _invoice(date(2025, 10, 2), (10000, 2100, False), delivered=date(2025, 9, 20))
    _record()

    assert SAYS in _page(client, invoice)
    assert SAYS not in _page(client, plain)


def test_under_the_kor_nothing_is_said(client):
    invoice = _invoice(date(2025, 8, 1), (10000, 2100, False))
    _record()
    _settings(kor=True)

    assert SAYS not in _page(client, invoice)
