# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Btw betaald (issue #110): the card Betaling on the VAT return, a payment
filled in by hand, and the one Bank proposes itself."""

from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.assistants.tools.bank import confirm_bank_match, preview_bank_booking
from huismus.assistants.tools.read import list_bank
from huismus.bank.models import BankTransaction
from huismus.business.models import Settings
from huismus.expenses.models import VatRate
from huismus.reports.models import VatPayment

from ..export.test_bundle import _invoice
from ..ledger.test_bank import _line, _statement
from .test_vat_return import _expense, _settings
from .test_vat_return_view import logged_in  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db

PAGE = reverse("reports:vat_return")
PAY = reverse("reports:vat_payment")
UNDO = reverse("reports:vat_payment_undo")
BANK = reverse("bank:statement")


@pytest.fixture(autouse=True)
def kor_off():
    _settings(kor=False)


@pytest.fixture
def sale():
    """€ 21,53 VAT in the third quarter of 2025."""
    return _invoice(issue_date="2025-08-02", lines=((1, 10250, 2100),))


def _page(client, period="2025-Q3"):
    return client.get(PAGE, {"periode": period}).content.decode()


def _pay(client, period="2025-Q3", day="2025-10-28", amount="21,00", **more):
    return client.post(
        PAY, {"periode": period, "paid_on": day, "amount_cents": amount, **more}, follow=True
    ).content.decode()


def test_filled_in_shows_on_the_return_and_can_be_undone(logged_in, sale):  # noqa: F811
    assert f'href="{PAY}?periode=2025-Q3"' in _page(logged_in)
    form = logged_in.get(PAY, {"periode": "2025-Q3"}).content.decode()
    assert 'value="21,00"' in form
    assert "Huismus telde €\xa021,53." in form

    page = _pay(logged_in, privately="on")

    paid = VatPayment.objects.get()
    assert (paid.period, paid.amount_cents, paid.privately) == ("2025-Q3", 2100, True)
    assert "Betaald op 28 oktober 2025" in page
    assert "Privé betaald" in page

    page = logged_in.post(UNDO, {"periode": "2025-Q3"}, follow=True).content.decode()
    assert not VatPayment.objects.exists()
    assert "Betaling van je btw teruggedraaid." in page
    assert f'href="{PAY}?periode=2025-Q3"' in page


def test_a_refund_is_received(logged_in):  # noqa: F811
    _expense(date(2025, 8, 1), (12100, 2100, VatRate.HIGH))
    assert "Btw teruggekregen" in _page(logged_in)
    page = _pay(logged_in, privately="on")
    assert VatPayment.objects.get().amount_cents == -2100
    assert "Teruggekregen op 28 oktober 2025" in page
    assert "Op je privérekening" in page


def test_a_day_that_can_not_be_is_refused(logged_in, sale):  # noqa: F811
    assert "Kies een dag na het einde van deze periode." in _pay(logged_in, day="2025-09-30")
    tomorrow = str(timezone.localdate() + timedelta(days=1))
    assert "Kies een dag die al geweest is, of vandaag." in _pay(logged_in, day=tomorrow)
    assert "Vul een bedrag boven nul in." in _pay(logged_in, amount="0")
    _pay(logged_in, period="onzin")
    assert not VatPayment.objects.exists()


def test_a_period_in_or_around_a_paid_one_has_no_card(logged_in, sale):  # noqa: F811
    _pay(logged_in)
    for period in ("2025-08", "2025"):
        assert 'id="betaling"' not in _page(logged_in, period)
        _pay(logged_in, period=period, day="2026-01-05")
    assert VatPayment.objects.count() == 1


def test_nothing_to_pay_and_not_over_have_no_card(logged_in, sale):  # noqa: F811
    today = timezone.localdate()
    assert 'id="betaling"' not in _page(logged_in, "2025-Q2")
    assert 'id="betaling"' not in _page(logged_in, str(today.year))


def test_no_card_under_the_kor(logged_in, sale):  # noqa: F811
    _settings(kor=True)
    assert 'id="betaling"' not in _page(logged_in)
    _pay(logged_in)
    assert not VatPayment.objects.exists()


def test_only_a_private_account_is_always_private(logged_in, sale):  # noqa: F811
    settings = Settings.load()
    settings.only_private_account = True
    settings.save()
    assert 'name="privately"' not in logged_in.get(PAY, {"periode": "2025-Q3"}).content.decode()
    _pay(logged_in)
    assert VatPayment.objects.get().privately


def _to_the_tax_office():
    line = _line(_statement(), date(2025, 10, 28), -2100)
    line.counterparty_name = "Belastingdienst"
    line.save()
    return line


def test_bank_proposes_the_return_and_confirming_books_it(logged_in, sale):  # noqa: F811
    line = _to_the_tax_office()

    page = logged_in.get(BANK).content.decode()
    assert "Btw-aangifte 3e kwartaal 2025 · te betalen €\xa021,53" in page
    assert "Het verschil van €\xa00,53 boekt Huismus als afronding." in page

    logged_in.post(reverse("bank:vat", args=[line.pk]), {"terug": BANK})
    line.refresh_from_db()
    assert line.state == BankTransaction.State.VAT
    paid = _page(logged_in)
    assert "Betaald op 28 oktober 2025" in paid
    assert "Uit je bankafschrift." in paid
    assert UNDO not in paid


def test_the_ai_connection_sees_and_confirms_the_proposal(sale):
    line = _to_the_tax_office()
    proposal = list_bank({})["to_do"][0]["proposal"]
    assert proposal["vat_return"] == "3e kwartaal 2025"
    preview = preview_bank_booking({"id": line.pk})
    assert (preview["action"], preview["vat_return"]) == ("confirm_bank_match", "3e kwartaal 2025")

    confirm_bank_match({"id": line.pk})

    line.refresh_from_db()
    assert line.state == BankTransaction.State.VAT


@pytest.mark.parametrize("state", ["private", "vat"])
def test_the_ai_connection_can_undo_money_in_without_an_invoice(state):
    line = _line(_statement(), date(2025, 10, 28), 2100, state=state)
    assert preview_bank_booking({"id": line.pk})["action"] == "undo_bank_booking"


def test_a_part_paid_says_what_was_counted(logged_in, sale):  # noqa: F811
    _pay(logged_in, amount="10,00")
    assert "Huismus telde €\xa021,53. Het verschil staat" in _page(logged_in)
    logged_in.post(UNDO, {"periode": "2025-Q3"})
    _pay(logged_in, amount="21,00")
    assert "Huismus telde" not in _page(logged_in)
