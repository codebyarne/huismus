# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Investments in the ledger (#124): the lines of an investment book on
its asset account instead of costs, and every month of its plan books
depreciation against what is written off so far."""

from datetime import date

import pytest

from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Asset, AssetKind, VatRate
from huismus.ledger.accounts import ASSET_ACCOUNTS, chart
from huismus.ledger.costs import asset_cost_cents
from huismus.ledger.journal import balances, journal, year_journal
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.year_overview import compute_year_overview

from ..export.test_xaf import _set_no_vat

pytestmark = pytest.mark.django_db
INVENTORY = ASSET_ACCOUNTS[AssetKind.INVENTORY]


def _laptop(kind=AssetKind.INVENTORY, years=5, residual=0, day=date(2026, 3, 4)):
    """A laptop and a screen as one investment, and a cable as costs."""
    expense = create_expense(
        [
            ExpenseLineInput("Laptop", 145_200, 25_200, None, VatRate.HIGH),
            ExpenseLineInput("Scherm", 33_880, 5_880, None, VatRate.HIGH),
            ExpenseLineInput("Kabel", 2_420, 420, None, VatRate.HIGH),
        ],
        date=day,
        supplier="Winkel",
    )
    asset = Asset.objects.create(
        expense=expense,
        name="Laptop met scherm",
        kind=kind,
        in_use_from=day,
        life_years=years,
        residual_cents=residual,
    )
    expense.lines.filter(description__in=["Laptop", "Scherm"]).update(asset=asset)
    return expense, asset


@pytest.mark.parametrize("kor", [False, True])
def test_the_cost_is_what_the_ledger_books_for_its_lines(kor):
    _set_no_vat(kor)
    _expense, asset = _laptop()
    # Without the KOR without VAT, with the KOR with (section 9).
    assert asset_cost_cents(asset) == (148_000 if not kor else 179_080)


def test_the_lines_book_on_the_asset_account_not_on_costs():
    _set_no_vat(False)
    _laptop()
    purchase = [t for t in year_journal(2026) if t.journal == "IK"][0]
    on_asset = sum(line.cents for line in purchase.lines if line.account == INVENTORY.cost)
    assert on_asset == 148_000


def test_every_month_books_depreciation_and_the_year_adds_up():
    _set_no_vat(False)
    _laptop()
    totals = balances(year_journal(2026))
    # March to December: 10 of 60 months of € 1.480.
    assert totals[INVENTORY.depreciation] == 24_667
    assert totals[INVENTORY.written_off] == -24_667
    months = [t for t in year_journal(2026) if t.journal == "MEM"]
    assert [t.day for t in months] == [
        date(2026, m + 1, 1) - date.resolution for m in range(3, 12)
    ] + [date(2026, 12, 31)]


def test_after_the_last_month_nothing_is_booked_and_the_whole_plan_adds_up():
    _set_no_vat(False)
    _laptop(years=1, residual=10_000)
    totals = balances(journal(date(2026, 1, 1), date(2030, 12, 31)))
    assert totals[INVENTORY.depreciation] == 138_000
    assert totals[INVENTORY.cost] + totals[INVENTORY.written_off] == 10_000


def test_goodwill_has_its_own_accounts():
    _set_no_vat(False)
    _laptop(kind=AssetKind.GOODWILL, years=10)
    totals = balances(year_journal(2026))
    assert ASSET_ACCOUNTS[AssetKind.GOODWILL].cost in totals
    assert INVENTORY.cost not in totals


def test_every_booking_closes_and_is_on_the_chart():
    _set_no_vat(False)
    _laptop()
    numbers = {account.number for account in chart()}
    for transaction in year_journal(2026):
        assert sum(line.cents for line in transaction.lines) == 0
        assert {line.account for line in transaction.lines} <= numbers


@pytest.mark.parametrize("kor", [False, True])
def test_the_profit_counts_the_depreciation_not_the_purchase(kor):
    _set_no_vat(kor)
    _laptop()
    statement = compute_profit_and_loss(2026)
    overview = compute_year_overview(2026)
    cable = 2_000 if not kor else 2_420
    assert statement.depreciation_cents == (24_667 if not kor else 29_847)
    assert statement.costs_cents == cable
    assert statement.profit_cents == -cable - statement.depreciation_cents
    assert overview.profit_cents == statement.profit_cents


def test_the_auditfile_carries_investments_into_the_next_year():
    from huismus.export.xaf import _opening_lines

    _set_no_vat(False)
    _laptop()
    opening = dict(_opening_lines(date(2027, 1, 1), 0))
    assert opening[INVENTORY.cost] == 148_000
    assert opening[INVENTORY.written_off] == -24_667


def test_the_auditfile_has_the_depreciation_in_a_general_journal():
    from huismus.export.xaf import auditfile

    _set_no_vat(False)
    _laptop()
    xml = auditfile(2026).decode()
    assert "<jrnID>MEM</jrnID>" in xml and "<jrnTp>M</jrnTp>" in xml
