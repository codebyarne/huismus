# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rapporten › Investeringen (#124): the schedule of a year."""

from datetime import date

import pytest
from django.urls import reverse

from huismus.expenses.models import AssetKind
from huismus.reports.assets import compute_asset_schedule
from huismus.reports.profit_and_loss import compute_profit_and_loss

from ..export.test_xaf import _set_no_vat
from ..ledger.test_assets import _laptop

pytestmark = pytest.mark.django_db


def test_the_year_it_was_bought_and_the_year_after():
    _set_no_vat(False)
    _laptop()
    first, second = compute_asset_schedule(2026), compute_asset_schedule(2027)
    row = first.rows[0]
    assert (row.opening_cents, row.bought_cents, row.depreciation_cents, row.closing_cents) == (
        None,
        148_000,
        24_667,
        123_333,
    )
    row = second.rows[0]
    assert (row.opening_cents, row.bought_cents, row.depreciation_cents) == (123_333, None, 29_600)
    assert row.closing_cents == 123_333 - 29_600


def test_the_depreciation_is_the_statements():
    _set_no_vat(True)
    _laptop()
    _laptop(kind=AssetKind.GOODWILL, years=10, day=date(2026, 7, 1))
    for year in (2026, 2027, 2031):
        assert compute_asset_schedule(year).depreciation_cents == (
            compute_profit_and_loss(year).depreciation_cents
        )


def test_written_off_before_the_year_it_is_not_there():
    _set_no_vat(False)
    _laptop(years=1, day=date(2026, 1, 1))
    assert compute_asset_schedule(2026).rows
    assert not compute_asset_schedule(2027).rows


def test_the_page_the_tab_and_the_csv(admin_client):
    _set_no_vat(False)
    # The tab is always there (owner 2026-12-19): where you start.
    assert "Investeringen" in admin_client.get(reverse("reports:year_overview")).content.decode()
    _laptop()
    page = admin_client.get(reverse("reports:assets"), {"jaar": "2026"}).content.decode()
    assert "Laptop met scherm" in page and "246,67" in page
    assert "Investeringen" in admin_client.get(reverse("reports:year_overview")).content.decode()
    empty = admin_client.get(reverse("reports:assets"), {"jaar": "2024"}).content.decode()
    assert "In 2024 had je geen investeringen." in empty
    csv = admin_client.get(reverse("reports:assets_csv"), {"jaar": "2026"})
    assert "investeringen-2026.csv" in csv["Content-Disposition"]
    assert (
        "Laptop met scherm;Inventaris;2026-03-04;5;1480,00;;1480,00;246,67;1233,33"
        in csv.content.decode()
    )


def test_expenses_from_450_without_an_investment_are_offered(admin_client):
    from huismus.expenses.lines import ExpenseLineInput, create_expense
    from huismus.expenses.models import VatRate
    from huismus.reports.assets import candidates

    _set_no_vat(False)
    _laptop()  # an investment already: not offered
    big = create_expense(
        [ExpenseLineInput("Bureau", 60_500, 10_500, None, VatRate.HIGH)], date=date(2026, 5, 1)
    )
    # € 544,50 with VAT is € 450 without: offered; less is not.
    edge = create_expense(
        [ExpenseLineInput("Stoel", 54_450, 9_450, None, VatRate.HIGH)], date=date(2026, 5, 2)
    )
    create_expense(
        [ExpenseLineInput("Lamp", 54_329, 9_429, None, VatRate.HIGH)], date=date(2026, 5, 3)
    )
    assert [c.expense for c in candidates(2026)] == [big, edge]
    page = admin_client.get(reverse("reports:assets"), {"jaar": "2026"}).content.decode()
    assert "Mogelijke investeringen" in page
    assert reverse("expenses:asset", args=[big.pk, big.lines.get().pk]) in page
