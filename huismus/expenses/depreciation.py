# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linear depreciation per month (#124).

The source (`docs/belastingregels.md`, section 9): "afschrijving per jaar =
(aanschafkosten - restwaarde) : vermoedelijke gebruiksduur", only over the
part of the year it was used, in months ("3/12 x € 2.500 = € 625"), and at
most 20% of the cost per year, 10% for goodwill.

Money is integer cents (hard rule 1). What is written off up to month k is
rounded half up from the exact share, and each month is the difference, so
the months always add up to cost minus residual, to the cent.
"""

from dataclasses import dataclass
from datetime import date
from functools import cached_property

MAX_PERCENT = 20
MAX_PERCENT_GOODWILL = 10


def max_percent_exceeded(
    cost_cents: int, residual_cents: int, life_years: int, *, goodwill: bool
) -> bool:
    """True if a year's depreciation is more than the source allows."""
    limit = MAX_PERCENT_GOODWILL if goodwill else MAX_PERCENT
    return (cost_cents - residual_cents) * 100 > limit * cost_cents * life_years


@dataclass(frozen=True)
class Plan:
    cost_cents: int
    residual_cents: int
    life_years: int
    start: date

    @cached_property
    def _months(self) -> list[tuple[date, int]]:
        total = self.cost_cents - self.residual_cents
        count = self.life_years * 12
        months, before = [], 0
        for k in range(1, count + 1):
            # Half up: floor((2 * total * k + count) / (2 * count)).
            upto = (2 * total * k + count) // (2 * count)
            index = self.start.month - 1 + k - 1
            months.append((date(self.start.year + index // 12, index % 12 + 1, 1), upto - before))
            before = upto
        return months

    def monthly(self) -> list[tuple[date, int]]:
        """(first day of the month, cents) for every month of the plan."""
        return list(self._months)

    def in_year(self, year: int) -> int:
        return sum(cents for month, cents in self._months if month.year == year)

    def book_value_end(self, year: int) -> int:
        """The book value on 31 December of `year`."""
        written_off = sum(cents for month, cents in self._months if month.year <= year)
        return self.cost_cents - written_off if self.start.year <= year else self.cost_cents
