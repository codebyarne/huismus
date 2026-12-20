# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An expense in a period whose VAT return the user recorded (issue #377;
product-owner agent 2026-11-29): Huismus asks "Toch opslaan" before a
change to what the return counted, and says nothing for a change that
doesn't count (a category, a description)."""

from datetime import UTC, date, datetime

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from huismus.business.models import Settings
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, VatRate
from huismus.reports.filing import file_return
from huismus.reports.periods import Period

pytestmark = pytest.mark.django_db

WARNING = "Je deed al aangifte over 3e kwartaal 2025."


@pytest.fixture(autouse=True)
def recorded_q3(client):
    settings = Settings.load()
    settings.kor_enabled = False
    settings.save()
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")


def _record():
    file_return(
        Period.parse("2025-Q3", today=date(2026, 1, 10)), now=datetime(2025, 10, 14, tzinfo=UTC)
    )


def _expense(day="2025-08-01"):
    return create_expense(
        [ExpenseLineInput("Laptop", 12100, 2100, None, VatRate.HIGH)],
        date=day,
        supplier="Acme BV",
    )


def _data(
    expense=None, *, day="2025-08-01", amount="121,00", vat="21,00", description="Laptop", **extra
):
    data = {
        "date": day,
        "supplier": "Acme BV",
        "description": "",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "1" if expense else "0",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-description": description,
        "lines-0-amount_cents": amount,
        "lines-0-vat_info_cents": vat,
        "lines-0-category": "",
        "lines-0-vat_rate": "21",
    }
    if expense:
        data["lines-0-id"] = str(expense.lines.get().pk)
    data.update(extra)
    return data


def _edit(client, expense, **changes):
    return client.post(
        reverse("expenses:edit", kwargs={"pk": expense.pk}), _data(expense, **changes)
    )


def test_an_expense_in_a_recorded_period_says_so(client):
    expense = _expense()
    _record()

    page = client.get(reverse("expenses:edit", kwargs={"pk": expense.pk})).content.decode()

    assert "Deze uitgave valt in je aangifte over 3e kwartaal 2025." in page
    assert "Verwijder je dit, dan klopt die aangifte niet meer." in page


def test_a_change_to_the_amount_asks_first(client):
    expense = _expense()
    _record()

    response = _edit(client, expense, amount="242,00", vat="42,00")

    assert response.status_code == 200
    assert WARNING in response.content.decode()
    assert 'name="toch_opslaan"' in response.content.decode()
    assert Expense.objects.get().amount_cents == 12100
    # Found by verify-e2e: no total of the saved lines under the new ones.
    assert 'class="amount">€\xa0121,00' not in response.content.decode()


def test_toch_opslaan_saves_it(client):
    expense = _expense()
    _record()

    data = _data(expense, amount="242,00", vat="42,00") | {"toch_opslaan": "1"}
    response = client.post(reverse("expenses:edit", kwargs={"pk": expense.pk}), data)

    assert response.status_code == 302
    assert Expense.objects.get().amount_cents == 24200


def test_a_description_saves_without_asking(client):
    expense = _expense()
    _record()

    assert _edit(client, expense, description="Laptop, zakelijk").status_code == 302


def test_moving_out_of_or_into_the_period_asks_first(client):
    expense = _expense()
    later = _expense(day="2025-11-03")
    _record()

    assert _edit(client, expense, day="2025-10-02").status_code == 200
    assert _edit(client, later, day="2025-09-30").status_code == 200


def test_a_new_expense_in_the_period_asks_first(client):
    _record()

    response = client.post(reverse("expenses:create"), _data())

    assert WARNING in response.content.decode()
    assert not Expense.objects.exists()


def test_outside_a_recorded_period_nothing_changes(client):
    expense = _expense(day="2025-11-03")
    _record()

    page = client.get(reverse("expenses:edit", kwargs={"pk": expense.pk})).content.decode()
    assert "valt in je aangifte" not in page
    assert _edit(client, expense, day="2025-11-03", amount="242,00", vat="42,00").status_code == 302


# Verwerken (issue #406): the same rule as the expense page.


def _to_check():
    expense = _expense()
    Expense.objects.filter(pk=expense.pk).update(needs_review=True)
    return expense


def _process_url(expense):
    return reverse("expenses:process_item", kwargs={"kind": "uitgave", "pk": expense.pk})


def test_verwerken_says_an_expense_is_in_a_recorded_period(client):
    expense = _to_check()
    _record()

    page = client.get(_process_url(expense)).content.decode()

    assert "Deze uitgave valt in je aangifte over 3e kwartaal 2025." in page


