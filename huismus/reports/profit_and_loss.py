# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The profit and loss statement per year (issue #109, SPEC.md M28).

The year overview's figures, which are the ledger's revenue and cost
accounts (huismus/ledger, issue #397), in the headings of the tax return
(`docs/belastingregels.md`, section 7): revenue under "Opbrengsten", every
expense under "Bedrijfskosten", split into the user's own categories, and
the profit. Nothing is counted here, and the auditfile reads the same
ledger, so the statement, the auditfile and the year overview agree to the
cent (CLAUDE.md, hard rule 4).

Depreciation of investments (#124) has its own heading, shown only when
there is any. So have the change of the stock and the interest on loans
(#110). Huismus doesn't know extraordinary income and expenses, so that
heading isn't shown.
"""

from dataclasses import dataclass

from .year_overview import CategoryTotal, compute_year_overview, costs_label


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
    # The year overview's, so the profit is counted in one place (hard rule 4).
    profit_cents: int
    depreciation_cents: int = 0
    interest_cents: int = 0
    # Below zero: more stock than at the start of the year.
    stock_change_cents: int = 0

    @property
    def costs_cents(self) -> int:
        return sum(line.amount_cents for line in self.cost_lines)

    @property
    def costs_label(self):
        return costs_label(self.costs_without_vat)


def compute_profit_and_loss(year: int) -> ProfitAndLoss:
    overview = compute_year_overview(year)
    return ProfitAndLoss(
        year=year,
        revenue_cents=overview.revenue_cents,
        cost_lines=sorted(
            overview.by_category,
            key=lambda line: (line.uncategorised, -line.amount_cents),
        ),
        costs_without_vat=overview.shows_input_vat,
        profit_cents=overview.profit_cents,
        depreciation_cents=overview.depreciation_cents,
        interest_cents=overview.interest_cents,
        stock_change_cents=overview.stock_change_cents,
    )
