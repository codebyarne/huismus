# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An expense still to pay (#398, part 1) books its costs and input VAT
against Crediteuren on its own date; its payment books Crediteuren against
Bank, the bank line's suspense account or Privé-stortingen on the day it
was paid. Costs and VAT stay on the expense's date, so the year overview
and the VAT return don't change."""

from datetime import date

import pytest

from huismus.bank import reading
from huismus.bank.models import BankStatement, BankTransaction
from huismus.business.models import Settings
from huismus.expenses import payment
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense
from huismus.ledger import accounts
from huismus.ledger.journal import balances, journal, year_journal
from huismus.reports.periods import QUARTER, Period
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.vat_return import compute_vat_return

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _with_vat():
    settings = Settings.load()
    settings.kor_enabled = False
    settings.kor_text = ""
    settings.save()


def _expense(day=date(2026, 12, 10), **fields):
    expense = create_expense(
        date=day,
        supplier="Drukkerij Van Wijk",
        lines=[ExpenseLineInput("Flyers", 12100, 2100, None, "21")],
    )
    Expense.objects.filter(pk=expense.pk).update(**fields)
    return Expense.objects.get(pk=expense.pk)


def _booking(transactions, journal_code):
    return [
        sorted((line.account, line.cents) for line in t.lines)
        for t in transactions
        if t.journal == journal_code
    ]


def test_an_open_expense_books_against_creditors():
    _expense(to_pay=True, due_date=date(2027, 1, 9))

    (booking,) = _booking(journal(date(2026, 12, 10), date(2026, 12, 10)), "IK")

    assert (accounts.CREDITORS, -12100) in booking
    assert (accounts.INPUT_VAT, 2100) in booking
    assert all(account != accounts.BANK for account, _ in booking)


def test_paid_by_hand_books_creditors_against_bank_on_that_day():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 20), privately=False)

    transactions = journal(date(2026, 12, 20), date(2026, 12, 20))

    assert _booking(transactions, "BNK") == [
        sorted([(accounts.CREDITORS, 12100), (accounts.BANK, -12100)])
    ]


def test_paid_privately_books_creditors_against_private_deposits():
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 20), privately=True)

    (booking,) = _booking(journal(date(2026, 12, 20), date(2026, 12, 20)), "BNK")

    assert booking == sorted([(accounts.CREDITORS, 12100), (accounts.PRIVATE_DEPOSITS, -12100)])


def test_a_bank_line_next_year_pays_it_through_the_suspense_account():
    expense = _expense(to_pay=True)
    statement = BankStatement.objects.create(filename="a.sta", sha256="x", format="mt940")
    line = BankTransaction.objects.create(
        statement=statement,
        fingerprint="f1",
        account_iban="NL91ABNA0417164300",
        booked_on=date(2027, 1, 5),
        amount_cents=-12100,
        counterparty_name="Drukkerij Van Wijk",
        state=BankTransaction.State.OPEN,
    )
    reading.link_expense(line, expense)

    this_year = balances(year_journal(2026))
    next_year = year_journal(2027)

    assert this_year[accounts.CREDITORS] == -12100
    assert sorted((line.account, line.cents) for line in _payment_lines(next_year)) == sorted(
        [(accounts.CREDITORS, 12100), (accounts.BANK_SUSPENSE, -12100)]
    )
    # The bank line itself books the bank against the suspense account: it
    # ends at zero, and creditors too over both years.
    both = balances(year_journal(2026) + next_year)
    assert both.get(accounts.CREDITORS, 0) == 0
    assert both.get(accounts.BANK_SUSPENSE, 0) == 0


def _payment_lines(transactions):
    return [
        line
        for t in transactions
        if t.journal == "BNK"
        for line in t.lines
        if t.reference.startswith("uitgave-")
    ]


def test_an_expense_paid_at_once_books_as_before():
    _expense()

    (booking,) = _booking(journal(date(2026, 12, 10), date(2026, 12, 10)), "IK")

    assert (accounts.BANK, -12100) in booking
    assert all(account != accounts.CREDITORS for account, _ in booking)


def test_costs_and_vat_stay_on_the_expense_date():
    _expense()
    paid_at_once = compute_profit_and_loss(2026)
    vat_at_once = compute_vat_return(Period(QUARTER, 2026, 4, date(2027, 3, 1)))
    Expense.objects.all().delete()

    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2027, 2, 1), privately=False)

    assert compute_profit_and_loss(2026) == paid_at_once
    assert compute_vat_return(Period(QUARTER, 2026, 4, date(2027, 3, 1))) == vat_at_once


def test_the_auditfile_opens_the_year_with_what_was_still_to_pay():
    from lxml import etree

    from huismus.export import xaf

    _expense(to_pay=True)
    root = etree.fromstring(xaf.auditfile(2027))
    ns = {"a": root.nsmap[None]}

    opening = {
        line.findtext("a:accID", namespaces=ns): (
            line.findtext("a:amnt", namespaces=ns),
            line.findtext("a:amntTp", namespaces=ns),
        )
        for line in root.iterfind(".//a:openingBalance/a:obLine", namespaces=ns)
    }

    assert opening[accounts.CREDITORS] == ("121.00", "C")


def _line(cents, day, n):
    statement, _ = BankStatement.objects.get_or_create(filename="a.sta", sha256="x", format="mt940")
    return BankTransaction.objects.create(
        statement=statement,
        fingerprint=f"deel-{n}",
        account_iban="NL91ABNA0417164300",
        booked_on=day,
        amount_cents=-cents,
        counterparty_name="Drukkerij Van Wijk",
        state=BankTransaction.State.OPEN,
    )


def test_in_parts_each_payment_books_its_part():
    """#398, part 2: by hand, privately and by bank; creditors end at zero."""
    expense = _expense(to_pay=True)
    payment.mark_paid(expense, date(2026, 12, 12), privately=False, amount_cents=2100)
    payment.mark_paid(expense, date(2026, 12, 13), privately=True, amount_cents=4000)
    reading.link_expense(_line(6000, date(2026, 12, 14), 1), expense)

    totals = balances(year_journal(2026))

    assert totals.get(accounts.CREDITORS, 0) == 0
    assert totals[accounts.PRIVATE_DEPOSITS] == -4000


def test_a_larger_bank_line_leaves_the_rest_on_the_suspense_account():
    expense = _expense(to_pay=True)
    reading.link_expense(_line(15000, date(2026, 12, 14), 2), expense)

    totals = balances(year_journal(2026))

    assert totals.get(accounts.CREDITORS, 0) == 0
    # The line books 150,00 on the suspense account, the payment 121,00 off it.
    assert totals[accounts.BANK_SUSPENSE] == 15000 - 12100
