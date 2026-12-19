# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recording a VAT return as filed (issue #377; product-owner agent
2026-11-29, huismus-intern/besluiten.md, "Btw-aangifte afsluiten").

Huismus keeps the amounts it counted for a period when the user says the
return is filed, and from then on compares them with what it counts now.
Recording changes no document, expense or amount."""

from datetime import UTC, date, datetime

import pytest

from huismus.expenses.adding import delete_expense
from huismus.expenses.models import Expense, VatRate
from huismus.reports.filing import (
    FilingError,
    changed_filings,
    differences,
    file_return,
    filing_covering,
    filing_for,
    overlapping_filing,
    undo_filing,
)
from huismus.reports.models import VatFiling
from huismus.reports.periods import YEAR, Period

from .test_vat_return import _expense, _invoice, _settings

pytestmark = pytest.mark.django_db

TODAY = date(2026, 11, 7)
NOW = datetime(2026, 10, 14, 9, 30, tzinfo=UTC)
Q3 = Period.parse("2026-Q3", today=TODAY)


@pytest.fixture(autouse=True)
def kor_off():
    _settings(kor=False)


def _filed_q3():
    _invoice(date(2026, 7, 1), (10000, 2100, False))
    _expense(date(2026, 8, 3), (1210, 210, VatRate.HIGH))
    return file_return(Q3, now=NOW)


def test_recording_keeps_the_amounts_per_box_as_counted_now():
    filing = _filed_q3()

    assert filing.period == "2026-Q3"
    assert (filing.first_day, filing.last_day) == (date(2026, 7, 1), date(2026, 9, 30))
    assert filing.filed_at == NOW
    assert filing.amounts["boxes"]["1a"] == [10000, 2100]
    assert filing.amounts["boxes"]["1b"] == [0, 0]
    assert filing.amounts["owed"] == 2100
    assert filing.amounts["input_vat"] == 210
    assert filing.amounts["reverse_charged"] == 0
    assert differences(filing, today=TODAY) == []


def test_a_change_afterwards_shows_as_a_difference():
    filing = _filed_q3()
    _expense(date(2026, 9, 1), (121, 21, VatRate.HIGH))

    rows = differences(filing, today=TODAY)

    assert [(row.code, row.filed_cents, row.now_cents, row.difference_cents) for row in rows] == [
        ("5b", 210, 231, 21)
    ]
    assert changed_filings(today=TODAY) == [filing]


def test_a_box_differs_in_revenue_and_vat_on_rows_of_their_own():
    filing = _filed_q3()
    _invoice(date(2026, 9, 2), (1000, 2100, False))

    rows = differences(filing, today=TODAY)

    assert [(row.code, row.part, row.difference_cents) for row in rows] == [
        ("1a", "revenue", 1000),
        ("1a", "vat", 210),
        ("5a", "vat", 210),
    ]


def test_deleting_an_expense_in_the_period_is_a_difference_too():
    filing = _filed_q3()
    delete_expense(Expense.objects.get())

    assert [row.code for row in differences(filing, today=TODAY)] == ["5b"]


def test_only_a_finished_period_can_be_recorded():
    current = Period.parse("2026-Q4", today=TODAY)
    with pytest.raises(FilingError):
        file_return(current, now=NOW)
    assert not VatFiling.objects.exists()


def test_a_period_is_recorded_once():
    _filed_q3()
    with pytest.raises(FilingError):
        file_return(Q3, now=NOW)
    assert VatFiling.objects.count() == 1


def test_every_day_is_in_at_most_one_recorded_return():
    _filed_q3()
    august = Period.parse("2026-08", today=TODAY)
    year = Period.parse("2025", today=TODAY)
    whole_2026 = Period(YEAR, 2026, 0, date(2027, 2, 1))

    assert overlapping_filing(august).period == "2026-Q3"
    assert overlapping_filing(whole_2026).period == "2026-Q3"
    assert overlapping_filing(year) is None
    with pytest.raises(FilingError):
        file_return(august, now=NOW)


def test_the_recorded_return_covering_a_day():
    _filed_q3()

    assert filing_covering(date(2026, 8, 15)).period == "2026-Q3"
    assert filing_covering(date(2026, 10, 1)) is None
    assert filing_covering(None) is None


def test_undo_forgets_the_amounts_and_nothing_else():
    _filed_q3()
    undo_filing(Q3)

    assert filing_for(Q3) is None
    assert Expense.objects.count() == 1
    # Undoing what isn't there does nothing.
    undo_filing(Q3)


def test_with_the_kor_nothing_is_recorded_or_shown():
    filing = _filed_q3()
    _expense(date(2026, 9, 1), (121, 21, VatRate.HIGH))
    _settings(kor=True)

    assert changed_filings(today=TODAY) == []
    assert filing_covering(date(2026, 8, 15)) is None
    with pytest.raises(FilingError):
        file_return(Period.parse("2026-Q2", today=TODAY), now=NOW)
    # Kept, and back when the KOR is off again.
    _settings(kor=False)
    assert changed_filings(today=TODAY) == [filing]


def test_lines_with_the_same_gross_and_no_vat_compare_without_failing():
    """Found in review: sorting (gross, None, rate) next to (gross, 21,
    rate) compared None with a number."""
    from huismus.expenses.lines import ExpenseLineInput, create_expense
    from huismus.reports.filing import counted

    expense = create_expense(
        [
            ExpenseLineInput("Een", 1000, None, None, ""),
            ExpenseLineInput("Twee", 1000, 174, None, VatRate.HIGH),
        ],
        date=date(2026, 8, 1),
    )

    assert counted(expense)[1] == [(1000, 174, "21", "taxed"), (1000, None, "", "taxed")]
