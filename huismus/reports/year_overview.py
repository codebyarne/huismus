# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Revenue/expenses/profit summary for a calendar year (SPEC.md section
6). Read-only: the ledger's revenue and cost accounts (huismus/ledger,
SPEC.md M38) per month, quarter and category, the same bookings the
auditfile and the profit and loss statement read, so the three never
differ.

Revenue is without VAT, the stored `subtotal_cents` of each document
(SPEC.md M18): the VAT on an invoice isn't the business's own money.
Under the KOR the VAT is 0, so nothing changes there.

Costs are gross, what was paid (CLAUDE.md, hard rule 7). With the KOR
off they are read without VAT and the input VAT is apart (SPEC.md M21,
part 3; product-owner agent 2026-11-07): per expense line at 21, 9 or 0%,
costs = gross - VAT and input VAT = VAT; a reverse charged line or one
without a rate stays gross. Stored amounts are never changed, only read.

Revenue counts on `Document.issue_date` (accrual), not a payment date
(cash) — the same date every other part of this app already treats as
authoritative for a document (numbering, snapshots, PDF dates), not a
tax position on which basis is "correct" for any particular purpose.
huismus-intern/STATUS.md's M6 plan flags this explicitly as a computation choice, not
an assertion, for the owner to weigh in on if their own bookkeeping expects a
cash-basis view instead.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

from django.db.models import Prefetch
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.documents.models import DocumentLine
from huismus.documents.totals import net_line_totals_cents
from huismus.expenses.deduction import year_share
from huismus.expenses.models import ExpenseLine, Project, UsedFor
from huismus.ledger.accounts import (
    DEPRECIATION_ACCOUNTS,
    INTEREST,
    NO_CATEGORY,
    STOCK_CHANGE,
    Kind,
    chart,
)
from huismus.ledger.booking import INPUT_VAT_CODE
from huismus.ledger.costs import line_cost_cents
from huismus.ledger.journal import year_journal
from huismus.ledger.sales import issued

# OTHER: the interest on loans (#110), the only one Huismus books.
COST_KINDS = (Kind.COSTS, Kind.COST_OF_SALES, Kind.OTHER)
# Costs that no expense is for, so they are in no category.
NO_EXPENSE_ACCOUNTS = {*DEPRECIATION_ACCOUNTS, INTEREST, STOCK_CHANGE}


@dataclass
class QuarterTotals:
    quarter: int
    revenue_cents: int = 0
    # Without VAT when the KOR is off (input_vat_cents apart), else gross.
    expenses_cents: int = 0
    input_vat_cents: int = 0

    @property
    def profit_cents(self) -> int:
        return self.revenue_cents - self.expenses_cents


@dataclass
class CategoryTotal:
    name: str
    amount_cents: int
    # The lines without a category, whatever a category happens to be called.
    uncategorised: bool = False


@dataclass
class ProjectTotal:
    """One row of "Per project" (#550): revenue without VAT, costs as the
    rest of the page counts them, and what is left."""

    pk: int
    name: str
    revenue_cents: int = 0
    costs_cents: int = 0

    @property
    def profit_cents(self) -> int:
        return self.revenue_cents - self.costs_cents


