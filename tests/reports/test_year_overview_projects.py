# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Costs per project on the year overview (#234, SPEC.md M53; product-owner
agent 2026-12-20). What each line costs as the ledger books it
(ledger.journal.line_cost_cents): gross with the KOR, without VAT
otherwise, with exempt work at the share of the year. A line of an
investment counts as depreciation, not in a project. The projects, "Zonder
project" and the depreciation add up to the costs of the year."""

from datetime import date

import pytest

from huismus.documents.models import Document
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, Project, UsedFor, VatRate
from huismus.reports.year_overview import compute_year_overview

from ..export.test_xaf import _set_no_vat
from ..ledger.test_assets import _laptop

pytestmark = pytest.mark.django_db


def _line(gross, vat, project, *, rate=VatRate.HIGH, used_for=UsedFor.TAXED):
    return ExpenseLineInput("", gross, vat, None, rate, used_for=used_for, project=project)


def _totals(overview):
    return {p.name: p.costs_cents for p in overview.by_project}


def _adds_up(overview):
    return (
        sum(p.costs_cents for p in overview.by_project)
        + overview.without_project_costs_cents
        + overview.depreciation_cents
        == overview.expenses_cents
    )


def test_a_year_without_a_project_has_no_block():
    create_expense([_line(1210, 210, None)], date=date(2026, 3, 1))

    overview = compute_year_overview(2026)

    assert overview.by_project == []
    assert not overview.shows_projects


@pytest.mark.parametrize("kor", [False, True])
def test_costs_per_project_are_without_vat_or_gross_with_the_kor(kor):
    _set_no_vat(kor)
    workshops = Project.at_the_bottom("Workshops")
    coaching = Project.at_the_bottom("Coaching")
    create_expense(
        [_line(18150, 3150, workshops), _line(1210, 100, None, rate=VatRate.LOW)],
        date=date(2026, 3, 14),
    )
    create_expense([_line(6050, 1050, coaching)], date=date(2026, 5, 2))
    create_expense([_line(2420, 420, workshops)], date=date(2026, 9, 9))
    create_expense([_line(9999, 0, workshops, rate=VatRate.ZERO)], date=date(2025, 12, 31))

    overview = compute_year_overview(2026)

    if kor:
        assert _totals(overview) == {"Workshops": 20570, "Coaching": 6050}
        assert overview.without_project_costs_cents == 1210
    else:
        assert _totals(overview) == {"Workshops": 17000, "Coaching": 5000}
        assert overview.without_project_costs_cents == 1110
    assert [p.name for p in overview.by_project] == ["Workshops", "Coaching"]
    assert overview.shows_projects
    assert _adds_up(overview)


def test_an_archived_project_still_counts():
    done = Project.objects.create(name="Najaar 2025", archived=True)
    create_expense([_line(1210, 210, done)], date=date(2026, 1, 8))

    overview = compute_year_overview(2026)

    assert _totals(overview) == {"Najaar 2025": 1000}


def test_an_expense_without_lines_is_without_a_project():
    project = Project.at_the_bottom("Workshops")
    create_expense([_line(1210, 210, project)], date=date(2026, 2, 1))
    Expense.objects.create(date=date(2026, 2, 3), amount_cents=500)

    overview = compute_year_overview(2026)

    assert overview.without_project_costs_cents == 500
    assert _adds_up(overview)


def test_an_investment_counts_as_depreciation_not_in_its_project():
    _set_no_vat(False)
    project = Project.at_the_bottom("Opleiding")
    expense, _asset = _laptop()
    expense.lines.update(project=project)

    overview = compute_year_overview(2026)

    # Only the cable (2.420 gross, 420 VAT) is costs of the project.
    assert _totals(overview) == {"Opleiding": 2000}
    assert overview.depreciation_cents > 0
    assert _adds_up(overview)


def _mixed():
    """Exempt work next to work with VAT, with what issuing needs."""
    from ..reports.test_vat_return_mixed import mixed

    mixed.__wrapped__()


def _revenue(day, *, with_vat, exempt):
    """An issued invoice with revenue with VAT and exempt revenue."""
    from ..reports.test_vat_return_mixed import _invoice

    return _invoice(day, with_vat=with_vat, exempt=exempt)


def test_with_exempt_work_shared_costs_count_at_the_share_of_the_year():
    _mixed()
    _revenue(date(2026, 2, 1), with_vat=30000, exempt=10000)
    _revenue(date(2026, 8, 1), with_vat=10000, exempt=30000)
    therapy = Project.at_the_bottom("Therapie")
    coaching = Project.at_the_bottom("Coaching")
    create_expense([_line(12100, 2100, therapy, used_for=UsedFor.EXEMPT)], date=date(2026, 3, 1))
    create_expense([_line(12100, 2100, coaching, used_for=UsedFor.BOTH)], date=date(2026, 3, 2))
    create_expense([_line(6050, 1050, None, used_for=UsedFor.BOTH)], date=date(2026, 9, 2))
    assert Document.objects.filter(status="issued").count() == 2

    overview = compute_year_overview(2026)

    # The year is half with VAT: half of the shared VAT is input VAT.
    assert _totals(overview) == {"Therapie": 12100, "Coaching": 11050}
    assert overview.without_project_costs_cents == 5525
    assert _adds_up(overview)
