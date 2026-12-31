# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The balance sheet (issue #110): it closes in every situation, its result
is the profit of the profit and loss statement, and equity at the end is
the start plus the result, minus withdrawals, plus deposits."""

from collections import Counter
from datetime import date

import pytest

from huismus.bank.models import BankTransaction
from huismus.business.models import Loan, OpeningBalance, Settings
from huismus.demo.history import create_history
from huismus.expenses.models import Expense
from huismus.export.xaf import _opening_lines
from huismus.ledger.accounts import chart
from huismus.ledger.journal import EQUITY_ACCOUNTS, OPENING, balances, opening_debtors, year_journal
from huismus.ledger.opening import known_on, suggested_day
from huismus.ledger.reconciliation import differences
from huismus.reports.balance_sheet import compute_balance_sheet
from huismus.reports.profit_and_loss import compute_profit_and_loss

from ..export.test_bundle import _business, _invoice  # noqa: F401
from ..ledger.test_bank import IBAN, OTHER, _balance, _line, _statement

pytestmark = pytest.mark.django_db

State = BankTransaction.State
FIRST = date(2026, 1, 1)


def _begin(day=FIRST, **values):
    opening = OpeningBalance(starts_on=day, **values)
    opening.save()
    return opening


def _rows(headings):
    return {row.name: (row.start_cents, row.end_cents) for h in headings for row in h.rows}


def _check(year):
    sheet = compute_balance_sheet(year)
    assert sheet.assets_start_cents == sheet.liabilities_start_cents
    assert sheet.assets_end_cents == sheet.liabilities_end_cents
    result = sheet.equity_changes[0].end_cents
    assert result == compute_profit_and_loss(year).profit_cents
    changes = sum(row.end_cents for row in sheet.equity_changes)
    assert sheet.equity_end_cents == sheet.equity_start_cents + changes
    return sheet


def test_no_sheet_without_an_opening_balance_or_before_it():
    assert compute_balance_sheet(2026) is None
    _begin()
    assert compute_balance_sheet(2025) is None
    assert compute_balance_sheet(2026) is not None


def test_a_year_with_vat(_business):  # noqa: F811
    _invoice(issue_date="2025-12-02", lines=((1, 10000, 2100),))
    _balance(FIRST, 50000, date(2026, 12, 31), 46900)
    statement = _statement()
    _line(statement, date(2026, 1, 20), -2100, state=State.VAT)
    _line(statement, date(2026, 2, 1), -2000, state=State.PRIVATE)
    _line(statement, date(2026, 2, 2), 1000, state=State.PRIVATE)
    _begin(banks={IBAN: 50000}, vat_to_pay_cents=2100)

    sheet = _check(2026)

    assert sheet.assets_start_cents == 62100
    assert sheet.equity_start_cents == 60000
    assert _rows(sheet.liabilities) == {"Btw te betalen": (2100, 0)}
    assert [row.end_cents for row in sheet.equity_changes] == [0, -2000, 1000]
    assert _rows(sheet.assets)["Bank NL91 ABNA 0417 1643 00"] == (50000, 46900)
    assert "Bank, zonder afschrift" not in _rows(sheet.assets)
    assert differences() == []


def test_the_next_year_begins_where_this_one_ended(_business):  # noqa: F811
    _invoice(issue_date="2026-12-02", lines=((1, 10000, 2100),))
    _begin(bank_cents=1000)
    first, second = _check(2026), _check(2027)
    assert second.equity_start_cents == first.equity_end_cents
    assert second.assets_start_cents == first.assets_end_cents


def test_a_balance_sheet_that_begins_during_the_year(_business):  # noqa: F811
    _invoice(issue_date="2026-02-02", lines=((1, 10000, 2100),))
    _invoice(issue_date="2026-11-02", lines=((1, 5000, 2100),))
    _begin(date(2026, 10, 1), bank_cents=300)

    sheet = compute_balance_sheet(2026)

    assert sheet.first_day == date(2026, 10, 1)
    assert sheet.equity_changes[0].name == "Resultaat vanaf 1 oktober"
    assert sheet.equity_changes[0].end_cents == 5000
    assert sheet.equity_start_cents == 12100 + 300


def test_a_first_statement_later_takes_over_from_bank():
    """The user began without a statement; one read in later says what was
    on the account by then, and nothing counts twice."""
    _begin(bank_cents=50000)
    _balance(date(2026, 3, 1), 50000, date(2026, 3, 31), 50000)

    rows = _rows(_check(2026).assets)

    assert rows["Bank NL91 ABNA 0417 1643 00"] == (0, 50000)
    assert rows["Bank, zonder afschrift"] == (50000, 0)
    assert differences() == []


def test_a_bank_line_still_to_process_is_shown_apart():
    _balance(FIRST, 0, date(2026, 12, 31), -700)
    _line(_statement(), date(2026, 2, 1), -700)
    _begin(banks={IBAN: 0})

    sheet = _check(2026)

    assert sheet.assets[-1].name == "Nog in te delen"
    assert sheet.has_waiting_lines


def test_with_the_kor_there_is_no_vat_row(_business):  # noqa: F811
    settings = Settings.load()
    settings.kor_enabled, settings.kor_text = True, "Vrijgesteld (voorbeeld)."
    settings.save()
    _invoice(issue_date="2026-02-02", lines=((1, 10000, 0),))
    _begin(bank_cents=1000)

    assert _check(2026).liabilities == []


@pytest.mark.parametrize("kor", [False, True])
def test_it_closes_over_nine_years(kor):
    create_history()
    OpeningBalance.objects.all().delete()
    settings = Settings.load()
    settings.kor_enabled = kor
    settings.save()
    _begin(date(2018, 1, 1), bank_cents=250000)
    # The history owes a loan from the first day (#110).
    end = 250000 - Loan.objects.get().opening_cents
    for year in range(2018, 2027):
        sheet = _check(year)
        assert sheet.equity_start_cents == end
        end = sheet.equity_end_cents


def test_the_suggestion_is_the_first_statement(_business):  # noqa: F811
    _invoice(issue_date="2025-11-02", lines=((1, 10000, 2100),))
    _balance(date(2025, 12, 31), 50000, date(2026, 1, 31), 50000)
    _balance(date(2026, 5, 1), 700, date(2026, 5, 31), 700, iban=OTHER)

    assert suggested_day(2026) == FIRST
    known = known_on(FIRST)

    assert [bank.cents for bank in known.banks] == [50000, None]
    assert known.vat_since == date(2025, 10, 1)
    assert known.vat_cents == 2100
    assert known.debtors_cents == 12100
    assert known.equity_cents(50000, 2100) == 60000


def test_without_a_statement_it_is_the_first_of_january():
    assert suggested_day(2026) == FIRST


# What a review found (2026-12-30): statements read after the opening balance
# was filled in, a balance sheet that begins during a year, another day.


def test_a_statement_from_before_the_day_read_later_counts_once(_business):  # noqa: F811
    _begin(bank_cents=800000)
    _balance(date(2025, 12, 1), 800000, date(2026, 1, 31), 800000)
    _statement()

    sheet = _check(2026)

    assert sheet.assets_start_cents == sheet.assets_end_cents == 800000
    assert "Bank, zonder afschrift" not in _rows(sheet.assets)


@pytest.mark.parametrize("filled_in", [{"banks": {IBAN: 5000}}, {"bank_cents": 5000}])
def test_a_second_account_read_later_adds_its_money(_business, filled_in):  # noqa: F811
    _balance(FIRST, 5000, date(2026, 1, 31), 5000)
    _statement()
    _begin(**filled_in)
    _balance(date(2026, 3, 1), 1000000, date(2026, 3, 31), 1000000, iban=OTHER)

    sheet = _check(2026)

    assert sheet.assets_start_cents == sheet.assets_end_cents == 1005000
    assert _rows(sheet.assets).get("Bank, zonder afschrift", (0, 0))[1] == 0
    assert differences() == []


@pytest.mark.parametrize("day", [FIRST, date(2026, 7, 1)])
def test_the_auditfile_ends_where_the_next_year_opens(_business, day):  # noqa: F811
    _invoice(issue_date="2025-03-02", lines=((1, 100000, 2100),))
    _invoice(issue_date="2026-08-02", lines=((1, 10000, 2100),))
    _begin(day, bank_cents=50000)

    def opening(year):
        first = date(year, 1, 1)
        return dict(_opening_lines(first, sum(opening_debtors(first).values())))

    closing = Counter(opening(2026))
    closing.update(
        balances([t for t in year_journal(2026) if (t.reference, t.day) != (OPENING, FIRST)])
    )
    on_sheet = {a.number for a in chart() if a.balance_sheet} - EQUITY_ACCOUNTS
    assert {n: c for n, c in closing.items() if c and n in on_sheet} == {
        n: c for n, c in opening(2027).items() if n in on_sheet
    }
    assert sum(closing.values()) == 0


def test_another_day_suggests_the_vat_since_the_last_quarter_only(_business):  # noqa: F811
    _invoice(issue_date="2025-03-02", lines=((1, 100000, 2100),))
    _begin(date(2026, 4, 1))
    assert known_on(date(2026, 7, 1)).vat_cents == 0


def test_an_expense_paid_next_year_is_no_bank_line_to_process(_business):  # noqa: F811
    _balance(FIRST, 5000, date(2026, 12, 31), 5700)
    statement = _statement()
    _begin(banks={IBAN: 5000})
    _line(statement, date(2026, 5, 1), 700, state=State.PRIVATE)
    assert not compute_balance_sheet(2026).has_waiting_lines
    _line(statement, date(2026, 6, 1), 100, state=State.OPEN)
    _line(statement, date(2026, 6, 2), -100, state=State.SKIPPED)
    assert compute_balance_sheet(2026).has_waiting_lines


@pytest.mark.parametrize(
    ("receipt", "booked", "row"),
    [
        # Bought in December, off the account in January: still owed.
        (date(2026, 12, 30), date(2027, 1, 2), (0, 2500)),
        # Off the account in December, the invoice of January: paid ahead.
        (date(2027, 1, 2), date(2026, 12, 30), (0, -2500)),
    ],
)
def test_an_expense_and_its_bank_line_in_two_years(_business, receipt, booked, row):  # noqa: F811
    """It was on "Bankregels nog te verwerken", though nothing waits (#110)."""
    _balance(FIRST, 50000, date(2027, 12, 31), 47500)
    expense = Expense.objects.create(date=receipt, supplier="Kantoorhuis", amount_cents=2500)
    line = _line(_statement(), booked, -2500, state=State.CONFIRMED, expense=expense)
    _begin(banks={IBAN: 50000})

    first, second = _check(2026), _check(2027)

    assert _rows(first.liabilities) == {"Crediteuren": row}
    assert _rows(second.liabilities) == {"Crediteuren": (row[1], 0)}
    for sheet in (first, second):
        assert "Bankregels nog te verwerken" not in _rows(sheet.assets)
        assert not sheet.has_waiting_lines
    # Between the two days the balance sheet can also begin.
    known = known_on(date(2027, 1, 1))
    assert (known.creditors_cents, known.suspense_cents) == (row[1], 0)
    assert line.expense == expense
    assert differences() == []