@dataclass
class YearOverview:
    year: int
    revenue_cents: int = 0
    expenses_cents: int = 0
    input_vat_cents: int = 0
    # The KOR is off: costs are without VAT and input VAT is shown.
    shows_input_vat: bool = False
    # January first. The quarters' and the year's revenue are sums of these
    # (the bars on the overview, #215): one count, read three ways.
    monthly_revenue_cents: list[int] = field(default_factory=lambda: [0] * 12)
    quarters: list[QuarterTotals] = field(default_factory=list)
    by_category: list[CategoryTotal] = field(default_factory=list)
    # Depreciation of investments (#124): in the costs, not in a category.
    depreciation_cents: int = 0
    # The interest on loans, and the change of the stock: below zero when
    # there is more of it (#110). In the costs, not in a category.
    interest_cents: int = 0
    stock_change_cents: int = 0
    # Revenue and costs per project (#234, #550), in the order of the page
    # Projecten; what's left of the revenue, and of the costs besides these
    # and the depreciation, is without a project.
    by_project: list[ProjectTotal] = field(default_factory=list)
    without_project_revenue_cents: int = 0
    without_project_costs_cents: int = 0

    @property
    def shows_projects(self) -> bool:
        """The year has a line with a project: an invoice, credit note or
        expense line (product-owner agent 2026-12-20)."""
        return bool(self.by_project)

    @property
    def profit_cents(self) -> int:
        return self.revenue_cents - self.expenses_cents

    @property
    def without_project_profit_cents(self) -> int:
        return self.without_project_revenue_cents - self.without_project_costs_cents

    @property
    def depreciation_profit_cents(self) -> int:
        """Depreciation is costs without revenue: in "Per project" its
        profit is below zero, so the column adds up to the year's."""
        return -self.depreciation_cents

    @property
    def costs_label(self):
        return costs_label(self.shows_input_vat)


def costs_label(without_vat: bool):
    """What the costs are called on the page: the one place that says."""
    return _("Kosten zonder btw") if without_vat else _("Kosten")


