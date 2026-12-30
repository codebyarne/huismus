# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Only a private account, no business account (SPEC.md M59; product-owner
agent 2026-12-30): what is entered from then on is stored as private, without
a tick. What was there stays as it was, and so do revenue, costs and VAT."""

from datetime import date

import pytest
from django.urls import reverse

from huismus.assistants.tools.documents import record_payment_tool
from huismus.bank import reading
from huismus.bank.models import BankTransaction, PrivateAccount
from huismus.business.models import Settings
from huismus.devices import intake
from huismus.documents.models import Payment
from huismus.expenses import adding
from huismus.expenses.models import Expense, ExpensePayment
from huismus.ledger import accounts
from huismus.ledger.journal import balances, journal
from huismus.reports.periods import Period
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.vat_return import compute_vat_return

from ..bank.test_reading import _camt, _invoice
from ..bank.test_reading import _settings as _bank_settings  # noqa: F401
from ..expenses.test_views import _lines, _login

pytestmark = pytest.mark.django_db

TICK = 'name="paid_privately"'
SWITCH = "Alleen een privérekening, geen zakelijke rekening"


def _switch(on=True):
    settings = Settings.load()
    settings.only_private_account = on
    settings.save()


def _data(ids=(), **extra):
    data = {"date": "2026-11-28", "supplier": "Boekhandel De Uil", "description": ""}
    data |= (
        _lines(("Vakboek", "39,95", "3,30", ""), ids=list(ids))
        if ids
        else _lines(("Vakboek", "39,95", "3,30", ""))
    )
    return data | {"lines-0-vat_rate": "9"} | extra


def _new(client, **extra):
    client.post(reverse("expenses:create"), _data(**extra))
    return Expense.objects.latest("pk")


def _edit(client, expense, **extra):
    url = reverse("expenses:edit", args=[expense.pk])
    client.post(url, _data(ids=[expense.lines.get().pk], **extra))
    expense.refresh_from_db()
    return expense


def _outgoing():
    reading.read_statement(
        "af.xml", _camt(("39.95", "Boekhandel De Uil", "boek")).replace(b"CRDT", b"DBIT")
    )
    return BankTransaction.objects.get()


def test_it_is_off_until_you_turn_it_on_under_bedrijf(client):
    _login(client)
    assert not Settings.load().only_private_account
    url = reverse("business:topic", args=["bedrijf"])
    page = client.get(url)
    assert SWITCH in page.content.decode()

    form = page.context["form"]
    data = {name: form[name].value() or "" for name in form.fields}
    client.post(url, data | {"only_private_account": "on"})
    assert Settings.load().only_private_account
    del data["only_private_account"]
    client.post(url, data)
    assert not Settings.load().only_private_account


def test_a_new_expense_has_no_tick_and_is_private(client):
    _login(client)
    _switch()
    assert TICK not in client.get(reverse("expenses:create")).content.decode()
    assert _new(client).paid_privately
    page = client.get(reverse("expenses:list") + "?jaar=alle").content.decode()
    assert "Boekhandel De Uil" in page and "Privé betaald" not in page


def test_a_photo_and_the_ai_connection_follow_it():
    _switch()
    line = adding.Line("Vakboek", "39,95", "3,30", None, vat_rate="9")
    saved = adding.add_expense(
        date="2026-11-28", supplier="Boekhandel De Uil", description="", lines=[line]
    )
    assert saved.paid_privately


def test_an_expense_from_a_phone_that_did_not_know_it_yet():
    _switch()
    data, _gone = intake.form_data(
        {
            "expense": {
                "date": "2026-11-28",
                "supplier": "Boekhandel De Uil",
                "paid_privately": False,
                "lines": [{"amount_cents": 3995, "vat_info_cents": 330, "vat_rate": "9"}],
            }
        }
    )
    form, formset = intake.bound_forms(data)
    assert form.is_valid() and formset.is_valid(), (form.errors, formset.errors)
    assert form.instance.paid_privately


def test_what_was_there_stays_and_can_still_be_ticked(client):
    _login(client)
    old = _new(client)
    _switch()
    assert TICK in client.get(reverse("expenses:edit", args=[old.pk])).content.decode()
    assert not _edit(client, old).paid_privately
    assert _edit(client, old, paid_privately="on").paid_privately
    # Right now, so nothing left to tick; saving again keeps it.
    assert TICK not in client.get(reverse("expenses:edit", args=[old.pk])).content.decode()
    assert _edit(client, old).paid_privately


def test_turning_it_off_changes_nothing_either(client):
    _login(client)
    _switch()
    expense = _new(client)
    _switch(False)
    expense.refresh_from_db()
    assert expense.paid_privately
    assert not _new(client).paid_privately


def test_still_to_pay_becomes_private_when_paid(client):
    _login(client)
    _switch()
    bill = _new(client, payment="te_betalen")
    assert bill.to_pay and not bill.paid_privately

    url = reverse("expenses:paid", args=[bill.pk])
    page = client.get(url).content.decode()
    assert 'name="privately"' not in page and "zakelijke rekening" not in page
    client.post(url, {"amount_cents": "39,95", "paid_on": "2026-12-01"})
    assert ExpensePayment.objects.get().privately
    card = client.get(reverse("expenses:edit", args=[bill.pk])).content.decode()
    assert "met de hand" in card


def test_still_to_pay_changed_to_paid_is_private(client):
    _login(client)
    _switch()
    bill = _new(client, payment="te_betalen")
    assert _edit(client, bill, payment="betaald").paid_privately


def test_an_expense_made_from_a_bank_line_follows_that_line(client):
    _login(client)
    line = _outgoing()  # read before: a business account
    _switch()
    client.post(reverse("expenses:create") + f"?afschrijving={line.pk}", _data())
    expense = Expense.objects.get()
    assert not expense.paid_privately
    assert expense.bank_line == line


def test_a_payment_by_hand_is_received_privately(client):
    _login(client)
    _switch()
    invoice = _invoice(121000)
    url = reverse("documents:edit", args=[invoice.pk])
    page = client.get(url).content.decode()
    options = page[page.index('name="method"') :].split("</select>")[0]
    assert "Privé ontvangen" not in page and "Contant" in options

    client.post(
        reverse("documents:payment_create", args=[invoice.pk]),
        {"paid_on": "2026-12-01", "amount_cents": "10,00", "method": "Overboeking", "note": ""},
    )
    assert Payment.objects.get().received_privately
    page = client.get(url).content.decode()
    assert "Overboeking" in page and "data-prive" not in page


def test_a_payment_through_the_ai_connection_too():
    _switch()
    invoice = _invoice(121000)
    record_payment_tool({"id": invoice.pk, "amount": "10,00", "paid_on": "2026-12-01"})
    assert Payment.objects.get().received_privately


def test_a_statement_of_an_unknown_account_is_a_private_account():
    _switch()
    line = _outgoing()
    assert PrivateAccount.objects.get().iban == line.account_iban


def test_an_account_read_before_stays_as_it_was():
    _outgoing()
    _switch()
    reading.read_statement("bij.xml", _camt(("12.00", "Klant", "iets anders")))
    assert not PrivateAccount.objects.exists()


@pytest.mark.parametrize("kor", [True, False])
def test_only_the_other_side_of_the_booking_changes(client, kor):
    """Revenue, costs, VAT and profit are the same with it on and off."""
    _login(client)
    settings = Settings.load()
    settings.kor_enabled, settings.kor_text = kor, "Vrijgesteld van btw." if kor else ""
    settings.save()
    year = Period("year", 2026, 0, date(2026, 12, 31))
    invoice = _invoice(121000)
    seen = {}
    for on in (False, True):
        _switch(on)
        _new(client)
        client.post(
            reverse("documents:payment_create", args=[invoice.pk]),
            {"paid_on": "2026-12-01", "amount_cents": "10,00", "method": "Contant", "note": ""},
        )
        seen[on] = (
            compute_profit_and_loss(2026),
            compute_vat_return(year),
            balances(journal(date(2026, 1, 1), date(2026, 12, 31))),
        )
        Expense.objects.all().delete()
        Payment.objects.all().delete()

    assert seen[False][:2] == seen[True][:2]
    off, on = seen[False][2], seen[True][2]
    assert on[accounts.PRIVATE_DEPOSITS] == -3995 and on[accounts.PRIVATE_WITHDRAWALS] == 1000
    assert not on.get(accounts.BANK)
    own = {accounts.BANK, accounts.PRIVATE_DEPOSITS, accounts.PRIVATE_WITHDRAWALS}
    assert {k: v for k, v in off.items() if k not in own} == {
        k: v for k, v in on.items() if k not in own
    }
