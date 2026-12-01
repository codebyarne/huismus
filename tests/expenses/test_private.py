# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Privé betaald on an expense, and Privé ontvangen on a payment (#160,
part 2; design docs/design/ronde-160-prive-deel-2/, product-owner agent
2026-12-01)."""

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.bank import reading
from huismus.bank.models import BankTransaction
from huismus.documents.models import Payment
from huismus.expenses.models import Expense

from ..bank.test_reading import _camt, _invoice
from ..bank.test_reading import _settings as _bank_settings  # noqa: F401
from .test_views import _lines, _login

pytestmark = pytest.mark.django_db

LABEL = "Privé betaald"
HELP = (
    "Met je eigen geld, niet van de zakelijke rekening. Huismus zoekt er dan geen afschrijving bij."
)


def _post_new(client, **extra):
    data = {"date": "2026-11-28", "supplier": "Boekhandel De Uil", "description": ""}
    data |= _lines(("Vakboek", "39,95", "3,30", "")) | {"lines-0-vat_rate": "9"}
    data |= extra
    return client.post(reverse("expenses:create"), data)


def test_a_new_expense_offers_paid_privately(client):
    _login(client)
    page = client.get(reverse("expenses:create")).content.decode()
    assert LABEL in page and HELP in page


def test_ticking_it_saves_it_and_the_list_shows_it(client):
    _login(client)
    _post_new(client, paid_privately="on")

    expense = Expense.objects.get()
    assert expense.paid_privately
    expense.date = timezone.localdate()
    expense.save()
    page = client.get(reverse("expenses:list")).content.decode()
    assert '<span class="pill no-dot">Privé betaald</span>' in page


def test_without_it_the_expense_is_not_private(client):
    _login(client)
    _post_new(client)
    assert not Expense.objects.get().paid_privately


def test_an_expense_on_a_bank_line_has_no_tick_and_ignores_one(client):
    _login(client)
    _post_new(client)
    expense = Expense.objects.get()
    reading.read_statement(
        "af.xml", _camt(("39.95", "Boekhandel De Uil", "boek")).replace(b"CRDT", b"DBIT")
    )
    line = BankTransaction.objects.get()
    reading.link_expense(line, expense)

    url = reverse("expenses:edit", args=[expense.pk])
    assert LABEL not in client.get(url).content.decode()
    data = {"date": "2026-11-28", "supplier": "Boekhandel De Uil", "description": ""}
    data |= _lines(("Vakboek", "39,95", "3,30", ""), ids=[expense.lines.get().pk])
    data |= {"lines-0-vat_rate": "9"}
    client.post(url, data | {"paid_privately": "on"})

    expense.refresh_from_db()
    assert not expense.paid_privately


def test_an_expense_made_from_a_bank_line_has_no_tick(client):
    _login(client)
    reading.read_statement(
        "af.xml", _camt(("39.95", "Boekhandel De Uil", "boek")).replace(b"CRDT", b"DBIT")
    )
    line = BankTransaction.objects.get()
    page = client.get(reverse("expenses:create") + f"?afschrijving={line.pk}").content.decode()
    assert LABEL not in page


def test_bank_stops_proposing_an_expense_once_it_is_paid_privately(client):
    """Ticked meanwhile: the proposal goes. Unticked: it may come back."""
    from huismus.bank.views import to_do_and_unknown

    _login(client)
    _post_new(client)
    expense = Expense.objects.get()
    reading.read_statement(
        "af.xml",
        _camt(("39.95", "Boekhandel De Uil", "boek")).replace(b"CRDT", b"DBIT"),
    )
    line = BankTransaction.objects.get()
    line.state, line.proposed_expense = BankTransaction.State.PROPOSED, expense
    line.save()

    Expense.objects.filter(pk=expense.pk).update(paid_privately=True)
    to_do, unknown = to_do_and_unknown()
    assert all(item.proposal is None for item in to_do + unknown)
    assert all(expense.pk not in [c.pk for c in item.choices] for item in to_do + unknown)

    Expense.objects.filter(pk=expense.pk).update(paid_privately=False)
    to_do, _unknown = to_do_and_unknown()
    assert any(item.proposal and item.proposal.pk == expense.pk for item in to_do)


def test_received_privately_is_a_choice_before_anders(client):
    _login(client)
    invoice = _invoice(121000)
    page = client.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
    options = page[page.index('name="method"') :].split("</select>")[0]
    assert options.index("Privé ontvangen") < options.index("Anders")
    # Cash you kept counts as received privately too (#160, part 4).
    assert "Kreeg je het geld contant en hield je het zelf" in page


def test_choosing_it_records_a_payment_received_privately(client):
    _login(client)
    invoice = _invoice(121000)

    client.post(
        reverse("documents:payment_create", kwargs={"pk": invoice.pk}),
        {"paid_on": "2026-12-01", "amount_cents": "1210,00", "method": "Privé", "note": ""},
    )

    payment = Payment.objects.get()
    assert payment.received_privately
    page = client.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
    assert "1 dec 2026 · <span data-prive>Privé ontvangen</span>" in page


def test_another_method_is_not_received_privately(client):
    _login(client)
    invoice = _invoice(121000)
    client.post(
        reverse("documents:payment_create", kwargs={"pk": invoice.pk}),
        {"paid_on": "2026-12-01", "amount_cents": "1210,00", "method": "Contant", "note": ""},
    )
    assert not Payment.objects.get().received_privately


def test_in_english(client):
    _login(client)
    client.cookies["django_language"] = "en"
    page = client.get(reverse("expenses:create")).content.decode()
    assert "Paid privately" in page
    assert "Huismus then won&#x27;t look for it in your bank statement." in page
    invoice = _invoice(121000)
    page = client.get(reverse("documents:edit", args=[invoice.pk])).content.decode()
    assert "Received privately" in page
    assert "Paid in cash and kept it yourself, or paid into your own account?" in page


def test_the_ai_connection_cannot_record_a_payment_privately():
    """Only the page offers Privé ontvangen; the AI connection builds the same
    form, where "Privé" is not a valid choice (#160, review)."""
    from huismus.documents.forms import PaymentForm

    data = {"paid_on": "2026-12-01", "amount_cents": "10,00", "method": "Privé", "note": ""}
    assert not PaymentForm(data).is_valid()
    assert PaymentForm(data, on_page=True).is_valid()


def test_linking_an_expense_paid_privately_to_a_bank_line_is_refused():
    paid = Expense.objects.create(
        date=timezone.localdate(), supplier="Boekhandel", amount_cents=3995, paid_privately=True
    )
    reading.read_statement(
        "af.xml", _camt(("39.95", "Boekhandel", "boek")).replace(b"CRDT", b"DBIT")
    )
    with pytest.raises(reading.BookingRefused):
        reading.link_expense(BankTransaction.objects.get(), paid)


def test_verwerken_offers_paid_privately(client):
    from huismus.expenses.models import Expense as E

    _login(client)
    E.objects.create(
        date=timezone.localdate(), supplier="Winkel", amount_cents=0, needs_review=True
    )
    page = client.get(reverse("expenses:process"), follow=True).content.decode()
    assert LABEL in page and HELP in page
