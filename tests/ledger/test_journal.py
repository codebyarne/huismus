# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ledger (issue #397): every booking closes, every account has a kind
and an RGS code, and the ledger's revenue, costs and VAT are those of the
year overview and the VAT return, to the cent, with the KOR on and off."""

import re
from datetime import date
from pathlib import Path

import pytest

from huismus.core.demo_history import FIRST_YEAR, LAST_YEAR, create_history
from huismus.documents.models import Payment
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import ExpenseCategory
from huismus.ledger import accounts
from huismus.ledger import journal as journal_module
from huismus.ledger.accounts import Kind, chart, kind_of
from huismus.ledger.journal import UnbalancedBooking, balances, journal, year_journal
from huismus.reports.periods import YEAR, Period
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.vat_return import compute_vat_return
from huismus.reports.year_overview import compute_year_overview

from ..core.test_export import _business, _contact, _credit_note, _invoice  # noqa: F401
from ..core.test_xaf import _a_year_of_everything, _set_no_vat

pytestmark = pytest.mark.django_db


def _kinds(totals: dict[str, int], *kinds: Kind) -> int:
    by_number = {account.number: account for account in chart()}
    return sum(cents for number, cents in totals.items() if by_number[number].kind in kinds)


def test_every_booking_closes():
    _a_year_of_everything()

    for transaction in year_journal(2025):
        assert sum(line.cents for line in transaction.lines) == 0
        assert all(line.cents for line in transaction.lines)


def test_every_booking_is_on_an_account_of_the_chart():
    _a_year_of_everything()
    numbers = {account.number for account in chart()}

    for transaction in year_journal(2025):
        assert {line.account for line in transaction.lines} <= numbers


@pytest.mark.parametrize("kor", [False, True])
def test_revenue_costs_and_input_vat_are_the_year_overviews(kor):
    _a_year_of_everything()
    _set_no_vat(kor)
    overview = compute_year_overview(2025)

    totals = balances(year_journal(2025))

    assert -_kinds(totals, Kind.REVENUE) == overview.revenue_cents
    assert _kinds(totals, Kind.COSTS, Kind.COST_OF_SALES) == overview.expenses_cents
    # The reverse charged software (1050) is owed and claimed at once; the
    # year overview doesn't count it as input VAT. Under the KOR: none.
    expected = 0 if kor else overview.input_vat_cents + 1050
    assert totals.get(accounts.INPUT_VAT, 0) == expected


def test_vat_per_box_is_the_vat_returns():
    _a_year_of_everything()
    vat_return = compute_vat_return(Period(YEAR, 2025, 0, date(2026, 1, 1)))
    boxes = {box.code: box for box in vat_return.boxes}

    totals = balances(year_journal(2025))

    for code, account in accounts.VAT_TO_PAY.items():
        assert -totals.get(account, 0) == boxes[code].tax_cents, code
    assert totals[accounts.INPUT_VAT] == vat_return.input_vat_cents


def test_a_payment_goes_from_debtors_to_the_bank():
    invoice = _invoice(lines=((1, 10000, 2100),))
    Payment.objects.create(document=invoice, paid_on=date(2025, 3, 1), amount_cents=12100)

    totals = balances(year_journal(2025))

    assert totals[accounts.BANK] == 12100
    assert totals[accounts.DEBTORS] == 0


def test_a_period_takes_only_its_own_days():
    _invoice(issue_date="2025-03-31", lines=((1, 10000, 2100),))
    _invoice(issue_date="2025-04-01", lines=((1, 20000, 2100),))

    first_quarter = balances(journal(date(2025, 1, 1), date(2025, 3, 31)))

    assert first_quarter[accounts.DEBTORS] == 12100


def test_every_account_has_a_kind_from_its_rgs_code():
    ExpenseCategory.objects.create(name="Kantoor")

    for account in chart():
        assert account.kind == kind_of(account.rgs)
        assert account.balance_sheet == account.rgs.startswith("B")


@pytest.mark.parametrize(
    "rgs, kind",
    [
        ("BMvaBei", Kind.FIXED_ASSETS),
        ("BLimBanRba", Kind.CURRENT_ASSETS),
        ("BVorDebHad", Kind.CURRENT_ASSETS),
        ("BEivKapPro", Kind.EQUITY),
        ("BVrzOvr", Kind.PROVISIONS),
        ("BIvaKou", Kind.FIXED_ASSETS),
        ("BLasAcl", Kind.LONG_TERM_DEBT),
        ("BSchCreHac", Kind.SHORT_TERM_DEBT),
        ("WOmzNodOdh", Kind.REVENUE),
        ("WKprInh", Kind.COST_OF_SALES),
        ("WBedAlkOal", Kind.COSTS),
        ("WAfsAmv", Kind.COSTS),
        ("WFbeRls", Kind.OTHER),
    ],
)
def test_the_kind_follows_the_rgs_code(rgs, kind):
    assert kind_of(rgs) == kind


def test_an_unknown_rgs_code_has_no_kind():
    with pytest.raises(ValueError):
        kind_of("XYZ")


def test_the_fixed_accounts_are_there():
    numbers = {account.number: account for account in chart()}

    for number in (
        accounts.BANK,
        accounts.DEBTORS,
        accounts.CREDITORS,
        accounts.INPUT_VAT,
        accounts.PRIVATE_WITHDRAWALS,
        accounts.PRIVATE_DEPOSITS,
        accounts.EQUITY,
        accounts.RESULT,
        *accounts.VAT_TO_PAY.values(),
    ):
        assert number in numbers


def test_a_category_keeps_its_account_number_when_another_comes_before_it():
    travel = ExpenseCategory.objects.create(name="Reizen", sort_order=5)
    before = accounts.category_account(travel)

    ExpenseCategory.objects.create(name="Auto", sort_order=1)

    assert accounts.category_account(travel) == before
    assert before in {account.number for account in chart()}


def test_the_lines_of_an_expense_that_fall_short_go_without_a_category():
    expense = create_expense(
        [ExpenseLineInput("Papier", 1000, 0, None, "0")], date="2025-02-03", supplier="Winkel"
    )
    expense.amount_cents = 1500
    expense.save(update_fields=["amount_cents"])

    totals = balances(year_journal(2025))

    assert totals[accounts.NO_CATEGORY] == 1500
    assert totals[accounts.BANK] == -1500


def test_nine_years_of_demo_data_close_and_match_the_year_overview():
    create_history()

    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        transactions = year_journal(year)
        totals = balances(transactions)
        overview = compute_year_overview(year)
        assert sum(totals.values()) == 0, year
        assert -_kinds(totals, Kind.REVENUE) == overview.revenue_cents, year
        assert _kinds(totals, Kind.COSTS, Kind.COST_OF_SALES) == overview.expenses_cents, year


def _shorten(expense, cents: int):
    """An expense whose lines don't add up to its amount, as an import can
    leave one: `cents` more than its lines (or less, when negative)."""
    expense.amount_cents += cents
    expense.save(update_fields=["amount_cents"])


@pytest.mark.parametrize("kor", [False, True])
@pytest.mark.parametrize("rest", [500, -300])
def test_every_category_row_of_the_year_overview_is_the_profit_and_loss(kor, rest):
    _a_year_of_everything()
    # Two categories with the same name stay apart, as their accounts do.
    ExpenseCategory.objects.create(name="Kantoor")
    double = ExpenseCategory.objects.filter(name="Kantoor").last()
    create_expense([ExpenseLineInput("Pen", 300, 0, double, "0")], date="2025-04-04")
    _shorten(
        create_expense([ExpenseLineInput("Iets", 1000, 0, None, "0")], date="2025-05-05"), rest
    )
    _set_no_vat(kor)

    overview = compute_year_overview(2025)
    statement = compute_profit_and_loss(2025)

    def rows(lines):
        return sorted((line.name, line.amount_cents, line.uncategorised) for line in lines)

    assert rows(overview.by_category) == rows(statement.cost_lines)
    assert sum(line.amount_cents for line in overview.by_category) == overview.expenses_cents
    assert statement.costs_cents == overview.expenses_cents


def test_the_kinds_in_the_docs_are_those_of_the_code():
    """docs/rgs.md, section 2: a row per RGS group, with its kind."""
    docs = (Path(__file__).parents[2] / "docs" / "rgs.md").read_text()
    section = docs.split("## 2.")[1].split("## 3.")[0]
    rows = re.findall(r"^\| (B\w{3}|W\w{3}) \| [^|]+ \| ([^|]+) \|$", section, re.M)
    labels = {str(kind.label): kind for kind in Kind}

    assert {group: labels[label.strip()] for group, label in rows} == accounts.KIND_BY_GROUP


def test_a_booking_that_does_not_close_stops_the_ledger(monkeypatch):
    invoice = _invoice(lines=((1, 10000, 2100),))
    Payment.objects.create(document=invoice, paid_on=date(2025, 3, 1), amount_cents=12100)
    real = journal_module._payment

    def off_by_a_cent(payment, private):
        transaction = real(payment, private)
        transaction.lines[0].cents += 1
        return transaction

    monkeypatch.setattr(journal_module, "_payment", off_by_a_cent)

    with pytest.raises(UnbalancedBooking):
        year_journal(2025)
    with pytest.raises(UnbalancedBooking):
        compute_profit_and_loss(2025)
