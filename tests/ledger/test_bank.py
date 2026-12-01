# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bank in the ledger (issue #397, part 3; product-owner agent
2026-11-29, points 7 and 8): an account per IBAN that holds the opening
balance of its first statement and every line, so it is the statement's
balance; what the lines were for goes through "Bankregels nog te
verwerken"; and where the two differ, the bank page says so."""

import itertools
from datetime import date

import pytest
from django.utils.formats import date_format
from lxml import etree

from huismus.bank.models import BankBalance, BankStatement, BankTransaction
from huismus.documents.models import Payment
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.export import xaf
from huismus.ledger import accounts
from huismus.ledger.journal import balances, journal, year_journal
from huismus.ledger.reconciliation import differences

from ..bank.test_views import _settings, client  # noqa: F401
from ..export.test_bundle import _business, _contact, _invoice  # noqa: F401

pytestmark = pytest.mark.django_db

IBAN = "NL91ABNA0417164300"
OTHER = "NL20TEST0001234567"
State = BankTransaction.State
_numbers = itertools.count(1)


def _statement(name="afschrift.xml"):
    return BankStatement.objects.create(filename=name, sha256=name, format="camt053")


def _line(statement, day, cents, state=State.OPEN, iban=IBAN, **links):
    return BankTransaction.objects.create(
        statement=statement,
        account_iban=iban,
        booked_on=day,
        amount_cents=cents,
        counterparty_name="Tegenpartij",
        fingerprint=f"f{next(_numbers)}",
        state=state,
        **links,
    )


def _balance(opening_on, opening, closing_on, closing, iban=IBAN):
    return BankBalance.objects.create(
        account_iban=iban,
        opening_on=opening_on,
        opening_cents=opening,
        closing_on=closing_on,
        closing_cents=closing,
    )


def _all():
    return balances(journal(date(2000, 1, 1), date(2100, 12, 31)))


def test_every_iban_has_its_own_bank_account():
    statement = _statement()
    _balance(date(2026, 1, 1), 0, date(2026, 1, 31), 0)
    _line(statement, date(2026, 1, 5), 100, iban=OTHER)

    by_iban = accounts.bank_accounts()

    assert list(by_iban) == [IBAN, OTHER]
    assert by_iban[IBAN].number == "1201" and by_iban[OTHER].number == "1202"
    assert by_iban[IBAN].rgs == "BLimBanRba"
    assert "NL91 ABNA 0417 1643 00" in by_iban[IBAN].name
    numbers = {account.number for account in accounts.chart()}
    assert {"1201", "1202", accounts.BANK_SUSPENSE} <= numbers


def test_the_first_statement_opens_the_account_on_its_first_day():
    _balance(date(2026, 1, 1), 50000, date(2026, 1, 31), 50000)
    _balance(date(2026, 2, 1), 50000, date(2026, 2, 28), 50000)

    transactions = journal(date(2026, 1, 1), date(2026, 1, 1))

    assert [(t.day, [(line.account, line.cents) for line in t.lines]) for t in transactions] == [
        (date(2026, 1, 1), [("1201", 50000), (accounts.OPENING_SUSPENSE, -50000)])
    ]


def test_a_line_nobody_booked_waits_on_the_suspense_account():
    _balance(date(2026, 1, 1), 0, date(2026, 1, 31), -2500)
    _line(_statement(), date(2026, 1, 10), -2500, state=State.SKIPPED)

    totals = _all()

    assert totals["1201"] == -2500
    assert totals[accounts.BANK_SUSPENSE] == 2500


def test_a_payment_from_a_line_goes_through_the_suspense_account():
    invoice = _invoice(issue_date="2026-01-02", lines=((1, 10000, 2100),))
    payment = Payment.objects.create(document=invoice, paid_on=date(2026, 1, 9), amount_cents=12100)
    _line(_statement(), date(2026, 1, 9), 12100, state=State.BOOKED, payment=payment)

    totals = _all()

    assert totals["1201"] == 12100
    assert totals.get(accounts.BANK_SUSPENSE, 0) == 0
    assert totals[accounts.DEBTORS] == 0
    assert accounts.BANK not in totals


