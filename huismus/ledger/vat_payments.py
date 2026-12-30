# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which VAT return a payment to (or from) the Belastingdienst was for, and
the cents between the two (issue #110; the owner, 2026-12-30).

Huismus counts VAT in cents, but people pay whole euros. Without this the
cents of every return would stay on the balance sheet as VAT to pay. So a
payment within MAX_ROUNDING_CENTS of what a finished period came to is
taken as the payment of that period, and the ledger books the difference
as rounding. Any other payment is booked for what it is, and the rest
stays to pay: a difference of more than a few euros is not rounding.

Nothing is stored: it is worked out from the bookings each time.
"""

import calendar
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta

# A return has six amounts Huismus counts (1a, 1b, 2a, 4a, 4b and 5b), each
# less than a euro from its whole number.
MAX_ROUNDING_CENTS = 600
# How many finished periods back a payment is looked for: two quarters is
# long enough for one paid late, and short enough to stay a likely match.
MONTHS_BACK, QUARTERS_BACK, YEARS_BACK = 6, 2, 1


@dataclass(frozen=True)
class Paid:
    """A payment on a day: positive to the Belastingdienst, negative back."""

    key: int
    day: date
    cents: int


def roundings(
    payments: Iterable[Paid],
    vat_by_day: dict[date, int],
    opening: tuple[date, int] | None = None,
) -> dict[int, int]:
    """Per payment (by its key) what its period came to minus what was
    paid; a payment without a period isn't in it. `vat_by_day` is the VAT
    owed per day, input VAT off. `opening` is the first day of the balance
    sheet and the VAT still to pay then: for a payment from that day on it
    stands for every period before it. A period is paid once."""
    found: dict[int, int] = {}
    used: list[tuple[date, date]] = []
    for payment in sorted(payments, key=lambda p: (p.day, p.key)):
        for first, last, owed in _candidates(payment.day, vat_by_day, opening):
            difference = owed - payment.cents
            same_way = (owed > 0) == (payment.cents > 0)
            overlaps = any(first <= end and start <= last for start, end in used)
            if owed and same_way and not overlaps and abs(difference) < MAX_ROUNDING_CENTS:
                found[payment.key] = difference
                used.append((first, last))
                break
    return found


def _candidates(
    day: date, vat_by_day: dict[date, int], opening: tuple[date, int] | None
) -> Iterator[tuple[date, date, int]]:
    """The finished periods a payment on `day` can be for, the latest of
    each kind first: quarters, then months, then the year."""
    start = opening[0] if opening and opening[0] <= day else None
    for first, last in _finished_periods(day):
        if start is not None and last < start:
            continue
        owed = sum(c for on, c in vat_by_day.items() if max(first, start or first) <= on <= last)
        # The balance sheet begins within this period: what was still to pay
        # then is its first part.
        if start is not None and opening is not None and first < start:
            owed += opening[1]
        yield first, last, owed
    if start is not None and opening is not None:
        yield date.min, start - timedelta(days=1), opening[1]


def _finished_periods(day: date) -> Iterator[tuple[date, date]]:
    for months, count in ((3, QUARTERS_BACK), (1, MONTHS_BACK), (12, YEARS_BACK)):
        # Months since year 0; the period `day` is in starts at a multiple.
        current = (day.year * 12 + day.month - 1) // months * months
        for back in range(1, count + 1):
            first = current - back * months
            last = first + months - 1
            yield _month_start(first), _month_end(last)


def _month_start(index: int) -> date:
    return date(index // 12, index % 12 + 1, 1)


def _month_end(index: int) -> date:
    year, month = index // 12, index % 12 + 1
    return date(year, month, calendar.monthrange(year, month)[1])
