# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A bank account that is private (#160, part 3, #435; product-owner agent
2026-12-01): Huismus shows only what fits an invoice or expense from it, the
rest stays out of the books; what is booked from it counts as received or
paid privately. Derived from the account: switching it changes no line."""

from datetime import date

import pytest
from lxml import etree

from huismus.bank import reading
from huismus.bank.models import BankBalance, BankTransaction, PrivateAccount
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import Settings
from huismus.export import xaf
from huismus.ledger import accounts
from huismus.ledger.journal import balances, journal
from huismus.ledger.reconciliation import differences
from huismus.reports.periods import Period
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.vat_return import compute_vat_return

from ..ledger.test_bank import _balance, _line, _statement
from .test_reading import _camt, _invoice
from .test_reading import _settings as _bank_settings  # noqa: F401

pytestmark = pytest.mark.django_db

BUSINESS = "NL91ABNA0417164300"  # the IBAN on the invoices (test_reading._settings)
PRIVATE = "NL44TEST0009876543"
State = BankTransaction.State


def _all():
    return balances(journal(date(2000, 1, 1), date(2100, 12, 31)))


def test_the_account_on_the_invoices_can_be_private_too():
    """One private account for everything (the owner, 2026-12-01)."""
    PrivateAccount.objects.create(iban=BUSINESS)
    PrivateAccount.objects.create(iban=PRIVATE)
    assert private_ibans() == {BUSINESS, PRIVATE}


def test_ibans_compare_cleaned():
    PrivateAccount.objects.create(iban="nl44 test 0009 8765 43")
    assert private_ibans() == {PRIVATE}


def test_lines_and_balances_of_a_private_account_stay_out_of_the_ledger():
    statement = _statement()
    _balance(date(2026, 3, 1), 50000, date(2026, 3, 31), 40000, iban=PRIVATE)
    _line(statement, date(2026, 3, 2), -10000, iban=PRIVATE)
    _line(statement, date(2026, 3, 3), -500, iban=BUSINESS)
    PrivateAccount.objects.create(iban=PRIVATE)

    totals = _all()

    assert accounts.OPENING_SUSPENSE not in totals
    assert totals[accounts.BANK_SUSPENSE] == 500
    assert PRIVATE not in accounts.bank_accounts()


def test_numbers_of_the_other_accounts_stay():
    statement = _statement()
    _line(statement, date(2026, 3, 2), -100, iban=PRIVATE)
    _line(statement, date(2026, 3, 3), -100, iban=BUSINESS)
    before = accounts.bank_accounts()[BUSINESS].number

    PrivateAccount.objects.create(iban=PRIVATE)

    assert accounts.bank_accounts()[BUSINESS].number == before == "1202"


def test_a_payment_from_a_private_account_is_received_privately():
    invoice = _invoice(121000)
    reading.read_statement(
        "prive.xml", _camt(("1210.00", "Klant BV", f"Factuur {invoice.number}"), account=PRIVATE)
    )
    line = BankTransaction.objects.get()
    assert line.state == State.BOOKED
    PrivateAccount.objects.create(iban=PRIVATE)

    (payment_booking,) = [
        t
        for t in journal(date(2026, 1, 1), date(2026, 12, 31))
        if t.reference == invoice.number and t.journal == "BNK"
    ]

    assert sorted((line.account, line.cents) for line in payment_booking.lines) == sorted(
        [(accounts.PRIVATE_WITHDRAWALS, 121000), (accounts.DEBTORS, -121000)]
    )
    assert line.payment.counts_as_private


def test_an_expense_from_a_private_account_is_paid_privately():
    from huismus.expenses.lines import ExpenseLineInput, create_expense

    expense = create_expense(
        date=date(2026, 3, 2),
        supplier="Boekhandel",
        lines=[ExpenseLineInput("Boek", 3995, 330, None, "9")],
    )
    statement = _statement()
    line = _line(statement, date(2026, 3, 2), -3995, iban=PRIVATE)
    reading.link_expense(line, expense)
    PrivateAccount.objects.create(iban=PRIVATE)

    totals = _all()

    assert totals[accounts.PRIVATE_DEPOSITS] == -3995
    assert accounts.BANK_SUSPENSE not in totals or totals[accounts.BANK_SUSPENSE] == 0
    expense.refresh_from_db()
    assert expense.counts_as_paid_privately


def test_switching_back_puts_everything_where_it_was():
    statement = _statement()
    _balance(date(2026, 3, 1), 50000, date(2026, 3, 31), 40000, iban=PRIVATE)
    _line(statement, date(2026, 3, 2), -10000, iban=PRIVATE)
    before = _all()

    account = PrivateAccount.objects.create(iban=PRIVATE)
    assert _all() != before
    account.delete()

    assert _all() == before


def test_no_difference_or_gap_for_a_private_account():
    statement = _statement()
    _balance(date(2026, 3, 1), 50000, date(2026, 3, 31), 1, iban=PRIVATE)
    _line(statement, date(2026, 3, 2), -10000, iban=PRIVATE)
    assert differences()
    PrivateAccount.objects.create(iban=PRIVATE)
    assert differences() == []


@pytest.mark.parametrize("kor", [True, False])
def test_revenue_costs_and_vat_do_not_change(kor):
    settings = Settings.load()
    settings.kor_enabled = kor
    settings.kor_text = "Vrijgesteld van btw (KOR)." if kor else ""
    settings.save()
    invoice = _invoice(121000)
    reading.read_statement(
        "prive.xml", _camt(("1210.00", "Klant BV", f"Factuur {invoice.number}"), account=PRIVATE)
    )
    year = Period("year", 2026, 0, date(2026, 12, 31))
    before = (compute_profit_and_loss(2026), compute_vat_return(year))

    PrivateAccount.objects.create(iban=PRIVATE)

    assert (compute_profit_and_loss(2026), compute_vat_return(year)) == before


def test_the_next_year_opens_without_the_private_account_and_closes():
    statement = _statement()
    _balance(date(2025, 12, 1), 1000, date(2025, 12, 31), 600, iban=PRIVATE)
    _line(statement, date(2025, 12, 9), -400, iban=PRIVATE)
    _balance(date(2025, 12, 1), 2000, date(2025, 12, 31), 2000, iban=BUSINESS)
    PrivateAccount.objects.create(iban=PRIVATE)

    root = etree.fromstring(xaf.auditfile(2026))
    ns = {"x": xaf.NAMESPACE}
    opening = [
        (
            line.findtext("x:accID", namespaces=ns),
            line.findtext("x:amnt", namespaces=ns),
            line.findtext("x:amntTp", namespaces=ns),
        )
        for line in root.iterfind(".//x:obLine", ns)
    ]
    numbers = {account for account, _a, _t in opening}

    business = accounts.bank_accounts()[BUSINESS].number
    assert business in numbers
    assert numbers <= {business, accounts.OPENING_SUSPENSE, accounts.BANK_SUSPENSE}
    debit = sum(float(a) for _n, a, t in opening if t == "D")
    credit = sum(float(a) for _n, a, t in opening if t == "C")
    assert debit == credit


def test_the_bank_balance_ignores_a_private_account():
    from huismus.bank import balances as bank_balances

    BankBalance.objects.create(
        account_iban=PRIVATE,
        opening_on=date(2026, 3, 1),
        opening_cents=1,
        closing_on=date(2026, 3, 31),
        closing_cents=2,
    )
    PrivateAccount.objects.create(iban=PRIVATE)
    assert all(b.account_iban != PRIVATE for b in bank_balances.balance_on(date(2026, 4, 1)))
