# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How much of the VAT on an expense line is input VAT, with exempt work
next to work with VAT (#282, SPEC.md M52; huismus/expenses/deduction.py;
docs/belastingregels.md section 6, "Gedeeltelijk aftrekbaar")."""

from datetime import date
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.drafts import create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.expenses.deduction import (
    Share,
    input_vat_cents,
    revenue_share,
    share_of,
    year_correction_cents,
)
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import ExpenseLine, UsedFor, VatDeductionPercentage, VatRate
from huismus.reports.periods import Period

pytestmark = pytest.mark.django_db

TODAY = date(2027, 2, 1)


def _period(text):
    return Period.parse(text, today=TODAY)


@pytest.fixture(autouse=True)
def mixed():
    settings = Settings.load()
    for key, value in {
        "business_name": "Voorbeeld",
        "address_line1": "Hoofdstraat 1",
        "postal_code": "1234 AB",
        "city": "Amsterdam",
        "kvk_number": "12345678",
        "iban": "NL91ABNA0417164300",
        "email": "info@example.invalid",
        "vat_number": "NL000099998B57",
        "vat_mixed": True,
        "exempt_text": "Vrijgesteld van btw (voorbeeldtekst).",
        "reverse_charge_text": "Btw verlegd (voorbeeldtekst).",
    }.items():
        setattr(settings, key, value)
    settings.save()


def _invoice(day, *, with_vat=0, exempt=0, zero=0, reverse=0):
    """An issued invoice with a line per kind of revenue (cents, no VAT)."""
    document = Document.objects.create(
        kind="invoice",
        status="draft",
        issue_date=day,
        contact=Contact.objects.create(company_name="Klant", country="NL"),
    )
    kinds = (
        (with_vat, 2100, False, False),
        (exempt, 0, False, True),
        (zero, 0, False, False),
        (reverse, 0, True, False),
    )
    for position, (price, rate, reverse_charge, vat_exempt) in enumerate(kinds):
        if price:
            DocumentLine.objects.create(
                document=document,
                position=position,
                description="Werk",
                quantity="1",
                unit_price_cents=price,
                tax_rate_bp=rate,
                reverse_charge=reverse_charge,
                vat_exempt=vat_exempt,
            )
    return issue(document)


def _line(day, vat, used_for, *, rate=VatRate.HIGH, gross=None):
    expense = create_expense(
        [ExpenseLineInput("Kosten", gross or vat * 6, vat, None, rate, used_for=used_for)],
        date=day,
        supplier="Leverancier",
    )
    return expense.lines.get()


# The share of a period -----------------------------------------------------


def test_the_share_is_revenue_with_vat_over_all_revenue():
    _invoice(date(2026, 7, 1), with_vat=30000, exempt=10000)

    assert revenue_share(date(2026, 7, 1), date(2026, 9, 30)) == Fraction(3, 4)


def test_zero_rated_and_reverse_charged_revenue_count_as_revenue_with_vat():
    _invoice(date(2026, 7, 1), zero=10000, reverse=10000, exempt=20000)

    assert revenue_share(date(2026, 7, 1), date(2026, 9, 30)) == Fraction(1, 2)


def test_a_credit_note_counts_negative():
    invoice = _invoice(date(2026, 7, 1), exempt=10000)
    _invoice(date(2026, 7, 2), with_vat=10000)
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    credit_note.issue_date = date(2026, 8, 1)
    credit_note.save()
    issue(credit_note)

    assert revenue_share(date(2026, 7, 1), date(2026, 9, 30)) == 1


def test_no_revenue_deducts_nothing_and_says_so():
    share = share_of(_period("2026-Q3"))

    assert share.value == 0
    assert share.no_revenue


def test_an_own_percentage_wins_from_the_revenue():
    _invoice(date(2026, 7, 1), with_vat=30000, exempt=10000)
    VatDeductionPercentage.objects.create(year=2026, percent_bp=4000)

    share = share_of(_period("2026-Q3"))

    assert share.value == Fraction(2, 5)
    assert share.own_percent_bp == 4000
    assert share.percent == pytest.approx(40)


# One line ------------------------------------------------------------------


def test_a_line_for_work_with_vat_is_input_vat_whole():
    line = _line(date(2026, 7, 1), 2100, UsedFor.TAXED)

    assert input_vat_cents(line, Share(Fraction(0))) == 2100


def test_a_line_for_exempt_work_is_no_input_vat():
    line = _line(date(2026, 7, 1), 2100, UsedFor.EXEMPT)

    assert input_vat_cents(line, Share(Fraction(1))) == 0


def test_a_line_for_both_is_its_share_half_up():
    line = _line(date(2026, 7, 1), 5, UsedFor.BOTH)

    assert input_vat_cents(line, Share(Fraction(1, 2))) == 3  # 2.5 → 3
    assert input_vat_cents(line, Share(Fraction(1, 3))) == 2  # 1.67 → 2


def test_a_reverse_charged_line_for_both_deducts_its_share():
    line = _line(date(2026, 7, 1), 2100, UsedFor.BOTH, rate=VatRate.REVERSE_EU, gross=10000)

    assert input_vat_cents(line, Share(Fraction(1, 2))) == 1050


def test_a_line_without_vat_is_no_input_vat():
    line = _line(date(2026, 7, 1), 2100, UsedFor.BOTH)
    ExpenseLine.objects.filter(pk=line.pk).update(vat_info_cents=None)
    line.refresh_from_db()

    assert input_vat_cents(line, Share(Fraction(1))) == 0


@given(
    vat=st.integers(min_value=-(10**9), max_value=10**9),
    num=st.integers(min_value=0, max_value=1000),
    den=st.integers(min_value=1, max_value=1000),
)
def test_a_shared_line_never_deducts_more_than_its_vat_nor_less_than_nothing(vat, num, den):
    share = Share(min(Fraction(1), Fraction(num, den)))

    class Line:
        vat_rate = VatRate.HIGH
        vat_info_cents = vat
        used_for = UsedFor.BOTH

    part = input_vat_cents(Line(), share)

    assert min(0, vat) <= part <= max(0, vat)
    assert abs(part - vat * share.value) <= Fraction(1, 2)


# The correction for the year -----------------------------------------------


def test_the_last_quarter_corrects_to_the_share_of_the_year():
    # Q1: all with VAT, Q4: all exempt. The year: half.
    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 11, 1), exempt=10000)
    _line(date(2026, 2, 1), 1000, UsedFor.BOTH)  # Q1 deducts 1000
    _line(date(2026, 11, 1), 1000, UsedFor.BOTH)  # Q4 deducts 0

    # Over the year 1000 of 2000; the periods deducted 1000.
    assert year_correction_cents(_period("2026-Q4")) == 0
    _invoice(date(2026, 12, 1), exempt=20000)
    # Now the year is 10000 of 40000: 25%, so 500; the periods deducted 1000.
    assert year_correction_cents(_period("2026-Q4")) == -500


def test_a_period_without_revenue_is_made_up_at_the_end_of_the_year():
    _line(date(2026, 2, 1), 1000, UsedFor.BOTH)  # Q1: no revenue, deducts 0
    _invoice(date(2026, 8, 1), with_vat=30000, exempt=10000)

    assert year_correction_cents(_period("2026-Q4")) == 750


def test_months_correct_in_december():
    _invoice(date(2026, 1, 5), with_vat=10000)
    _invoice(date(2026, 2, 5), exempt=10000)
    _line(date(2026, 2, 1), 1000, UsedFor.BOTH)  # February deducts 0

    assert year_correction_cents(_period("2026-12")) == 500
    assert year_correction_cents(_period("2026-11")) == 0


def test_no_correction_in_other_periods_with_a_year_or_with_an_own_percentage():
    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 11, 1), exempt=10000)
    _line(date(2026, 11, 1), 1000, UsedFor.BOTH)

    assert year_correction_cents(_period("2026-Q3")) == 0
    assert year_correction_cents(_period("2026")) == 0
    VatDeductionPercentage.objects.create(year=2026, percent_bp=5000)
    assert year_correction_cents(_period("2026-Q4")) == 0


def test_lines_for_one_kind_of_work_need_no_correction():
    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 11, 1), exempt=10000)
    _line(date(2026, 2, 1), 1000, UsedFor.TAXED)
    _line(date(2026, 11, 1), 1000, UsedFor.EXEMPT)

    assert year_correction_cents(_period("2026-Q4")) == 0
