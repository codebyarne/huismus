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

from dataclasses import dataclass, field

from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.expenses.deduction import year_share
from huismus.expenses.models import ExpenseLine, UsedFor
from huismus.ledger.accounts import DEPRECIATION_ACCOUNTS, NO_CATEGORY, Kind, chart
from huismus.ledger.journal import INPUT_VAT_CODE, line_cost_cents, year_journal

COST_KINDS = (Kind.COSTS, Kind.COST_OF_SALES)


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
    pk: int
    name: str
    amount_cents: int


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
    # Costs per project (#234), largest first; what's left of the costs
    # besides these and the depreciation is without a project.
    by_project: list[ProjectTotal] = field(default_factory=list)
    without_project_cents: int = 0

    @property
    def shows_projects(self) -> bool:
        """The year has a line with a project (product-owner agent 2026-12-20)."""
        return bool(self.by_project)

    @property
    def profit_cents(self) -> int:
        return self.revenue_cents - self.expenses_cents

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
            if number not in DEPRECIATION_ACCOUNTS
        ),
        key=lambda category: -category.amount_cents,
    )

    expenses_cents = sum(costs)
    depreciation_cents = sum(by_account.get(number, 0) for number in DEPRECIATION_ACCOUNTS)
    by_project = _by_project(year)
    return YearOverview(
        year=year,
        revenue_cents=sum(q.revenue_cents for q in quarters),
        expenses_cents=expenses_cents,
        input_vat_cents=sum(q.input_vat_cents for q in quarters),
        shows_input_vat=not Settings.load().no_vat,
        monthly_revenue_cents=monthly_revenue,
        quarters=quarters,
        by_category=by_category,
        depreciation_cents=depreciation_cents,
        by_project=by_project,
        without_project_cents=expenses_cents
        - depreciation_cents
        - sum(project.amount_cents for project in by_project),
    )


def _by_project(year: int) -> list[ProjectTotal]:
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
    totals: dict[int, ProjectTotal] = {}
    for line in lines:
        project = line.project
        if project is None:  # not so: the query asks for a project
            continue
        total = totals.setdefault(project.pk, ProjectTotal(project.pk, project.name, 0))
        total.amount_cents += line_cost_cents(line, no_vat, share)
    return sorted(totals.values(), key=lambda project: (-project.amount_cents, project.name))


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
