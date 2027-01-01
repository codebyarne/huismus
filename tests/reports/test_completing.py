# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Je balans aanvullen (issue #110): loans, from adding one to paying it
back from a bank line, and the stock once a year; and that the balance
sheet, the profit and loss statement and the year overview say the same."""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.assistants.tools.bank import preview_bank_booking, undo_bank_booking
from huismus.bank import reading
from huismus.bank.models import BankTransaction, PrivateAccount
from huismus.business.models import Loan, OpeningBalance, StockCount
from huismus.ledger.accounts import INTEREST, STOCK, STOCK_CHANGE, loan_account
from huismus.ledger.journal import balances, year_journal
from huismus.ledger.loans import loan_years, owed_now
from huismus.reports.balance_sheet import compute_balance_sheet
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.year_overview import compute_year_overview

from ..ledger.test_bank import IBAN, _line, _statement
from .test_vat_return import _settings
from .test_vat_return_view import logged_in  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db

State = BankTransaction.State
SHEET = reverse("reports:balance_sheet")
STOCK_PAGE = reverse("reports:stock")


@pytest.fixture(autouse=True)
def kor_off():
    _settings(kor=False)


def _begin(day=date(2025, 1, 1), **amounts):
    amounts = {"bank_cents": 500000} | amounts
    opening = OpeningBalance(starts_on=day, **amounts)
    opening.save()
    return opening


def _loan(opening_cents=0, **fields):
    return Loan.objects.create(name="Lening bestelbus", opening_cents=opening_cents, **fields)


def _rows(sheet, side):
    return {row.name: row for heading in getattr(sheet, side) for row in heading.rows}


def _borrowed_and_paid(loan):
    statement = _statement()
    reading.mark_loan(_line(statement, date(2025, 3, 1), 1000000), loan)
    reading.mark_loan(_line(statement, date(2025, 12, 1), -23125), loan, 3125)


def test_a_loan_from_borrowing_to_paying_back():
    _begin()
    loan = _loan()
    _borrowed_and_paid(loan)

    totals = balances(year_journal(2025))
    assert totals[loan_account(loan).number] == -980000
    assert totals[INTEREST] == 3125

    row = _rows(compute_balance_sheet(2025), "liabilities")["Lening bestelbus"]
    assert (row.start_cents, row.end_cents, row.rgs) == (0, 980000, "BLasOlsOsl")
    statement = compute_profit_and_loss(2025)
    # Only the interest is a cost.
    assert (statement.interest_cents, statement.profit_cents) == (3125, -3125)
    assert statement.cost_lines == []

    [year] = loan_years(date(2025, 1, 1), date(2025, 12, 31))
    assert (year.borrowed_cents, year.repaid_cents, year.end_cents) == (1000000, -20000, 980000)
    [next_year] = loan_years(date(2026, 1, 1), date(2026, 12, 31))
    assert (next_year.start_cents, next_year.end_cents) == (980000, 980000)


def test_a_debt_at_the_start_and_a_short_loan():
    _begin(bank_cents=0, banks={IBAN: 500000})
    loan = _loan(500000, long_term=False)
    # Before the balance sheet begins: in the debt filled in already.
    reading.mark_loan(_line(_statement(), date(2024, 5, 1), -10000), loan)

    sheet = compute_balance_sheet(2025)

    short = next(h for h in sheet.liabilities if h.name == "Kortlopende schulden")
    assert [(r.name, r.start_cents) for r in short.rows] == [("Lening bestelbus", 500000)]
    assert sheet.equity_start_cents == 0
    assert owed_now(loan) == 500000


def test_a_private_account_pays_nothing_back():
    _begin()
    loan = _loan(500000)
    reading.mark_loan(_line(_statement(), date(2025, 5, 1), -10000), loan)
    PrivateAccount.objects.create(iban=IBAN)
    assert owed_now(loan) == 500000
    assert _rows(compute_balance_sheet(2025), "liabilities")[loan.name].end_cents == 500000


def test_more_interest_than_paid_is_refused():
    line = _line(_statement(), date(2025, 5, 1), -10000)
    with pytest.raises(ValueError):
        reading.mark_loan(line, _loan(), 10001)
    incoming = _line(_statement("b"), date(2025, 5, 1), 10000)
    with pytest.raises(ValueError):
        reading.mark_loan(incoming, _loan(), 1)


def test_stock_changes_the_costs_and_the_next_year_goes_on_from_it():
    _begin(stock_cents=125000)
    StockCount.objects.create(year=2025, cents=184000)

    sheet = compute_balance_sheet(2025)
    row = _rows(sheet, "assets")["Voorraad"]
    assert (row.start_cents, row.end_cents) == (125000, 184000)
    assert sheet.equity_start_cents == 625000
    assert balances(year_journal(2025))[STOCK_CHANGE] == -59000
    statement, overview = compute_profit_and_loss(2025), compute_year_overview(2025)
    assert statement.stock_change_cents == overview.stock_change_cents == -59000
    assert statement.profit_cents == overview.profit_cents == 59000
    assert overview.by_category == []

    # Not filled in: the stock stays what it was.
    row = _rows(compute_balance_sheet(2026), "assets")["Voorraad"]
    assert (row.start_cents, row.end_cents) == (184000, 184000)
    assert STOCK not in balances(year_journal(2026))


def test_adding_a_loan_and_changing_it(logged_in):  # noqa: F811
    _begin()
    page = logged_in.get(SHEET, {"jaar": 2025}).content.decode()
    assert "Je balans aanvullen" in page
    assert reverse("reports:loan_add") in page
    form = {"name": "Lening bus", "lender": "Bank", "long_term": "nee", "opening_cents": "1.000,00"}
    assert "Schuld op 1 januari 2025" in logged_in.get(reverse("reports:loan_add")).content.decode()
    logged_in.post(reverse("reports:loan_add") + "?jaar=2025", form)
    loan = Loan.objects.get()
    assert (loan.name, loan.long_term, loan.opening_cents) == ("Lening bus", False, 100000)

    loans = logged_in.get(reverse("reports:loans"), {"jaar": 2025}).content.decode()
    assert "een jaar of korter" in loans
    edit = reverse("reports:loan_edit", args=[loan.pk])
    logged_in.post(edit, form | {"long_term": "ja", "opening_cents": "-5"})
    loan.refresh_from_db()
    assert not loan.long_term
    logged_in.post(edit, form | {"long_term": "ja"})
    loan.refresh_from_db()
    assert loan.long_term


def test_a_loan_is_only_deleted_without_lines(logged_in):  # noqa: F811
    loan = _loan()
    delete = reverse("reports:loan_delete", args=[loan.pk])
    line = reading.mark_loan(_line(_statement(), date(2025, 5, 1), 10000), loan)
    page = logged_in.post(delete, follow=True).content.decode()
    assert "Op deze lening staan nog bankregels." in page
    assert delete not in page
    reading.undo(line)
    logged_in.post(delete)
    assert not Loan.objects.exists()


def test_a_bank_line_is_paid_back_with_interest(logged_in):  # noqa: F811
    line = _line(_statement(), date(2025, 12, 1), -23125)
    book = reverse("bank:loan", args=[line.pk])
    assert book in logged_in.get(reverse("bank:statement")).content.decode()
    # Without a loan: add it first, then back to the line.
    response = logged_in.get(book)
    assert response["Location"] == f"{reverse('reports:loan_add')}?regel={line.pk}"
    response = logged_in.post(response["Location"], {"name": "Bus", "long_term": "ja"})
    loan = Loan.objects.get()
    assert response["Location"] == f"{book}?lening={loan.pk}"

    form = {"loan": loan.pk, "interest_cents": "31,25"}
    counted = logged_in.post(book, form | {"reken": "1"}).content.decode()
    assert "€\xa0200,00" in counted
    line.refresh_from_db()
    assert line.state == State.OPEN
    too_much = logged_in.post(book, form | {"interest_cents": "300"}).content.decode()
    assert "De rente kan niet meer zijn dan je betaalde." in too_much

    page = logged_in.post(book, form, follow=True).content.decode()
    assert "Geboekt op Bus." in page
    assert "data-lening" in page
    line.refresh_from_db()
    assert (line.state, line.loan, line.interest_cents) == (State.LOAN, loan, 3125)
    # Once: a second time (another tab) says so.
    assert "Deze regel was al verwerkt." in logged_in.get(book, follow=True).content.decode()

    assert preview_bank_booking({"id": line.pk})["action"] == "undo_bank_booking"
    undo_bank_booking({"id": line.pk})
    line.refresh_from_db()
    assert (line.state, line.loan, line.interest_cents) == (State.OPEN, None, 0)


def test_money_in_has_no_interest(logged_in):  # noqa: F811
    loan = _loan()
    line = _line(_statement(), date(2025, 3, 1), 1000000)
    book = reverse("bank:loan", args=[line.pk])
    page = logged_in.get(book).content.decode()
    assert "Waarvan rente" not in page
    assert "Geleend" in page
    logged_in.post(book, {"loan": loan.pk})
    assert owed_now(loan) == 1000000


def test_filling_in_the_stock(logged_in):  # noqa: F811
    _begin()
    url = STOCK_PAGE + "?jaar=2025"
    page = logged_in.post(
        url, {"start_cents": "1.250,00", "end_cents": "1.840,00", "reken": "1"}
    ).content.decode()
    assert "€\xa0590,00" in page
    assert not StockCount.objects.exists()

    logged_in.post(url, {"start_cents": "1.250,00", "end_cents": "1.840,00"})
    assert OpeningBalance.current().stock_cents == 125000
    assert StockCount.objects.get().cents == 184000

    # The start of a later year is the end of the one before.
    later = STOCK_PAGE + "?jaar=2026"
    assert 'value="1.840,00"' in logged_in.get(later).content.decode()
    logged_in.post(later, {"start_cents": "1.800,00", "end_cents": ""})
    assert list(StockCount.objects.values_list("year", "cents")) == [(2025, 180000)]
    logged_in.post(url, {"start_cents": "1.250,00", "end_cents": "-1"})
    assert StockCount.objects.get().cents == 180000


def test_no_stock_without_a_balance_sheet_or_in_a_year_to_come(logged_in):  # noqa: F811
    assert logged_in.get(STOCK_PAGE).status_code == 302
    _begin()
    for year in (2024, timezone.localdate().year + 1):
        assert logged_in.get(STOCK_PAGE, {"jaar": year}).status_code == 302


def test_the_reports_name_the_stock_and_the_interest(logged_in):  # noqa: F811
    _begin()
    _borrowed_and_paid(_loan())
    StockCount.objects.create(year=2025, cents=59000)
    for name in ("profit_and_loss", "year_overview"):
        page = logged_in.get(reverse(f"reports:{name}"), {"jaar": 2025}).content.decode()
        assert "Meer voorraad (af van je kosten)" in page
        assert "Rente op leningen" in page
    csv = logged_in.get(reverse("reports:profit_and_loss_csv"), {"jaar": 2025}).content.decode()
    assert "Rente op leningen;31,25" in csv
    assert "Verandering van je voorraad;-590,00" in csv


def test_a_second_loan_added_from_a_bank_line_is_chosen_there(logged_in):  # noqa: F811
    _begin()
    _loan()
    line = _line(_statement(), date(2025, 3, 1), 1000000)
    add = f"{reverse('reports:loan_add')}?regel={line.pk}"
    page = logged_in.get(reverse("bank:loan", args=[line.pk])).content.decode()
    assert add in page
    form = {"name": "Tweede", "lender": "", "long_term": "ja", "opening_cents": "0"}
    page = logged_in.post(add, form, follow=True)
    assert page.context["form"].initial["loan"] == Loan.objects.get(name="Tweede")
