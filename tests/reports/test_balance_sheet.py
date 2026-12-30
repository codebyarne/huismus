# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The balance sheet (issue #110): it closes in every situation, its result
is the profit of the profit and loss statement, and equity at the end is
the start plus the result, minus withdrawals, plus deposits."""

from datetime import date

import pytest

from huismus.bank.models import BankTransaction
from huismus.business.models import OpeningBalance, Settings
from huismus.demo.history import create_history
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
    assert sheet.suspense_cents == 700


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
    end = 250000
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
