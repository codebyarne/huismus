# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The schedule of investments of a year (#124, design
ronde-124-investeringen): per investment its cost, its book value on
1 January, what was bought, the depreciation and the book value on
31 December. From the same plan the ledger books (ledger.journal.
asset_plan), so the depreciation here is the statement's to the cent."""

from dataclasses import dataclass

from huismus.business.models import Settings
from huismus.expenses.models import Asset
from huismus.ledger.journal import asset_plan


@dataclass
class AssetRow:
    asset: Asset
    cost_cents: int
    # None: bought this year, so not there on 1 January.
    opening_cents: int | None
    bought_cents: int | None
    depreciation_cents: int
    closing_cents: int
    # The cost is without VAT: its VAT is claimed back (hard rule 7).
    vat_deducted: bool


@dataclass
class AssetSchedule:
    year: int
    rows: list[AssetRow]

    def _sum(self, name: str) -> int:
        return sum(getattr(row, name) or 0 for row in self.rows)

    @property
    def cost_cents(self) -> int:
        return self._sum("cost_cents")

    @property
    def opening_cents(self) -> int:
        return self._sum("opening_cents")

    @property
    def bought_cents(self) -> int:
        return self._sum("bought_cents")

    @property
    def depreciation_cents(self) -> int:
        return self._sum("depreciation_cents")

    @property
    def closing_cents(self) -> int:
        return self._sum("closing_cents")


def compute_asset_schedule(year: int) -> AssetSchedule:
    """The investments bought by the end of `year` that still had
    something to write off in it, or were bought in it. One written off
    completely before the year isn't in it."""
    no_vat = Settings.load().no_vat
    rows = []
    for asset in Asset.objects.filter(expense__date__year__lte=year).select_related("expense"):
        plan = asset_plan(asset, no_vat)
        bought = asset.expense.date.year == year
        opening = None if bought else plan.book_value_end(year - 1)
        depreciation = plan.in_year(year)
        if not bought and not depreciation:
            continue
        rows.append(
            AssetRow(
                asset=asset,
                cost_cents=plan.cost_cents,
                opening_cents=opening,
                bought_cents=plan.cost_cents if bought else None,
                depreciation_cents=depreciation,
                closing_cents=plan.book_value_end(year),
                vat_deducted=not no_vat,
            )
        )
    return AssetSchedule(year=year, rows=rows)
