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


Period = tuple[date, date]


@dataclass(frozen=True)
class Paid:
    """A payment on a day: positive to the Belastingdienst, negative back.
    `period` is the first and last day of its return, when that is known."""

    key: int
    day: date
    cents: int
    period: Period | None = None


@dataclass(frozen=True)
class ReturnPaid:
    """The return a payment was for: its days, what it came to, and that
    minus what was paid."""

    first: date
    last: date
    owed_cents: int
    difference_cents: int

    @property
    def rounding_cents(self) -> int:
        """What the ledger books as rounding: nothing for a difference that
        is more than that, so the rest stays to pay."""
        paid = self.owed_cents - self.difference_cents
        same_way = (self.owed_cents > 0) == (paid > 0)
        close = abs(self.difference_cents) < MAX_ROUNDING_CENTS
        return self.difference_cents if self.owed_cents and same_way and close else 0


def returns_paid(
    payments: Iterable[Paid],
    vat_by_day: dict[date, int],
    opening: tuple[date, int] | None = None,
) -> dict[int, ReturnPaid]:
    """Per payment (by its key) the return it was for; a payment that fits
    none isn't in it. `vat_by_day` is the VAT owed per day, input VAT off.
    `opening` is the first day of the balance sheet and the VAT still to pay
    then: for a payment from that day on it stands for every period before
    it. A period is paid once, and one the user named goes first."""
    found: dict[int, ReturnPaid] = {}
    used: list[Period] = []
    ordered = sorted(payments, key=lambda p: (p.day, p.key))
    for payment in ordered:
        if payment.period is not None:
            first, last = payment.period
            taken, owed = _owed(first, last, payment.day, vat_by_day, opening)
            found[payment.key] = ReturnPaid(first, last, owed, owed - payment.cents)
            used.append(taken)
    for payment in ordered:
        if payment.period is not None:
            continue
        for (first, last), owed in _candidates(payment.day, vat_by_day, opening):
            candidate = ReturnPaid(first, last, owed, owed - payment.cents)
            overlaps = any(first <= end and start <= last for start, end in used)
            if not overlaps and _fits(candidate):
                found[payment.key] = candidate
                used.append((first, last))
                break
    return found


def _fits(candidate: ReturnPaid) -> bool:
    exact = candidate.owed_cents != 0 and candidate.difference_cents == 0
    return exact or candidate.rounding_cents != 0


def _owed(
    first: date,
    last: date,
    paid_on: date,
    vat_by_day: dict[date, int],
    opening: tuple[date, int] | None,
) -> tuple[Period, int]:
    """What a period came to, and the days that stands for. Once the balance
    sheet has begun, what was still to pay then is the first part of a period
    it begins in, and all of a period before it."""
    if opening is None or opening[0] > paid_on:
        start = None
    else:
        start, still_to_pay = opening
    if start is not None and last < start:
        return (date.min, start - timedelta(days=1)), still_to_pay
    owed = sum(c for on, c in vat_by_day.items() if max(first, start or first) <= on <= last)
    if start is not None and first < start:
        owed += still_to_pay
    return (first, last), owed


def _candidates(
    day: date, vat_by_day: dict[date, int], opening: tuple[date, int] | None
) -> Iterator[tuple[Period, int]]:
    """The finished periods a payment on `day` can be for, the latest of
    each kind first: quarters, then months, then the year; and last what was
    still to pay when the balance sheet began."""
    before_the_start = None
    for first, last in _finished_periods(day):
        period, owed = _owed(first, last, day, vat_by_day, opening)
        if period == (first, last):
            yield period, owed
        else:
            before_the_start = (period, owed)
    if before_the_start is None and opening is not None and opening[0] <= day:
        before_the_start = ((date.min, opening[0] - timedelta(days=1)), opening[1])
    if before_the_start is not None:
        yield before_the_start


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