def compute_year_overview(year: int) -> YearOverview:
    """Revenue is the credit on the revenue accounts: issued invoices minus
    issued credit notes, without VAT, by invoice date (a month can be below
    zero). Costs are the debit on the cost accounts: gross, or without the
    KOR gross minus input VAT; the input VAT is that of box 5b, so not the
    reverse charged VAT that is owed and claimed at once."""
    accounts = {account.number: account for account in chart()}
    monthly_revenue = [0] * 12
    costs = [0] * 4
    input_vat = [0] * 4
    by_account: dict[str, int] = {}
    for transaction in year_journal(year):
        month = transaction.day.month
        for line in transaction.lines:
            kind = accounts[line.account].kind
            if kind == Kind.REVENUE:
                monthly_revenue[month - 1] -= line.cents
            elif kind in COST_KINDS:
                costs[(month - 1) // 3] += line.cents
                by_account[line.account] = by_account.get(line.account, 0) + line.cents
                if line.vat and line.vat.code == INPUT_VAT_CODE:
                    input_vat[(month - 1) // 3] += line.vat.cents
                elif transaction.year_correction:
                    # The correction for the year (#282): what comes off the
                    # costs is input VAT, and the other way round.
                    input_vat[(month - 1) // 3] -= line.cents

    quarters = [
        QuarterTotals(
            quarter=q,
            # The quarter's three months.
            revenue_cents=sum(monthly_revenue[(q - 1) * 3 : q * 3]),
            expenses_cents=costs[q - 1],
            input_vat_cents=input_vat[q - 1],
        )
        for q in range(1, 5)
    ]
    # Per account, so per category: two categories with the same name stay
    # apart. What an expense's lines leave of its amount is without a
    # category, so the categories always add up to the costs.
    by_category = sorted(
        (
            CategoryTotal(
                name=str(_("Zonder categorie")) if number == NO_CATEGORY else accounts[number].name,
                amount_cents=cents,
                uncategorised=number == NO_CATEGORY,
            )
            for number, cents in by_account.items()
            if number not in NO_EXPENSE_ACCOUNTS
        ),
        key=lambda category: -category.amount_cents,
    )

    expenses_cents = sum(costs)
    revenue_cents = sum(monthly_revenue)
    depreciation_cents = sum(by_account.get(number, 0) for number in DEPRECIATION_ACCOUNTS)
    by_project = _by_project(year)
    return YearOverview(
        year=year,
        revenue_cents=revenue_cents,
        expenses_cents=expenses_cents,
        input_vat_cents=sum(q.input_vat_cents for q in quarters),
        shows_input_vat=not Settings.load().no_vat,
        monthly_revenue_cents=monthly_revenue,
        quarters=quarters,
        by_category=by_category,
        depreciation_cents=depreciation_cents,
        interest_cents=by_account.get(INTEREST, 0),
        stock_change_cents=by_account.get(STOCK_CHANGE, 0),
        by_project=by_project,
        without_project_revenue_cents=revenue_cents
        - sum(project.revenue_cents for project in by_project),
        without_project_costs_cents=expenses_cents
        - depreciation_cents
        - sum(project.costs_cents for project in by_project),
    )


def _by_project(year: int) -> list[ProjectTotal]:
    """Revenue and costs per project in the year, in the order of the page
    Projecten, archived ones last (product-owner agent 2026-12-20); a
    project with neither has no row."""
    totals: dict[int, ProjectTotal] = {}

    def row(project) -> ProjectTotal:
        return totals.setdefault(project.pk, ProjectTotal(project.pk, project.name))

    for project, cents in _revenue_by_project(year):
        row(project).revenue_cents += cents
    for project, cents in _costs_by_project(year):
        row(project).costs_cents += cents
    order = {
        pk: place
        for place, pk in enumerate(
            Project.objects.order_by("archived", "sort_order", "name").values_list("pk", flat=True)
        )
    }
    return sorted(
        (total for total in totals.values() if total.revenue_cents or total.costs_cents),
        key=lambda total: order[total.pk],
    )


def _revenue_by_project(year: int) -> Iterator[tuple[Project, int]]:
    """What each line with a project of an issued invoice or credit note
    brings in without VAT, by invoice date; a credit note's below zero, as
    in the ledger. Per line from the one totals function: with prices
    including VAT the VAT comes out per rate group, so each line gets its
    share of it (net_line_totals_cents), and a document's lines add up to
    its subtotal."""
    documents = (
        issued()
        .filter(issue_date__year=year, lines__project__isnull=False)
        .distinct()
        .prefetch_related(
            Prefetch("lines", queryset=DocumentLine.objects.select_related("project"))
        )
    )
    for document in documents:
        sign = -1 if document.kind == "credit_note" else 1
        lines = list(document.lines.all())
        nets = net_line_totals_cents(lines, prices_include_vat=document.prices_include_vat)
        for line, cents in zip(lines, nets, strict=True):
            if line.project is not None:
                yield line.project, sign * cents


def _costs_by_project(year: int) -> Iterator[tuple[Project, int]]:
    """What the lines of each project cost in the year, as the ledger books
    them (line_cost_cents, the one place; a line for both kinds of work at
    the share of the year, as after the correction of 31 December). A line
    of an investment is depreciation, not costs of its project."""
    no_vat = Settings.load().no_vat
    lines = list(
        ExpenseLine.objects.filter(
            expense__date__year=year, project__isnull=False, asset__isnull=True
        )
        .select_related("project", "expense")
        .order_by("pk")
    )
    # The share of the year, only worked out when a line needs it: it reads
    # the revenue of the whole year.
    shared = any(line.used_for == UsedFor.BOTH for line in lines)
    share = year_share(year) if shared else None
    for line in lines:
        if line.project is not None:  # always: the query asks for a project
            yield line.project, line_cost_cents(line, no_vat, share)


# The per-quarter chart on the year overview has four gridlines above zero.
CHART_STEPS = 4


def chart_step(max_cents: int) -> int:
    """The distance between gridlines, in cents: the smallest "round"
    amount (1, 2, 2.5 or 5 times a power of ten, in euros) of which
    CHART_STEPS cover the highest bar. With nothing to show, € 1.000."""
    if max_cents <= 0:
        return 100000
    magnitude = 100  # € 1
    while True:
        # 1, 2, 2.5 and 5 times the magnitude (which is always a multiple
        # of 100, so the 2.5 step stays a whole number of cents).
        for step in (magnitude, 2 * magnitude, magnitude * 5 // 2, 5 * magnitude):
            if step * CHART_STEPS >= max_cents:
                return step
        magnitude *= 10
