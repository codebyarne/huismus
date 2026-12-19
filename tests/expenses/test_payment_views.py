# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The block Betaling, the card on an expense still to pay, and Betaald
(#398, part 1; design docs/design/ronde-398-nog-te-betalen/, product-owner
agent 2026-12-18)."""

from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.expenses import payment
from huismus.expenses.models import Expense

from .test_payment import _bank_line, _expense
from .test_views import _lines, _login

pytestmark = pytest.mark.django_db


def _post_new(client, **extra):
    data = {"date": "2026-12-16", "supplier": "Drukkerij Van Wijk", "description": ""}
    data |= _lines(("Flyers", "412,50", "0,00", "")) | {"lines-0-vat_rate": "0"}
    data |= extra
    return client.post(reverse("expenses:create"), data)


def test_a_new_expense_has_the_block_with_already_paid_chosen(client):
    _login(client)
    page = client.get(reverse("expenses:create")).content.decode()

    assert "<h2>Betaling</h2>" in page
    assert 'value="betaald" checked' in page
    assert "Vervaldatum" in page and "Privé betaald" in page


def test_still_to_pay_with_a_due_date(client):
    _login(client)
    _post_new(client, payment="te_betalen", due_date="2027-01-15")

    expense = Expense.objects.get()
    assert expense.to_pay and expense.due_date == date(2027, 1, 15)
    assert not expense.paid_privately


def test_already_paid_keeps_no_due_date(client):
    _login(client)
    _post_new(client, payment="betaald", due_date="2027-01-15", paid_privately="on")

    expense = Expense.objects.get()
    assert not expense.to_pay and expense.due_date is None and expense.paid_privately


def test_still_to_pay_and_paid_privately_is_refused(client):
    _login(client)
    response = _post_new(client, payment="te_betalen", paid_privately="on")

    assert "Privé betaald hoort bij Al betaald." in response.content.decode()
    assert not Expense.objects.exists()


def test_back_to_already_paid_forgets_paid_by_hand(client):
    _login(client)
    expense = _expense(to_pay=True, due_date=date(2027, 1, 15), paid_on=date(2026, 12, 18))
    data = {"date": "2026-12-01", "supplier": expense.supplier, "description": ""}
    line = expense.lines.get()
    data |= _lines(("Flyers", "412,50", "0,00", ""), ids=(line.pk,))
    data |= {"lines-0-vat_rate": "0", "lines-0-id": str(line.pk), "payment": "betaald"}

    client.post(reverse("expenses:edit", args=[expense.pk]), data)

    expense.refresh_from_db()
    assert (expense.to_pay, expense.due_date) == (False, None)
    assert not expense.payments.exists()


def test_the_card_open_late_and_paid(client):
    _login(client)
    today = timezone.localdate()
    open_one = _expense(to_pay=True, due_date=today + timedelta(days=3))
    late = _expense(to_pay=True, due_date=today - timedelta(days=1))
    without = _expense(to_pay=True)

    page = client.get(reverse("expenses:edit", args=[open_one.pk])).content.decode()
    assert "Nog te betalen, uiterlijk" in page and "Te laat" not in page
    assert 'id="betaald-knop"' in page and 'id="betaald-dialoog"' in page

    page = client.get(reverse("expenses:edit", args=[late.pk])).content.decode()
    assert '<span class="pill pill-overdue">Te laat</span>' in page

    page = client.get(reverse("expenses:edit", args=[without.pk])).content.decode()
    assert "<strong>Nog te betalen</strong>" in page


def test_no_card_on_an_expense_paid_at_once(client):
    _login(client)
    expense = _expense()

    page = client.get(reverse("expenses:edit", args=[expense.pk])).content.decode()

    assert 'id="nog-te-betalen"' not in page


def test_betaald_without_js_is_a_page_and_saves(client):
    _login(client)
    expense = _expense(to_pay=True)

    page = client.get(reverse("expenses:paid", args=[expense.pk])).content.decode()
    assert "Uitgave betaald" in page and "Betaald op" in page

    response = client.post(
        reverse("expenses:paid", args=[expense.pk]), {"paid_on": "2026-12-17", "privately": "on"}
    )

    assert response.status_code == 302
    expense.refresh_from_db()
    paid = expense.payments.get()
    assert paid.paid_on == date(2026, 12, 17) and paid.privately
    page = client.get(reverse("expenses:edit", args=[expense.pk])).content.decode()
    assert "Betaald op 17" in page and "met de hand" not in page and "Terugdraaien" in page


def test_terugdraaien_opens_it_again(client):
    _login(client)
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 17), privately=True)

    client.post(reverse("expenses:paid_undo", args=[expense.pk]))

    expense.refresh_from_db()
    assert not expense.payments.exists()


def test_betaald_is_not_there_for_an_expense_paid_at_once_or_by_bank(client):
    _login(client)
    at_once = _expense()
    by_bank = _expense(to_pay=True)
    _bank_line(by_bank, date(2026, 12, 5))

    for expense in (at_once, by_bank):
        assert client.get(reverse("expenses:paid", args=[expense.pk])).status_code == 404
        assert client.post(reverse("expenses:paid_undo", args=[expense.pk])).status_code == 404


def test_an_expense_paid_by_bank_shows_afgeschreven_not_the_card(client):
    _login(client)
    expense = _expense(to_pay=True)
    _bank_line(expense, date(2026, 12, 5))

    page = client.get(reverse("expenses:edit", args=[expense.pk])).content.decode()

    assert 'id="afgeschreven"' in page and 'id="nog-te-betalen"' not in page
    assert "<h2>Betaling</h2>" not in page


def test_the_list_shows_open_and_late_and_the_choice(client):
    _login(client)
    today = timezone.localdate()
    _expense(day=today, supplier="Drukkerij Van Wijk", to_pay=True)
    _expense(day=today, supplier="Hosting Noord", to_pay=True, due_date=today - timedelta(days=1))
    _expense(day=today, supplier="Treinkaartje")

    page = client.get(reverse("expenses:list")).content.decode()

    assert '<span class="pill pill-unpaid">Open</span>' in page
    assert '<span class="pill pill-overdue">Te laat</span>' in page
    assert 'id="betaling-keuze"' in page


def test_no_choice_while_nothing_is_to_pay(client):
    _login(client)
    _expense()

    assert 'id="betaling-keuze"' not in client.get(reverse("expenses:list")).content.decode()


def test_nog_te_betalen_looks_at_every_year(client):
    _login(client)
    last_year = _expense(day=date(2020, 5, 1), supplier="Oude rekening", to_pay=True)
    _expense(supplier="Al betaald")

    page = client.get(reverse("expenses:list") + "?betaling=open").content.decode()

    assert "Oude rekening" in page and "Al betaald" not in page
    assert 'id="filter-nog-te-betalen"' in page
    assert last_year.supplier in page


def test_all_paid_says_so(client):
    _login(client)
    _expense(to_pay=True, paid_on=date(2026, 12, 5))

    page = client.get(reverse("expenses:list") + "?betaling=open").content.decode()

    assert 'id="alles-betaald"' in page and "Je hebt geen uitgaven meer" in page
    assert 'id="betaling-keuze"' in page


def test_te_doen_has_one_row_after_the_overdue_invoices():
    from huismus.overview.dashboard import outstanding_invoices
    from huismus.overview.todo import current_todo

    from ..overview.test_todo import TODAY, _overdue

    _overdue(3)
    _expense(to_pay=True, due_date=TODAY - timedelta(days=2), cents=6050)
    _expense(to_pay=True, cents=2000)

    todo = current_todo(TODAY, outstanding_invoices())

    assert [item.kind for item in todo.items] == ["te-laat", "betalen"]
    item = todo.items[1]
    assert (item.title, item.detail) == ("2 uitgaven betalen", "€\xa080,50 · 1 te laat")
    assert item.action_url == reverse("expenses:list") + "?betaling=open"
    assert item.is_late and item.icon == "euro"
    assert todo.count == 3


def test_te_doen_is_quiet_when_nothing_is_late():
    from huismus.overview.todo import current_todo

    from ..overview.test_todo import TODAY

    _expense(to_pay=True, cents=2000)

    (item,) = current_todo(TODAY, {"overdue": []}).items

    assert (item.title, item.detail, item.is_late) == ("1 uitgave betalen", "€\xa020,00", False)


def test_after_a_form_error_the_card_shows_the_expense_as_stored(client):
    _login(client)
    expense = _expense()
    data = {"date": "", "supplier": expense.supplier, "description": ""}
    line = expense.lines.get()
    data |= _lines(("Flyers", "412,50", "0,00", ""), ids=(line.pk,))
    data |= {"lines-0-vat_rate": "0", "lines-0-id": str(line.pk), "payment": "te_betalen"}

    page = client.post(reverse("expenses:edit", args=[expense.pk]), data).content.decode()

    # The date is missing, so nothing was saved: no card for a choice not kept.
    assert 'id="nog-te-betalen"' not in page
    expense.refresh_from_db()
    assert not expense.to_pay


def test_verwerken_has_the_block(client):
    _login(client)
    expense = _expense(needs_review=True)

    url = reverse("expenses:process_item", args=["uitgave", expense.pk])
    page = client.get(url).content.decode()

    assert "<h2>Betaling</h2>" in page and 'value="te_betalen"' in page


def test_a_new_amount_is_the_amount_of_its_payment(client):
    _login(client)
    expense = _expense(to_pay=True, paid_on=date(2026, 12, 18))
    data = {"date": "2026-12-01", "supplier": expense.supplier, "description": ""}
    line = expense.lines.get()
    data |= _lines(("Flyers", "500,00", "0,00", ""), ids=(line.pk,))
    data |= {"lines-0-vat_rate": "0", "lines-0-id": str(line.pk), "payment": "te_betalen"}

    client.post(reverse("expenses:edit", args=[expense.pk]), data)

    assert expense.payments.get().amount_cents == 50000


def test_the_list_says_privé_betaald_for_a_bill_paid_privately(client):
    _login(client)
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 17), privately=True)

    page = client.get(reverse("expenses:list") + "?jaar=alle").content.decode()

    assert '<span class="pill no-dot">Privé betaald</span>' in page
