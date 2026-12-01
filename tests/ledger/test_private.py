# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A bank line that is private (issue #160, part 1): the bank of its IBAN
against Privé-opnamen (money out) or Privé-stortingen (money in), instead
of "Bankregels nog te verwerken". Revenue, costs and VAT don't change."""

from datetime import date

import pytest
from lxml import etree

from huismus.bank.models import BankTransaction
from huismus.business.models import Settings
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.export import xaf
from huismus.ledger import accounts
from huismus.ledger.journal import journal
from huismus.reports.periods import Period
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.vat_return import compute_vat_return

from .test_bank import _all, _balance, _line, _statement

pytestmark = pytest.mark.django_db

State = BankTransaction.State


def _lines(transactions):
    return [[(line.account, line.cents) for line in t.lines] for t in transactions]


def test_money_out_that_is_private_is_a_private_withdrawal():
    _line(_statement(), date(2026, 3, 2), -25000, state=State.PRIVATE)

    transactions = journal(date(2026, 3, 2), date(2026, 3, 2))

    assert _lines(transactions) == [[("1201", -25000), (accounts.PRIVATE_WITHDRAWALS, 25000)]]


def test_money_in_that_is_private_is_a_private_deposit():
    _line(_statement(), date(2026, 3, 2), 10000, state=State.PRIVATE)

    totals = _all()

    assert totals["1201"] == 10000
    assert totals[accounts.PRIVATE_DEPOSITS] == -10000
    assert accounts.BANK_SUSPENSE not in totals


def test_a_private_line_leaves_nothing_on_the_suspense_account():
    statement = _statement()
    _line(statement, date(2026, 3, 2), -25000, state=State.PRIVATE)
    _line(statement, date(2026, 3, 3), -1000)

    totals = _all()

    assert totals[accounts.BANK_SUSPENSE] == 1000
    assert totals[accounts.PRIVATE_WITHDRAWALS] == 25000


def test_a_private_line_keeps_the_bank_equal_to_the_statement():
    """The bank of the IBAN still follows the statement, so the check
    against its closing balance finds nothing."""
    from huismus.ledger.reconciliation import differences

    _balance(date(2026, 3, 1), 50000, date(2026, 3, 31), 25000)
    _line(_statement(), date(2026, 3, 2), -25000, state=State.PRIVATE)

    assert differences() == []


@pytest.mark.parametrize("kor", [True, False])
def test_private_money_is_no_revenue_cost_or_vat(kor):
    settings = Settings.load()
    settings.kor_enabled = kor
    settings.kor_text = "Vrijgesteld van btw (KOR)." if kor else ""
    settings.save()
    create_expense(
        date=date(2026, 3, 1),
        supplier="Winkel",
        lines=[ExpenseLineInput("Papier", 12100, 2100, None, "21")],
    )
    year = Period("year", 2026, 0, date(2026, 12, 31))
    before = (compute_profit_and_loss(2026), compute_vat_return(year))
    statement = _statement()
    _line(statement, date(2026, 3, 2), -25000, state=State.PRIVATE)
    _line(statement, date(2026, 3, 3), 10000, state=State.PRIVATE)

    assert (compute_profit_and_loss(2026), compute_vat_return(year)) == before


def test_the_next_year_opens_without_the_private_accounts_and_closes():
    """Private withdrawals and deposits start at zero each year (#110 puts
    them in equity): the opening balance leaves them out, and the
    difference is on "Beginbalans, nog in te delen"."""
    statement = _statement()
    _balance(date(2025, 12, 1), 1000, date(2025, 12, 31), 600)
    _line(statement, date(2025, 12, 9), -400, state=State.PRIVATE)

    root = etree.fromstring(xaf.auditfile(2026))
    ns = {"x": xaf.NAMESPACE}
    opening = [
        (
            line.findtext("x:accID", namespaces=ns),
            line.findtext("x:amntTp", namespaces=ns),
            line.findtext("x:amnt", namespaces=ns),
        )
        for line in root.iterfind(".//x:obLine", ns)
    ]

    assert {account for account, _side, _amount in opening} == {"1201", accounts.OPENING_SUSPENSE}
    assert ("1201", "D", "6.00") in opening
    assert (accounts.OPENING_SUSPENSE, "C", "6.00") in opening


def test_the_auditfile_books_a_private_line_on_private_withdrawals():
    _balance(date(2026, 3, 1), 1000, date(2026, 3, 31), 600)
    _line(_statement(), date(2026, 3, 9), -400, state=State.PRIVATE)

    root = etree.fromstring(xaf.auditfile(2026))
    ns = {"x": xaf.NAMESPACE}
    booked = {line.findtext("x:accID", namespaces=ns) for line in root.iterfind(".//x:trLine", ns)}

    assert accounts.PRIVATE_WITHDRAWALS in booked
    assert accounts.BANK_SUSPENSE not in booked