def test_the_payments_of_one_transfer_for_several_invoices_go_through_the_suspense_account():
    # #255: one line, a payment per invoice, each through the suspense account.
    from huismus.bank.models import SplitPayment

    first = _invoice(issue_date="2026-01-02", lines=((1, 10000, 2100),))
    second = _invoice(issue_date="2026-01-03", lines=((1, 5000, 2100),))
    line = _line(_statement(), date(2026, 1, 9), 18150, state=State.BOOKED)
    for invoice, cents in ((first, 12100), (second, 6050)):
        payment = Payment.objects.create(
            document=invoice, paid_on=date(2026, 1, 9), amount_cents=cents
        )
        SplitPayment.objects.create(line=line, payment=payment)

    totals = _all()

    assert totals["1201"] == 18150
    assert totals.get(accounts.BANK_SUSPENSE, 0) == 0
    assert totals[accounts.DEBTORS] == 0
    assert accounts.BANK not in totals


def test_a_payment_without_a_line_stays_on_bank_without_an_iban():
    invoice = _invoice(issue_date="2026-01-02", lines=((1, 10000, 2100),))
    Payment.objects.create(document=invoice, paid_on=date(2026, 1, 9), amount_cents=12100)

    assert _all()[accounts.BANK] == 12100


def test_an_expense_from_a_line_goes_through_the_suspense_account_and_a_difference_stays():
    expense = create_expense(
        [ExpenseLineInput("Hosting", 1500, 0, None, "0")], date="2026-01-08", supplier="Host"
    )
    # The bank took a cent more than the expense says.
    _line(_statement(), date(2026, 1, 9), -1501, state=State.CONFIRMED, expense=expense)

    totals = _all()

    assert totals["1201"] == -1501
    assert totals[accounts.BANK_SUSPENSE] == 1
    assert accounts.BANK not in totals


def test_a_balance_without_an_iban_opens_no_account():
    _balance(date(2026, 1, 1), 5000, date(2026, 1, 31), 5000, iban="")

    assert _all() == {}
    assert differences() == []


def test_lines_without_an_account_go_on_bank_without_an_iban():
    _line(_statement(), date(2026, 1, 9), 700, iban="")

    assert _all()[accounts.BANK] == 700


def test_every_booking_still_closes():
    statement = _statement()
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1700)
    _line(statement, date(2026, 1, 9), 700)

    for transaction in year_journal(2026):
        assert sum(line.cents for line in transaction.lines) == 0


# The check (point 8).


def test_lines_that_add_up_to_the_balance_give_no_difference():
    statement = _statement()
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1700)
    _balance(date(2026, 2, 1), 1700, date(2026, 2, 28), 1200)
    _line(statement, date(2026, 1, 9), 700)
    _line(statement, date(2026, 2, 3), -500)

    assert differences() == []


def test_a_line_huismus_did_not_read_gives_a_difference_at_its_statement():
    january, february = _statement("jan.xml"), _statement("feb.xml")
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1700)
    _balance(date(2026, 2, 1), 1700, date(2026, 2, 28), 1200)
    _line(january, date(2026, 1, 9), 700)
    # A reversal of -500 in February that isn't a line.
    _line(february, date(2026, 2, 3), 0 + 10)

    (difference,) = differences()

    assert difference.account_iban == IBAN
    assert (difference.opening_on, difference.closing_on) == (date(2026, 2, 1), date(2026, 2, 28))
    assert difference.ledger_cents == 1710 and difference.statement_cents == 1200
    assert difference.statement_id == february.pk


def test_a_gap_says_it_already_so_no_difference():
    statement = _statement()
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1000)
    _balance(date(2026, 3, 1), 5000, date(2026, 3, 31), 5000)
    _line(statement, date(2026, 3, 5), 0 + 1)

    assert differences() == []


def test_two_pages_of_one_day_give_no_difference():
    statement = _statement()
    _balance(date(2026, 1, 5), 1000, date(2026, 1, 5), 1300)
    _balance(date(2026, 1, 5), 1300, date(2026, 1, 5), 1600)
    _line(statement, date(2026, 1, 5), 300)
    _line(statement, date(2026, 1, 5), 300)

    assert differences() == []


def test_two_pages_of_one_day_read_the_other_way_round_give_no_difference():
    statement = _statement()
    _balance(date(2026, 1, 5), 1300, date(2026, 1, 5), 1600)
    _balance(date(2026, 1, 5), 1000, date(2026, 1, 5), 1300)
    _line(statement, date(2026, 1, 5), 300)
    _line(statement, date(2026, 1, 5), 300)

    assert differences() == []


def test_lines_of_a_file_before_the_first_balance_give_no_difference():
    """A statement without balances (M29) before the first with them: its
    lines are already in that statement's opening balance."""
    statement = _statement()
    _line(statement, date(2025, 12, 20), 400)
    _balance(date(2026, 1, 1), 1400, date(2026, 1, 31), 1700)
    _line(statement, date(2026, 1, 9), 300)

    assert differences() == []


