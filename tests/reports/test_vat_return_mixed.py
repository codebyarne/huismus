# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The VAT return, the ledger and the year overview with exempt work next
to work with VAT (#282, SPEC.md M52). Exempt revenue is in no box; of the
VAT on costs only the part for work with VAT is input VAT, and all three
count the same cents (huismus/expenses/deduction.py)."""

from datetime import date

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import ExpenseCategory, UsedFor, VatDeductionPercentage, VatRate
from huismus.ledger.accounts import INPUT_VAT, REVENUE_ELSEWHERE
from huismus.ledger.journal import UnbalancedBooking, balances, year_journal
from huismus.reports.periods import Period
from huismus.reports.vat_return import compute_vat_return
from huismus.reports.year_overview import compute_year_overview

pytestmark = pytest.mark.django_db

TODAY = date(2027, 2, 1)


def _period(text):
    return Period.parse(text, today=TODAY)


@pytest.fixture(autouse=True)
def mixed():
    settings = Settings.load()
    for key, value in {
        "business_name": "Voorbeeld Praktijk",
        "address_line1": "Hoofdstraat 1",
        "postal_code": "1234 AB",
        "city": "Amsterdam",
        "kvk_number": "12345678",
        "iban": "NL91ABNA0417164300",
        "email": "info@example.invalid",
        "vat_number": "NL000099998B57",
        "vat_mixed": True,
        "exempt_text": "Vrijgesteld van btw (voorbeeldtekst).",
    }.items():
        setattr(settings, key, value)
    settings.save()


def _invoice(day, *, with_vat=0, exempt=0):
    document = Document.objects.create(
        kind="invoice",
        status="draft",
        issue_date=day,
        contact=Contact.objects.create(company_name="Klant", country="NL"),
    )
    for position, (price, rate, vat_exempt) in enumerate(
        ((with_vat, 2100, False), (exempt, 0, True))
    ):
        if price:
            DocumentLine.objects.create(
                document=document,
                position=position,
                description="Werk",
                quantity="1",
                unit_price_cents=price,
                tax_rate_bp=rate,
                vat_exempt=vat_exempt,
            )
    return issue(document)


def _expense(day, vat, used_for, *, rate=VatRate.HIGH, gross=None):
    category, _new = ExpenseCategory.objects.get_or_create(name="Praktijk")
    return create_expense(
        [ExpenseLineInput("Kosten", gross or vat * 6, vat, category, rate, used_for=used_for)],
        date=day,
        supplier="Leverancier",
    )


def _box(report, code):
    box = next(box for box in report.boxes if box.code == code)
    return box.revenue_cents, box.tax_cents


def test_exempt_revenue_is_in_no_box_and_named_apart():
    _invoice(date(2026, 7, 1), with_vat=30000, exempt=10000)

    report = compute_vat_return(_period("2026-Q3"))

    assert _box(report, "1a") == (30000, 6300)
    assert _box(report, "1e") == (0, 0)
    assert report.exempt_revenue_cents == 10000
    assert not report.not_counted


def test_input_vat_is_whole_none_or_the_share():
    _invoice(date(2026, 7, 1), with_vat=30000, exempt=10000)  # 75%
    _expense(date(2026, 7, 2), 1000, UsedFor.TAXED)
    _expense(date(2026, 7, 3), 1000, UsedFor.EXEMPT)
    _expense(date(2026, 7, 4), 1000, UsedFor.BOTH)

    report = compute_vat_return(_period("2026-Q3"))

    assert report.input_vat_cents == 1000 + 0 + 750
    assert report.share.value == 0.75
    assert report.shared_vat_cents == 1000
    assert report.shared_input_vat_cents == 750
    assert report.not_deductible_cents == 1000 + 250
    assert report.year_correction_cents == 0


def test_reverse_charged_vat_is_owed_whole_and_input_vat_only_for_work_with_vat():
    _invoice(date(2026, 7, 1), with_vat=10000, exempt=10000)  # 50%
    _expense(date(2026, 7, 2), 2100, UsedFor.BOTH, rate=VatRate.REVERSE_EU, gross=10000)

    report = compute_vat_return(_period("2026-Q3"))

    assert _box(report, "4b") == (10000, 2100)
    assert report.input_vat_cents == 1050
    assert report.reverse_charged_input_vat_cents == 1050


def test_the_last_quarter_has_the_correction_in_5b():
    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 11, 1), exempt=30000)
    _expense(date(2026, 2, 2), 1000, UsedFor.BOTH)  # Q1: 100%, deducts 1000

    q4 = compute_vat_return(_period("2026-Q4"))

    # The year: 25%, so 250; Q1 deducted 1000.
    assert q4.year_correction_cents == -750
    assert q4.input_vat_cents == -750


def test_an_own_percentage_is_used_all_year():
    _invoice(date(2026, 7, 1), with_vat=10000, exempt=10000)
    VatDeductionPercentage.objects.create(year=2026, percent_bp=9800)
    _expense(date(2026, 7, 2), 1000, UsedFor.BOTH)

    report = compute_vat_return(_period("2026-Q3"))

    assert report.share.own_percent_bp == 9800
    assert report.input_vat_cents == 980


def test_under_the_kor_nothing_counts_even_with_stored_choices():
    _expense(date(2026, 7, 2), 1000, UsedFor.BOTH)
    settings = Settings.load()
    settings.vat_mixed = False
    settings.kor_enabled = True
    settings.kor_text = "KOR."
    settings.save()

    report = compute_vat_return(_period("2026-Q3"))

    assert report.input_vat_cents == 0
    assert report.share is None


def test_with_plain_vat_stored_choices_still_count():
    # The data wins (product-owner agent 2026-12-19): back to "Ja", a line
    # for exempt work stays no input VAT, or earlier returns would change.
    _expense(date(2026, 7, 2), 1000, UsedFor.EXEMPT)
    settings = Settings.load()
    settings.vat_mixed = False
    settings.save()

    assert compute_vat_return(_period("2026-Q3")).input_vat_cents == 0


def test_the_ledger_and_the_year_overview_count_the_same_cents_as_the_returns():
    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 5, 1), with_vat=10000, exempt=30000)
    _invoice(date(2026, 11, 1), exempt=10000)
    _expense(date(2026, 2, 2), 1000, UsedFor.BOTH)
    _expense(date(2026, 5, 2), 777, UsedFor.BOTH)
    _expense(date(2026, 8, 2), 500, UsedFor.BOTH)  # Q3: no revenue
    _expense(date(2026, 11, 2), 1000, UsedFor.EXEMPT)
    _expense(date(2026, 12, 2), 1210, UsedFor.TAXED)

    returns = sum(compute_vat_return(_period(f"2026-Q{q}")).input_vat_cents for q in range(1, 5))
    try:
        transactions = year_journal(2026)
    except UnbalancedBooking as error:  # pragma: no cover - the failure itself
        pytest.fail(str(error))
    totals = balances(transactions)
    overview = compute_year_overview(2026)

    assert totals[INPUT_VAT] == returns
    assert overview.input_vat_cents == returns
    # Costs are what was paid less the input VAT.
    paid = (1000 + 777 + 500 + 1000 + 1210) * 6
    assert overview.expenses_cents == paid - returns
    # Exempt revenue is revenue, in no box.
    assert totals[REVENUE_ELSEWHERE] == -(30000 + 10000)
    # Over the year the share is 20000 / 60000, per line half-up.
    assert returns == 1210 + 333 + 259 + 167


def test_an_investment_for_both_costs_what_the_ledger_books_after_the_correction():
    # #124 next to #282: bought in Q1 at Q1's share (all with VAT), the
    # year's share is lower; on 31 December the correction goes to the
    # investment's own account, so it holds the cost the plan writes off.
    from huismus.expenses.models import Asset, AssetKind
    from huismus.ledger.accounts import ASSET_ACCOUNTS
    from huismus.ledger.journal import asset_cost_cents

    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 11, 1), exempt=30000)
    expense = _expense(date(2026, 2, 2), 2100, UsedFor.BOTH, gross=12100)
    asset = Asset.objects.create(
        expense=expense,
        name="Laptop",
        kind=AssetKind.INVENTORY,
        in_use_from=date(2026, 2, 1),
        life_years=5,
    )
    expense.lines.update(asset=asset)

    totals = balances(year_journal(2026))
    written_off = ASSET_ACCOUNTS[AssetKind.INVENTORY]

    # The year: 10000 of 40000 with VAT, so a quarter of 2100 is input VAT.
    assert asset_cost_cents(asset) == 12100 - 525
    assert totals[written_off.cost] == asset_cost_cents(asset)
    returns = sum(compute_vat_return(_period(f"2026-Q{q}")).input_vat_cents for q in range(1, 5))
    assert totals[INPUT_VAT] == returns == 525


def _page(client, period):
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    get_user_model().objects.create_user("eigenaar", password="wachtwoord-123")
    client.login(username="eigenaar", password="wachtwoord-123")
    return client.get(reverse("reports:vat_return"), {"periode": period}).content.decode()


def test_the_page_names_exempt_revenue_and_breaks_5b_down(client, settings):
    settings.LANGUAGE_CODE = "nl"
    _invoice(date(2026, 7, 1), with_vat=30000, exempt=10000)  # 75%
    _expense(date(2026, 7, 2), 1000, UsedFor.TAXED)
    _expense(date(2026, 7, 3), 480, UsedFor.EXEMPT)
    _expense(date(2026, 7, 4), 1000, UsedFor.BOTH)

    page = _page(client, "2026-Q3").replace("\xa0", " ")

    assert "Vrijgestelde omzet" in page and "Hoort in geen rubriek." in page
    assert 'id="voorbelasting"' in page
    assert "75,00% van € 10,00 btw, naar je omzet" in page
    assert "€ 4,80 btw, niet aftrekbaar" in page
    assert 'id="correctie"' not in page
    assert "Van gedeelde kosten trekt Huismus elke periode een deel af" in page


def test_the_last_quarter_shows_the_correction_with_the_share_of_the_year(client):
    _invoice(date(2026, 2, 1), with_vat=10000)
    _invoice(date(2026, 11, 1), exempt=30000)
    _expense(date(2026, 2, 2), 1000, UsedFor.BOTH)

    page = _page(client, "2026-Q4")

    assert "Correctie over het jaar" in page
    assert "25,00% over heel 2026" in page
    # No revenue with VAT in Q4: the period deducts nothing of shared costs.
    assert 'id="geen-omzet"' not in page  # no shared line in Q4 itself
    assert 'id="correctie"' not in _page_again(client, "2026")


def _page_again(client, period):
    from django.urls import reverse

    return client.get(reverse("reports:vat_return"), {"periode": period}).content.decode()


def test_a_period_without_revenue_and_an_own_percentage_say_so(client):
    _expense(date(2026, 4, 2), 1000, UsedFor.BOTH)
    page = _page(client, "2026-Q2")
    assert 'id="geen-omzet"' in page

    VatDeductionPercentage.objects.create(year=2026, percent_bp=4000)
    page = _page_again(client, "2026-Q2")
    assert "Eigen percentage voor 2026: 40,00%." in page
    assert "naar je eigen percentage" in page
    assert "Van gedeelde kosten trekt Huismus" not in page


def test_the_csv_has_the_exempt_revenue_and_the_rows_of_5b():
    from huismus.reports.vat_return_csv import rows

    _invoice(date(2026, 7, 1), with_vat=30000, exempt=10000)
    _expense(date(2026, 7, 4), 1000, UsedFor.BOTH)

    descriptions = [row[2] for row in rows(compute_vat_return(_period("2026-Q3")))]

    assert "Vrijgestelde omzet" in descriptions
    assert "Kosten voor werk met btw" in descriptions
    assert any(text.startswith("Gedeelde kosten, 75,00%") for text in descriptions)
