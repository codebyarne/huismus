# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page Investering and the expense with an investment (#124)."""

from datetime import date

import pytest
from django.urls import reverse

from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Asset, VatRate

from ..export.test_xaf import _set_no_vat

pytestmark = pytest.mark.django_db


@pytest.fixture
def expense():
    _set_no_vat(False)
    return create_expense(
        [
            ExpenseLineInput("Laptop", 145_200, 25_200, None, VatRate.HIGH),
            ExpenseLineInput("Scherm", 33_880, 5_880, None, VatRate.HIGH),
            ExpenseLineInput("Kabel", 2_420, 420, None, VatRate.HIGH),
        ],
        date=date(2026, 3, 4),
        supplier="Winkel",
    )


def _lines(expense):
    return list(expense.lines.order_by("position"))


def _post(client, expense, line, **data):
    url = reverse("expenses:asset", args=[expense.pk, line.pk])
    fields = {
        "name": "Laptop met scherm",
        "kind": "inventory",
        "in_use_from": "2026-03-04",
        "life_years": "5",
        "residual_cents": "0",
    }
    fields.update(data)
    return client.post(url, fields)


def test_the_page_shows_the_cost_without_vat_and_the_other_lines(admin_client, expense):
    laptop = _lines(expense)[0]
    page = admin_client.get(reverse("expenses:asset", args=[expense.pk, laptop.pk]))
    html = page.content.decode()
    assert "1.200,00" in html and "zonder btw" in html
    assert "Scherm" in html and "Kabel" in html
    assert "Onder € 450" not in html


def test_two_lines_become_one_investment(admin_client, expense):
    laptop, screen, cable = _lines(expense)
    response = _post(admin_client, expense, laptop, lines=[screen.pk])
    assert response.status_code == 302
    asset = Asset.objects.get()
    assert set(asset.lines.values_list("pk", flat=True)) == {laptop.pk, screen.pk}


def test_under_450_is_a_hint_not_an_error(admin_client, expense):
    cable = _lines(expense)[2]
    page = admin_client.get(reverse("expenses:asset", args=[expense.pk, cable.pk]))
    assert "Onder € 450" in page.content.decode()
    assert _post(admin_client, expense, cable, life_years="5").status_code == 302


@pytest.mark.parametrize(
    ("years", "kind", "ok"),
    [
        ("5", "inventory", True),
        ("4", "inventory", False),
        ("10", "goodwill", True),
        ("9", "goodwill", False),
        ("0", "inventory", False),
    ],
)
def test_at_most_20_percent_a_year_and_10_for_goodwill(admin_client, expense, years, kind, ok):
    laptop = _lines(expense)[0]
    response = _post(admin_client, expense, laptop, life_years=years, kind=kind)
    assert (response.status_code == 302) is ok
    assert Asset.objects.exists() is ok


def test_the_residual_value_is_below_the_cost(admin_client, expense):
    laptop = _lines(expense)[0]
    response = _post(admin_client, expense, laptop, residual_cents="1.200,00")
    assert "De restwaarde moet lager zijn" in response.content.decode()
    assert (
        _post(admin_client, expense, laptop, residual_cents="300,00", life_years="4").status_code
        == 302
    )


def test_a_line_of_another_investment_is_not_offered(admin_client, expense):
    laptop, screen, cable = _lines(expense)
    _post(admin_client, expense, cable, name="Kabel")
    page = admin_client.get(reverse("expenses:asset", args=[expense.pk, laptop.pk]))
    assert "Kabel" not in page.content.decode()


def test_not_an_investment_any_more_frees_the_lines(admin_client, expense):
    laptop = _lines(expense)[0]
    _post(admin_client, expense, laptop)
    asset = Asset.objects.get()
    admin_client.post(reverse("expenses:asset_delete", args=[expense.pk, asset.pk]))
    assert not Asset.objects.exists()
    assert not expense.lines.filter(asset__isnull=False).exists()


def test_deleting_the_expense_is_refused_while_it_has_an_investment(admin_client, expense):
    _post(admin_client, expense, _lines(expense)[0])
    admin_client.post(reverse("expenses:delete", args=[expense.pk]))
    assert expense.__class__.objects.filter(pk=expense.pk).exists()


def _edit_data(expense, **changes):
    """The expense form as the page posts it, with `changes`."""
    lines = _lines(expense)
    data = {
        "date": "2026-03-04",
        "supplier": "Winkel",
        "description": "",
        "payment": "betaald",
        "lines-TOTAL_FORMS": str(len(lines)),
        "lines-INITIAL_FORMS": str(len(lines)),
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
    }
    for i, line in enumerate(lines):
        data |= {
            f"lines-{i}-id": str(line.pk),
            f"lines-{i}-description": line.description,
            f"lines-{i}-amount_cents": f"{line.amount_cents / 100:.2f}".replace(".", ","),
            f"lines-{i}-vat_info_cents": f"{line.vat_info_cents / 100:.2f}".replace(".", ","),
            f"lines-{i}-vat_rate": line.vat_rate,
            f"lines-{i}-category": "",
        }
    data.update(changes)
    return data