def test_the_number_of_an_account_stays_when_another_comes():
    _line(_statement(), date(2026, 1, 5), 100, iban=OTHER)
    assert accounts.bank_accounts()[OTHER].number == "1201"

    _balance(date(2026, 1, 1), 0, date(2026, 1, 31), 0)

    assert accounts.bank_accounts()[OTHER].number == "1201"
    assert accounts.bank_accounts()[IBAN].number == "1202"


def test_a_year_statement_next_to_the_months_gives_no_difference():
    statement = _statement()
    _balance(date(2026, 1, 1), 1000, date(2026, 12, 31), 1500)
    _balance(date(2026, 1, 1), 1000, date(2026, 6, 30), 1200)
    _balance(date(2026, 7, 1), 1200, date(2026, 12, 31), 1500)
    _line(statement, date(2026, 3, 1), 200)
    _line(statement, date(2026, 9, 1), 300)

    assert differences() == []


def test_each_account_is_checked_on_its_own():
    statement = _statement()
    _balance(date(2026, 1, 1), 0, date(2026, 1, 31), 100)
    _balance(date(2026, 1, 1), 0, date(2026, 1, 31), 100, iban=OTHER)
    _line(statement, date(2026, 1, 9), 100)

    assert [d.account_iban for d in differences()] == [OTHER]


# The page.


def _short(day):
    return date_format(day, "SHORT_DATE_FORMAT")


def test_the_bank_page_says_where_the_records_and_the_statement_differ(client):  # noqa: F811
    january, february = _statement("jan.xml"), _statement("feb.xml")
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1700)
    _balance(date(2026, 2, 1), 1700, date(2026, 2, 28), 1200)
    _line(january, date(2026, 1, 9), 700)
    _line(february, date(2026, 2, 3), 10)

    page = client.get("/bank/").text

    assert (
        "Je boekhouding en je afschrift van NL91 ABNA 0417 1643 00 verschillen €\xa05,10. "
        f"Het begint bij het afschrift van {_short(date(2026, 2, 1))} t/m "
        f"{_short(date(2026, 2, 28))}: de regels daarin tellen niet op tot het saldo. "
        "Een betaling in een andere munt of een terugboeking leest Huismus niet als regel."
    ) in page
    assert f'href="/bank/?afschrift={february.pk}"' in page
    assert "Bekijk dat afschrift" in page


def test_next_to_a_missing_statement_only_that_is_said(client):  # noqa: F811
    statement = _statement()
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1000)
    _balance(date(2026, 3, 1), 5000, date(2026, 3, 31), 5000)
    _line(statement, date(2026, 3, 5), 1)

    page = client.get("/bank/").text

    assert 'id="saldo-gaten"' in page
    assert 'id="saldo-verschil"' not in page


def test_no_difference_no_notice(client):  # noqa: F811
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1700)
    _line(_statement(), date(2026, 1, 9), 700)

    assert 'id="saldo-verschil"' not in client.get("/bank/").text


def test_the_notice_in_english(client):  # noqa: F811
    _balance(date(2026, 1, 1), 1000, date(2026, 1, 31), 1700)
    _line(_statement(), date(2026, 1, 9), 10)
    client.cookies["django_language"] = "en"

    page = client.get("/bank/", HTTP_ACCEPT_LANGUAGE="en").text

    assert "Your records and your statement for NL91 ABNA 0417 1643 00 differ by" in page
    assert "View that statement" in page


# The auditfile.


def test_the_auditfile_opens_with_the_bank_of_the_year_before():
    statement = _statement()
    _balance(date(2025, 12, 1), 1000, date(2025, 12, 31), 1700)
    _balance(date(2026, 1, 1), 1700, date(2026, 1, 31), 1200)
    _line(statement, date(2025, 12, 9), 700, state=State.SKIPPED)
    _line(statement, date(2026, 1, 9), -500)

    root = etree.fromstring(xaf.auditfile(2026))
    ns = {"x": xaf.NAMESPACE}
    opening = {
        line.findtext("x:accID", namespaces=ns): line.findtext("x:amnt", namespaces=ns)
        + line.findtext("x:amntTp", namespaces=ns)
        for line in root.iterfind(".//x:obLine", ns)
    }

    assert opening["1201"] == "17.00D"
    assert opening[accounts.BANK_SUSPENSE] == "7.00C"
    assert opening[accounts.OPENING_SUSPENSE] == "10.00C"
