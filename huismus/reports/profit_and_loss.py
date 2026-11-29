# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The profit and loss statement per year (issue #109, SPEC.md M28).

The ledger's revenue and cost accounts (huismus/ledger, issue #397) in the
headings of the tax return (`docs/belastingregels.md`, section 7): revenue
under "Opbrengsten", every expense under "Bedrijfskosten", split into the
user's own categories, and the profit. Nothing is counted here: the
auditfile reads the same ledger, and the ledger takes the stored totals
(CLAUDE.md, hard rule 4), so the statement, the auditfile and the year
overview agree to the cent.

Huismus doesn't know purchases of stock, depreciation (#124), or financial
and extraordinary income and expenses, so those headings aren't shown; the
page says so instead of showing a zero.
"""

from dataclasses import dataclass

from django.utils.translation import gettext as _

from huismus.business.models import Settings
from huismus.ledger.accounts import NO_CATEGORY, Kind, chart
from huismus.ledger.journal import balances, year_journal

from .year_overview import CategoryTotal, YearOverview

COST_KINDS = (Kind.COSTS, Kind.COST_OF_SALES)


@dataclass
class ProfitAndLoss:
    year: int
    revenue_cents: int
    # Per category, largest first, and the costs without a category last:
    # they are what's left to sort out.
    cost_lines: list[CategoryTotal]
    # The costs are without their input VAT: the user charges VAT
    # (`Settings.no_vat` is off). Else they are what was paid.
    costs_without_vat: bool

    @property
    def costs_cents(self) -> int:
        return sum(line.amount_cents for line in self.cost_lines)

    @property
    def profit_cents(self) -> int:
        return self.revenue_cents - self.costs_cents

    @property
    def costs_label(self):
        return YearOverview(self.year, shows_input_vat=self.costs_without_vat).costs_label


def compute_profit_and_loss(year: int) -> ProfitAndLoss:
    totals = balances(year_journal(year))
    accounts = chart()
    revenue = -sum(
        totals.get(account.number, 0) for account in accounts if account.kind == Kind.REVENUE
    )
    cost_lines = [
        CategoryTotal(
            name=_("Zonder categorie") if account.number == NO_CATEGORY else account.name,
            amount_cents=totals[account.number],
            uncategorised=account.number == NO_CATEGORY,
        )
        for account in accounts
        if account.kind in COST_KINDS and totals.get(account.number)
    ]
    cost_lines.sort(key=lambda line: (line.uncategorised, -line.amount_cents))
    return ProfitAndLoss(
        year=year,
        revenue_cents=revenue,
        cost_lines=cost_lines,
        costs_without_vat=not Settings.load().no_vat,
    )
