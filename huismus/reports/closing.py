# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A year closed (issue #407, design ronde-110-aanvullen; the owner,
2026-12-31), as a VAT return recorded as filed (reports.filing).

Closing keeps the balance sheet at the end of the year and its result.
From then on the balance sheet page compares that with what it counts now,
so a change in that year shows, whichever way it came in. Huismus warns
before saving an expense, an invoice or what the user filled in for the
balance sheet, but never refuses: a correction stays the user's call."""

from dataclasses import dataclass
from datetime import date, datetime

from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from huismus.business.models import OpeningBalance
from huismus.ledger.accounts import EQUITY, RESULT

from .balance_sheet import BalanceSheet, compute_balance_sheet
from .models import YearClosing


class ClosingError(Exception):
    """A year that can't be closed: a user-facing refusal."""


def amounts(sheet: BalanceSheet) -> dict[str, tuple[str, int]]:
    """Per account its name and what the balance sheet has at the end of
    the year; for equity what it began with, apart from the result."""
    rows = [row for side in (sheet.assets, sheet.liabilities) for h in side for row in h.rows]
    found = {row.number: (row.name, row.end_cents) for row in [*rows, *sheet.equity_changes]}
    found[EQUITY] = (_("Ondernemingsvermogen bij het begin"), sheet.equity_start_cents)
    return found


def close_year(year: int, *, now: datetime, today: date) -> YearClosing:
    if year >= today.year:
        raise ClosingError(_("Dit jaar is nog niet voorbij."))
    sheet = compute_balance_sheet(year)
    if sheet is None:
        raise ClosingError(_("Van dit jaar is er geen balans."))
    try:
        with transaction.atomic():
            return YearClosing.objects.create(year=year, closed_at=now, amounts=amounts(sheet))
    except IntegrityError:
        raise ClosingError(_("Dit jaar is al afgesloten.")) from None


def closed_year_of(*days: date | None) -> int | None:
    """The first closed year a change on one of these days shows in: its
    own, or a later one, whose equity begins with it. Not for a day before
    the balance sheet begins."""
    opening = OpeningBalance.current()
    if opening is None:
        return None
    years = [day.year for day in days if day is not None and day >= opening.starts_on]
    return closed_year_from(min(years)) if years else None


def closed_year_from(year: int) -> int | None:
    """The first closed year from this one on: what a balance sheet begins
    with goes on in every year after it."""
    return YearClosing.objects.filter(year__gte=year).values_list("year", flat=True).first()


@dataclass
class Difference:
    """One amount that is not what it was when the year was closed."""

    number: str
    name: str
    closed_cents: int
    now_cents: int

    @property
    def difference_cents(self) -> int:
        return self.now_cents - self.closed_cents

    @property
    def is_result(self) -> bool:
        return self.number == RESULT


def differences(closing: YearClosing, sheet: BalanceSheet | None) -> list[Difference]:
    """What differs between the amounts kept and those of now, the result
    first. An account without a row is 0; its name is then the one kept."""
    was = closing.amounts
    now = amounts(sheet) if sheet is not None else {}
    rows = []
    for number in dict.fromkeys([RESULT, *now, *was]):
        closed_name, closed_cents = was.get(number, ("", 0))
        name, now_cents = now.get(number, (closed_name, 0))
        if now_cents != closed_cents:
            rows.append(Difference(number, name, closed_cents, now_cents))
    return rows
