# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The stock of the business (issue #110, design ronde-110-aanvullen): what
there was to sell when the balance sheet began and at the end of each year
the user filled in. The difference between two of those is in the costs of
the last year: bought and still there, or sold from what was there."""

from collections.abc import Iterator
from datetime import date

from django.utils.translation import gettext as _

from huismus.business.models import OpeningBalance, StockCount

from .accounts import STOCK, STOCK_CHANGE
from .booking import GENERAL, Line, Transaction


def _counts(opening: OpeningBalance) -> list[StockCount]:
    """From the year the balance sheet begins: before it there is none."""
    return list(StockCount.objects.filter(year__gte=opening.starts_on.year))


def stock_at_start(opening: OpeningBalance, year: int) -> int:
    """The stock on 1 January of `year`, or the day the balance sheet
    begins: the last one filled in before."""
    earlier = [count.cents for count in _counts(opening) if count.year < year]
    return earlier[-1] if earlier else opening.stock_cents


def stock_bookings(
    opening: OpeningBalance | None, first_day: date, last_day: date
) -> Iterator[Transaction]:
    """The change of the stock, on 31 December of each year filled in."""
    if opening is None:
        return
    before = opening.stock_cents
    for count in _counts(opening):
        day, change = date(count.year, 12, 31), count.cents - before
        before = count.cents
        if first_day <= day <= last_day and change:
            yield Transaction(
                GENERAL,
                day,
                _("Voorraad %(year)s") % {"year": count.year},
                f"voorraad-{count.year}",
                lines=[Line(STOCK, change), Line(STOCK_CHANGE, -change)],
            )
