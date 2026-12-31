# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Closing a year (issue #407): what to go over first, what is kept, and
the warning before a change to that year. Nothing is ever refused."""

from datetime import date, datetime

import pytest
from django.urls import reverse
from django.utils import timezone, translation

from huismus.assistants.tools.expenses import _filed_return
from huismus.business.models import Loan, OpeningBalance, StockCount
from huismus.documents.models import Document
from huismus.expenses.models import Expense, VatRate
from huismus.reports import filing
from huismus.reports.balance_sheet import compute_balance_sheet
from huismus.reports.closing import ClosingError, close_year, differences
from huismus.reports.closing_checks import closing_checks
from huismus.reports.models import VatFiling, YearClosing
from huismus.reports.periods import Period

from ..ledger.test_bank import _line, _statement
from .test_vat_return import _expense, _settings
from .test_vat_return_view import logged_in  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db

SHEET = reverse("reports:balance_sheet") + "?jaar=2025"
CLOSE = reverse("reports:close_year") + "?jaar=2025"
TODAY = date(2026, 1, 12)


@pytest.fixture(autouse=True)
def balance_sheet_begun():
    _settings(kor=False)
    OpeningBalance(starts_on=date(2025, 1, 1), bank_cents=100000).save()


def _close():
    return close_year(2025, now=timezone.now(), today=TODAY)


def _bought(day=date(2025, 11, 3), cents=12100):
    return _expense(day, (cents, 0, VatRate.HIGH))


def _form(expense, day, **more):
    return {
        "date": day,
        "supplier": expense.supplier,
        "description": "",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "1",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-id": str(expense.lines.get().pk),
        "lines-0-description": "Iets",
        "lines-0-amount_cents": "121,00",
        "lines-0-vat_info_cents": "0,00",
        "lines-0-category": "",
        "lines-0-vat_rate": "21",
    } | more


def test_a_change_after_closing_shows_what_differs():
    closing = _close()
    assert differences(closing, compute_balance_sheet(2025)) == []

    _bought()
    closing.refresh_from_db()
    with translation.override("en"):
        rows = differences(closing, compute_balance_sheet(2025))

    # The same accounts in another language: only what changed.
    assert rows[0].is_result
    assert [row.difference_cents for row in rows] == [-12100, -12100]


def test_only_a_year_that_is_over_has_a_balance_sheet_and_is_open():
    with pytest.raises(ClosingError, match="nog niet voorbij"):
        close_year(2026, now=timezone.now(), today=TODAY)
    with pytest.raises(ClosingError, match="geen balans"):
        close_year(2024, now=timezone.now(), today=TODAY)
    _close()
    with pytest.raises(ClosingError, match="al afgesloten"):
        _close()


def _checks():
    checks = closing_checks(compute_balance_sheet(2025), OpeningBalance.current())
    return {check.key: check for check in checks}


def test_the_list_says_what_is_still_open():
    checks = _checks()
    assert "bank" not in checks
    assert [key for key, check in checks.items() if not check.done] == ["btw"]
    assert checks["btw"].url.endswith("?periode=2025-Q1")

    _bought()
    _line(_statement(), date(2025, 5, 1), -5000)
    Document.objects.create(kind="invoice", status="draft", issue_date=date(2025, 12, 5))
    StockCount.objects.create(year=2024, cents=1)
    OpeningBalance.objects.update(stock_cents=500)
    for quarter in (1, 2):
        filing.file_return(Period.parse(f"2025-Q{quarter}", today=TODAY), now=timezone.now())

    checks = _checks()
    assert not any(check.done for check in checks.values())
    assert checks["bank"].text == "1 bankregel is nog niet verwerkt."
    assert checks["btw"].url.endswith("?periode=2025-Q3")
    assert checks["concepten"].text == "1 factuur van 2025 staat nog in concept."
    assert checks["bonnetjes"].text == "1 uitgave heeft geen bonnetje."

    StockCount.objects.create(year=2025, cents=0)
    for quarter in (3, 4):
        filing.file_return(Period.parse(f"2025-Q{quarter}", today=TODAY), now=timezone.now())
    checks = _checks()
    assert checks["voorraad"].done
    assert checks["btw"].done


def test_no_vat_return_on_the_list_under_the_kor():
    _settings(kor=True)
    assert "btw" not in _checks()


def test_closing_and_opening_again(logged_in):  # noqa: F811
    assert CLOSE in logged_in.get(SHEET).content.decode()
    page = logged_in.get(CLOSE).content.decode()
    assert "Loop dit na voordat je het jaar afsluit." in page

    page = logged_in.post(CLOSE, follow=True).content.decode()
    assert "<strong>2025 is afgesloten</strong>" in page
    assert CLOSE not in page
    assert 'id="veranderd"' not in page
    # Closed already: back to the balance sheet.
    assert logged_in.get(CLOSE)["Location"] == SHEET

    _bought()
    page = logged_in.get(SHEET).content.decode()
    assert 'id="veranderd"' in page
    assert "Verschil in je resultaat" in page

    page = logged_in.post(reverse("reports:reopen_year") + "?jaar=2025", follow=True)
    assert "2025 is weer open." in page.content.decode()
    assert not YearClosing.objects.exists()


def test_the_year_that_still_runs_is_not_closed(logged_in):  # noqa: F811
    this_year = timezone.localdate().year
    url = f"{reverse('reports:close_year')}?jaar={this_year}"
    assert logged_in.get(url).status_code == 302
    assert "nog niet voorbij" in logged_in.post(url, follow=True).content.decode()
    assert not YearClosing.objects.exists()


@pytest.mark.parametrize("kor", [True, False])
def test_an_expense_in_a_closed_year_asks_first(logged_in, kor):  # noqa: F811
    _settings(kor=kor)
    expense = _bought()
    _close()
    url = reverse("expenses:edit", args=[expense.pk])

    form = _form(expense, "2025-11-04")
    page = logged_in.post(url, form).content.decode()
    assert "Je sloot 2025 al af." in page
    assert "Je deed al aangifte" not in page
    assert Expense.objects.get().date == date(2025, 11, 3)

    logged_in.post(url, form | {"toch_opslaan": "1"})
    assert Expense.objects.get().date == date(2025, 11, 4)
    # What doesn't count changes without a question.
    logged_in.post(url, _form(expense, "2025-11-04", supplier="Anders"))
    assert Expense.objects.get().supplier == "Anders"


def test_a_filed_return_and_a_closed_year_ask_once(logged_in):  # noqa: F811
    expense = _bought()
    _close()
    filing.file_return(Period.parse("2025-Q4", today=TODAY), now=timezone.now())
    url = reverse("expenses:edit", args=[expense.pk])
    page = logged_in.post(url, _form(expense, "2025-11-04")).content.decode()
    assert "Je sloot 2025 al af." in page
    assert "Je deed al aangifte" in page
    assert page.count('name="toch_opslaan"') == 1


def test_an_invoice_in_a_closed_year_says_so(logged_in):  # noqa: F811
    _close()
    draft = Document.objects.create(kind="invoice", status="draft", issue_date=date(2025, 12, 5))
    page = logged_in.get(reverse("documents:edit", args=[draft.pk])).content.decode()
    assert 'id="in-afgesloten-jaar"' in page


def test_the_assistant_hears_it_too():
    _close()
    answer = _filed_return(filing.NOTHING, filing.counted(_bought()))
    assert answer["closed_year"]["year"] == 2025
    assert "filed_return" not in answer
    same = filing.counted(Expense.objects.get())
    assert _filed_return(same, same) == {}


def test_the_stock_the_opening_balance_and_a_loan_ask_first(logged_in):  # noqa: F811
    _close()
    stock = reverse("reports:stock") + "?jaar=2025"
    form = {"start_cents": "0", "end_cents": "500"}
    assert "Je sloot 2025 al af." in logged_in.post(stock, form).content.decode()
    assert not StockCount.objects.exists()
    logged_in.post(stock, form | {"toch_opslaan": "1"})
    assert StockCount.objects.get().cents == 50000
    # A later year: its own stock asks nothing, the one on 1 January does.
    later = reverse("reports:stock") + "?jaar=2026"
    logged_in.post(later, {"start_cents": "500", "end_cents": "1"})
    assert StockCount.objects.count() == 2
    page = logged_in.post(later, {"start_cents": "400", "end_cents": "1"}).content.decode()
    assert "Je sloot 2025 al af." in page

    add = reverse("reports:loan_add")
    loan = {"name": "Bus", "long_term": "ja", "opening_cents": "100"}
    assert "Je sloot 2025 al af." in logged_in.post(add, loan).content.decode()
    assert logged_in.post(add, loan | {"opening_cents": "0"}).status_code == 302

    opening = reverse("reports:opening_balance") + "?jaar=2025"
    form = {
        "voor": "2025-01-01",
        "starts_on": "2025-01-01",
        "bank_cents": "2.000,00",
        "vat_to_pay_cents": "0",
    }
    assert "Je sloot 2025 al af." in logged_in.post(opening, form).content.decode()
    assert OpeningBalance.current().bank_cents == 100000
    logged_in.post(opening, form | {"toch_opslaan": "1"})
    assert OpeningBalance.current().bank_cents == 200000


def test_vat_paid_in_a_closed_year_asks_first(logged_in):  # noqa: F811
    _expense(date(2025, 5, 3), (12100, 2100, VatRate.HIGH))
    _close()
    url = reverse("reports:vat_payment")
    form = {"periode": "2025-Q2", "paid_on": "2025-07-20", "amount_cents": "21"}
    assert "Je sloot 2025 al af." in logged_in.post(url, form).content.decode()
    assert logged_in.post(url, form | {"toch_opslaan": "1"}).status_code == 302


def test_the_expenses_without_a_receipt(logged_in):  # noqa: F811
    _bought()
    url = reverse("expenses:list")
    page = logged_in.get(url, {"bonnetje": "geen", "jaar": 2025}).content.decode()
    assert "Alleen uitgaven zonder bonnetje." in page
    assert "€\xa0121,00" in page


def test_closed_at_is_kept():
    now = timezone.make_aware(datetime(2026, 1, 12, 9))
    assert close_year(2025, now=now, today=TODAY).closed_at == now
    assert not VatFiling.objects.exists()


def test_the_kept_accounts_dont_depend_on_the_process():
    """VAT_ACCOUNTS is a set: its order differs per start of Huismus."""
    from huismus.ledger.journal import VAT_ACCOUNTS

    _expense(date(2025, 5, 3), (12100, 2100, VatRate.HIGH))
    assert min(VAT_ACCOUNTS) in _close().amounts


def test_saving_without_a_change_asks_nothing(logged_in):  # noqa: F811
    _close()
    stock = reverse("reports:stock") + "?jaar=2025"
    assert logged_in.post(stock, {"start_cents": "0", "end_cents": ""}).status_code == 302
    form = {
        "voor": "2025-01-01",
        "starts_on": "2025-01-01",
        "bank_cents": "1.000,00",
        "vat_to_pay_cents": "0",
    }
    opening = reverse("reports:opening_balance") + "?jaar=2025"
    assert logged_in.post(opening, form).status_code == 302


def test_a_year_before_a_closed_one_asks_too(logged_in):  # noqa: F811
    OpeningBalance.objects.update(starts_on=date(2024, 1, 1))
    _close()
    early, before_the_start = _bought(date(2024, 5, 1)), _bought(date(2023, 5, 1))
    for expense, asks in ((early, True), (before_the_start, False)):
        form = _form(expense, expense.date.isoformat()) | {"lines-0-amount_cents": "50,00"}
        page = logged_in.post(reverse("expenses:edit", args=[expense.pk]), form)
        assert ("Je sloot 2025 al af." in page.content.decode()) is asks


def test_an_investment_in_a_closed_year_asks_first(logged_in):  # noqa: F811
    expense = _bought(cents=121000)
    _close()
    url = reverse("expenses:asset", args=[expense.pk, expense.lines.get().pk])
    form = {
        "name": "Laptop",
        "kind": "inventory",
        "in_use_from": "2025-11-03",
        "life_years": "5",
        "residual_cents": "0",
    }
    assert "Je sloot 2025 al af." in logged_in.post(url, form).content.decode()
    assert not expense.assets.exists()
    logged_in.post(url, form | {"toch_opslaan": "1"})
    assert expense.assets.exists()


def test_deleting_a_loan_names_the_closed_year(logged_in):  # noqa: F811
    loan = Loan.objects.create(name="Bus", opening_cents=100)
    _close()
    page = logged_in.get(reverse("reports:loan_edit", args=[loan.pk])).content.decode()
    assert "Je sloot 2025 al af. Verwijder je dit" in page


def test_a_loan_or_opening_balance_as_shown_asks_nothing(logged_in):  # noqa: F811
    from ..ledger.test_bank import _balance

    loan = Loan.objects.create(name="Bus", opening_cents=800000)
    closing = _close()
    url = reverse("reports:loan_edit", args=[loan.pk])
    form = {"name": "Busje", "lender": "", "long_term": "ja", "opening_cents": "8.000,00"}
    assert logged_in.post(url, form).status_code == 302
    assert "Je sloot 2025" in logged_in.post(url, form | {"opening_cents": "1"}).content.decode()

    # After the first statement the one amount is asked per account.
    _balance(date(2026, 3, 1), 100000, date(2026, 3, 31), 100000)
    url = reverse("reports:opening_balance") + "?jaar=2025"
    page = logged_in.get(url)
    shown = page.context["form"]
    form = {name: shown[name].value() for name in shown.fields}
    form = {k: v.isoformat() if isinstance(v, date) else v for k, v in form.items()}
    assert logged_in.post(url, form | {"voor": "2025-01-01"}).status_code == 302
    assert not differences(closing, compute_balance_sheet(2025))