def test_klopt_with_a_change_it_counted_asks_first_in_verwerken(client):
    expense = _to_check()
    _record()

    data = _data(expense, amount="242,00", vat="42,00") | {"klopt": "1"}
    response = client.post(_process_url(expense), data)

    assert response.status_code == 200
    page = response.content.decode()
    assert WARNING in page
    assert 'name="toch_opslaan"' in page
    assert Expense.objects.get().amount_cents == 12100
    assert Expense.objects.get().needs_review


def test_toch_opslaan_in_verwerken_saves_it(client):
    expense = _to_check()
    _record()

    data = _data(expense, amount="242,00", vat="42,00") | {"klopt": "1", "toch_opslaan": "1"}
    response = client.post(_process_url(expense), data)

    assert response.status_code == 302
    assert Expense.objects.get().amount_cents == 24200
    assert not Expense.objects.get().needs_review


def test_klopt_without_a_change_saves_without_asking(client):
    expense = _to_check()
    _record()

    response = client.post(_process_url(expense), _data(expense) | {"klopt": "1"})

    assert response.status_code == 302
    assert not Expense.objects.get().needs_review


def test_a_receipt_saved_into_a_recorded_period_asks_first(client, settings, tmp_path):
    from django.core.files.base import ContentFile

    from huismus.core.models import Attachment

    settings.MEDIA_ROOT = tmp_path
    receipt = Attachment.objects.create(
        file=ContentFile(b"%PDF-1.4\n", name="bon.pdf"), kind="receipt", sha256="ab" * 32
    )
    _record()
    url = reverse("expenses:process_item", kwargs={"kind": "bonnetje", "pk": receipt.pk})

    response = client.post(url, _data())

    assert WARNING in response.content.decode()
    assert not Expense.objects.exists()
    assert client.post(url, _data() | {"toch_opslaan": "1"}).status_code == 302
    assert Expense.objects.get().attachments.get() == receipt


def test_under_the_kor_verwerken_says_nothing(client):
    expense = _to_check()
    _record()
    settings = Settings.load()
    settings.kor_enabled = True
    settings.save()

    assert "valt in je aangifte" not in client.get(_process_url(expense)).content.decode()
    data = _data(expense, amount="242,00", vat="42,00") | {"klopt": "1"}
    assert client.post(_process_url(expense), data).status_code == 302


def test_the_photo_page_asks_first_for_a_date_in_a_recorded_period(client, settings, tmp_path):
    """The phone's photo page makes a new expense from a receipt, as
    Verwerken does (product-owner agent 2026-11-29)."""
    from django.core.files.base import ContentFile

    from huismus.core.models import Attachment

    settings.MEDIA_ROOT = tmp_path
    receipt = Attachment.objects.create(
        file=ContentFile(b"%PDF-1.4\n", name="bon.pdf"), kind="receipt", sha256="cd" * 32
    )
    _record()
    url = reverse("expenses:photo", kwargs={"pk": receipt.pk})

    response = client.post(url, _data())

    assert response.status_code == 200
    assert WARNING in response.content.decode()
    assert 'name="toch_opslaan"' in response.content.decode()
    assert not Expense.objects.exists()
    assert client.post(url, _data() | {"toch_opslaan": "1"}).status_code == 302
    assert Expense.objects.get().attachments.get() == receipt


def test_which_work_a_line_is_for_counts_and_an_edit_keeps_it(client):
    # #282, SPEC.md M52: the choice decides how much VAT is input VAT, so
    # a change asks first; the form has no field for it yet and keeps it.
    from huismus.expenses.models import UsedFor
    from huismus.reports.filing import counted, expense_warning

    expense = _expense()
    _record()
    before = counted(expense)
    expense.lines.update(used_for=UsedFor.BOTH)

    assert expense_warning(before, counted(expense)) is not None

    assert _edit(client, expense, description="Laptop voor allebei").status_code == 302
    assert expense.lines.get().description == "Laptop voor allebei"
    assert expense.lines.get().used_for == UsedFor.BOTH


def test_with_exempt_work_each_line_asks_which_work_it_is_for(client):
    from huismus.business.models import Settings
    from huismus.expenses.models import UsedFor

    settings = Settings.load()
    settings.vat_mixed = True
    settings.save()
    expense = _expense()
    page = client.get(reverse("expenses:edit", kwargs={"pk": expense.pk})).content.decode()
    assert "Voor welk werk?" in page
    assert "Bij allebei trekt Huismus een deel van de btw af, naar je omzet." in page

    assert _edit(client, expense, **{"lines-0-used_for": UsedFor.EXEMPT}).status_code == 302
    assert expense.lines.get().used_for == UsedFor.EXEMPT
