# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Revenue, costs and profit per project on the year overview (#550,
SPEC.md M53 part 2; product-owner agent 2026-12-20). Revenue per project is
what the lines of issued invoices minus credit notes bring in without VAT,
by invoice date; with prices including VAT each line's share of the
document's subtotal (documents.totals.net_line_totals_cents). "Zonder
project" is the rest of the year's revenue, so every column adds up to the
year: also for an import whose stored totals aren't its lines'."""

from datetime import date
from decimal import Decimal

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.drafts import create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Project, VatRate
from huismus.reports.year_overview import compute_year_overview

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def business():
    settings = Settings.load()
    settings.business_name = "Voorbeeld Praktijk"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Amsterdam"
    settings.kvk_number = "12345678"
    settings.iban = "NL91ABNA0417164300"
    settings.email = "info@example.invalid"
    settings.save()


def _kor():
    settings = Settings.load()
    settings.kor_enabled = True
    settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.save()


def _draft(day, lines, *, kind="invoice", prices_include_vat=False):
    document = Document.objects.create(
        kind=kind,
        status="draft",
        contact=Contact.objects.create(company_name="Klant BV"),
        issue_date=day,
        prices_include_vat=prices_include_vat,
    )
    for position, (quantity, price, rate, project) in enumerate(lines):
        DocumentLine.objects.create(
            document=document,
            position=position,
            description=f"Regel {position + 1}",
            quantity=Decimal(quantity),
            unit_price_cents=price,
            tax_rate_bp=rate,
            project=project,
        )
    return document


def _invoice(day, lines, **kwargs):
    return issue(_draft(day, lines, **kwargs))


def _credit_note(invoice, day):
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    credit_note.issue_date = day
    credit_note.save()
    return issue(credit_note)


def _rows(overview):
    return {p.name: (p.revenue_cents, p.costs_cents, p.profit_cents) for p in overview.by_project}


def _adds_up(overview):
    projects = overview.by_project
    revenue = sum(p.revenue_cents for p in projects) + overview.without_project_revenue_cents
    costs = (
        sum(p.costs_cents for p in projects)
        + overview.without_project_costs_cents
        + overview.depreciation_cents
    )
    return revenue == overview.revenue_cents and costs == overview.expenses_cents


def test_revenue_costs_and_profit_per_project():
    coaching = Project.at_the_bottom("Coaching")
    therapie = Project.at_the_bottom("Therapie")
    _invoice(date(2026, 3, 1), [(4, 7500, 2100, coaching), (2, 8000, 0, therapie)])
    _invoice(date(2026, 4, 1), [(1, 15000, 2100, None)])
    create_expense(
        [ExpenseLineInput("Huur", 12100, 2100, None, VatRate.HIGH, project=therapie)],
        date=date(2026, 3, 5),
    )

    overview = compute_year_overview(2026)

    assert _rows(overview) == {"Coaching": (30000, 0, 30000), "Therapie": (16000, 10000, 6000)}
    assert overview.without_project_revenue_cents == 15000
    assert overview.without_project_costs_cents == 0
    assert overview.shows_projects
    assert _adds_up(overview)


def test_a_year_with_only_revenue_per_project_shows_the_block():
    workshops = Project.at_the_bottom("Workshops")
    _invoice(date(2026, 6, 1), [(1, 20000, 2100, workshops)])

    overview = compute_year_overview(2026)

    assert _rows(overview) == {"Workshops": (20000, 0, 20000)}
    assert overview.shows_projects


def test_a_credit_note_counts_against_its_project_in_its_own_year():
    coaching = Project.at_the_bottom("Coaching")
    invoice = _invoice(date(2025, 12, 1), [(2, 5000, 2100, coaching), (1, 3000, 2100, None)])
    _credit_note(invoice, date(2026, 1, 10))

    assert _rows(compute_year_overview(2025)) == {"Coaching": (10000, 0, 10000)}
    overview = compute_year_overview(2026)
    # The credit note took the project of each line along.
    assert _rows(overview) == {"Coaching": (-10000, 0, -10000)}
    assert overview.without_project_revenue_cents == -3000
    assert _adds_up(overview)


def test_quotes_drafts_and_other_years_do_not_count():
    coaching = Project.at_the_bottom("Coaching")
    quote = _draft(date(2026, 2, 1), [(1, 9900, 2100, coaching)], kind="quote")
    quote.status = "sent"
    quote.save()
    _draft(date(2026, 2, 1), [(1, 9900, 2100, coaching)])
    _invoice(date(2027, 1, 1), [(1, 9900, 2100, coaching)])

    overview = compute_year_overview(2026)

    assert overview.by_project == []
    assert not overview.shows_projects


def test_with_prices_including_vat_the_lines_add_up_to_the_subtotal():
    # 3 × € 10,00 including 21%: the VAT comes out per rate group, not per
    # line, so the lines get their share and the rounding cent goes to one.
    a = Project.at_the_bottom("A")
    b = Project.at_the_bottom("B")
    invoice = _invoice(
        date(2026, 5, 1),
        [(1, 1000, 2100, a), (1, 1000, 2100, b), (1, 1000, 2100, None)],
        prices_include_vat=True,
    )

    overview = compute_year_overview(2026)

    revenue = {p.name: p.revenue_cents for p in overview.by_project}
    assert revenue["A"] + revenue["B"] + overview.without_project_revenue_cents == (
        invoice.subtotal_cents
    )
    # 3.000 − 521 btw = 2.479: 827 (with the rounding cent, the first line), 826, 826.
    assert revenue == {"A": 827, "B": 826}
    assert _adds_up(overview)


def test_with_the_kor_revenue_is_the_invoice_and_costs_are_gross():
    _kor()
    coaching = Project.at_the_bottom("Coaching")
    _invoice(date(2026, 3, 1), [(3, 5000, 0, coaching)])
    create_expense(
        [ExpenseLineInput("Boek", 2420, 420, None, VatRate.HIGH, project=coaching)],
        date=date(2026, 3, 2),
    )

    overview = compute_year_overview(2026)

    assert _rows(overview) == {"Coaching": (15000, 2420, 12580)}
    assert _adds_up(overview)


def test_an_imported_total_that_is_not_its_lines_goes_to_without_project():
    coaching = Project.at_the_bottom("Coaching")
    draft = _draft(date(2026, 3, 1), [(1, 10000, 2100, coaching)])
    # As an import keeps the package's own total (a rounding cent off).
    Document.objects.filter(pk=draft.pk).update(
        status="issued", number="2026-0001", subtotal_cents=10001, total_cents=12101
    )

    overview = compute_year_overview(2026)

    assert _rows(overview) == {"Coaching": (10000, 0, 10000)}
    assert overview.without_project_revenue_cents == 1
    assert _adds_up(overview)


def test_rows_follow_the_order_of_the_projects_page_archived_last():
    old = Project.objects.create(name="Najaar 2025", sort_order=0, archived=True)
    coaching = Project.objects.create(name="Coaching", sort_order=2)
    workshops = Project.objects.create(name="Workshops", sort_order=1)
    Project.objects.create(name="Leeg", sort_order=3)  # nothing this year: no row
    _invoice(
        date(2026, 1, 5),
        [(1, 100, 2100, old), (1, 50000, 2100, coaching), (1, 200, 2100, workshops)],
    )

    overview = compute_year_overview(2026)

    assert [p.name for p in overview.by_project] == ["Workshops", "Coaching", "Najaar 2025"]