def test_as_an_investment_saves_the_expense_first_then_opens_the_page(admin_client, expense):
    laptop = _lines(expense)[0]
    data = _edit_data(expense, supplier="Andere winkel", investering=str(laptop.pk))
    response = admin_client.post(reverse("expenses:edit", args=[expense.pk]), data)
    expense.refresh_from_db()
    assert expense.supplier == "Andere winkel"
    new_laptop = _lines(expense)[0]
    assert response.url == reverse("expenses:asset", args=[expense.pk, new_laptop.pk])


def test_editing_the_expense_keeps_the_investment(admin_client, expense):
    laptop, screen, _cable = _lines(expense)
    _post(admin_client, expense, laptop, lines=[screen.pk])
    data = _edit_data(
        expense, **{"lines-0-amount_cents": "1.500,00", "lines-0-vat_info_cents": "260,33"}
    )
    admin_client.post(reverse("expenses:edit", args=[expense.pk]), data)
    asset = Asset.objects.get()
    assert [line.description for line in asset.lines.order_by("position")] == ["Laptop", "Scherm"]


def test_a_line_of_an_investment_is_not_deleted(admin_client, expense):
    laptop = _lines(expense)[0]
    _post(admin_client, expense, laptop)
    data = _edit_data(expense, **{"lines-0-DELETE": "on"})
    response = admin_client.post(reverse("expenses:edit", args=[expense.pk]), data)
    assert "Klik eerst op Geen investering meer" in response.content.decode()
    assert expense.lines.count() == 3


def test_adding_a_line_keeps_the_investment(admin_client, expense):
    laptop, screen, _cable = _lines(expense)
    _post(admin_client, expense, laptop, lines=[screen.pk])
    data = _edit_data(expense)
    data |= {
        "lines-TOTAL_FORMS": "4",
        "lines-3-id": "",
        "lines-3-description": "Muis",
        "lines-3-amount_cents": "12,10",
        "lines-3-vat_info_cents": "2,10",
        "lines-3-vat_rate": VatRate.HIGH,
        "lines-3-category": "",
    }
    admin_client.post(reverse("expenses:edit", args=[expense.pk]), data)
    assert expense.lines.count() == 4
    asset = Asset.objects.get()
    assert sorted(line.description for line in asset.lines.all()) == ["Laptop", "Scherm"]


def test_a_new_receipt_keeps_the_investment(admin_client, expense):
    from django.core.files.uploadedfile import SimpleUploadedFile

    _post(admin_client, expense, _lines(expense)[0])
    pdf = SimpleUploadedFile("bon.pdf", b"%PDF-1.4\n%%EOF\n", content_type="application/pdf")
    admin_client.post(reverse("expenses:receipt_upload", args=[expense.pk]), {"file": pdf})
    assert Asset.objects.get().lines.count() == 1


def test_zero_years_is_refused_as_too_few(admin_client, expense):
    response = _post(admin_client, expense, _lines(expense)[0], life_years="0")
    assert response.status_code == 200
    assert "20%" not in response.content.decode().split("Gebruiksduur in jaren")[1][:400]
    assert not Asset.objects.exists()


def test_a_viewer_sees_the_investment_without_buttons(admin_client, expense, monkeypatch):
    from types import SimpleNamespace

    from huismus.expenses import views

    _post(admin_client, expense, _lines(expense)[0])
    # What the page shows a viewer; the middleware's own refusal is tested in tests/devices.
    monkeypatch.setattr(views, "device_identity", SimpleNamespace(is_viewer=lambda: True))
    html = admin_client.get(reverse("expenses:edit", args=[expense.pk])).content.decode()
    assert "Investering: Laptop met scherm, 5 jaar" in html
    assert "Geen investering meer" not in html and "Maak er een investering van" not in html


def test_the_ai_connection_cannot_delete_an_expense_with_an_investment(admin_client, expense):
    from huismus.assistants.tools.base import ToolError
    from huismus.assistants.tools.expenses import delete_expense_tool

    _post(admin_client, expense, _lines(expense)[0])
    with pytest.raises(ToolError, match="Geen investering meer"):
        delete_expense_tool({"id": expense.pk})
    assert expense.__class__.objects.filter(pk=expense.pk).exists()


def test_the_link_at_a_line_only_from_450(admin_client, expense):
    small = create_expense(
        [ExpenseLineInput("Muis", 2_420, 420, None, VatRate.HIGH)], date=date(2026, 3, 4)
    )
    assert (
        "Maak er een investering van"
        in admin_client.get(reverse("expenses:edit", args=[expense.pk])).content.decode()
    )
    assert (
        "Maak er een investering van"
        not in admin_client.get(reverse("expenses:edit", args=[small.pk])).content.decode()
    )
