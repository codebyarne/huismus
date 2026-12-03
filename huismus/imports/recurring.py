# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Moneybird's recurring invoices taken over as series (#330, SPEC.md M27).

Moneybird exports each schedule and its lines, not the invoices it made.
Huismus finds the invoice a schedule made last and starts a series from it
(documents.recurring.start_series), so the next draft is a copy of that
invoice. Product-owner decisions of 2026-12-03 (huismus-intern/besluiten.md):

- An invoice matches when it is an issued invoice of the same customer
  (customer number, else name), with the same lines as a set (description,
  quantity, price without VAT, VAT rate) and the same total. The newest one
  wins. No match means no series: the report points to "Periodiek maken…".
- An invoice is in at most one running series, so a second schedule on the
  same invoice finds nothing.
- The next date is Moneybird's when it is after today; otherwise the first
  date in the rhythm of the start date after today, without catching up.
- A schedule that ends before that date is not taken over.
- Keyed on the schedule's Moneybird ID: importing again changes nothing,
  also when the user stopped the series meanwhile.

It runs inside the import's transaction, after the invoices are in, so a
dry run (rolled back) reports exactly what a real import does.
"""

import datetime
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

from huismus.documents.models import Document, RecurringInvoice, RecurringInvoiceDocument
from huismus.documents.recurring import first_date_after, start_series

SOURCE = "moneybird"


@dataclass(frozen=True)
class ScheduleLine:
    description: str
    quantity: Decimal
    unit_price_cents: int  # without VAT
    tax_rate_bp: int


@dataclass(frozen=True)
class Schedule:
    """One row of Moneybird's sheet "Periodieke facturen" with its lines,
    its values already read (frequency is Huismus's month, quarter or
    year)."""

    external_id: str
    customer_number: str
    contact_name: str
    lines: tuple[ScheduleLine, ...]
    total_cents: int  # including VAT
    frequency: str
    start_date: datetime.date
    next_date: datetime.date
    end_date: datetime.date | None


@dataclass
class Outcome:
    """What happened to one schedule, for the report. status is
    "taken_over", "already" (an earlier import took it over), "not_found"
    or "ended"."""

    schedule: Schedule
    status: str
    invoice: Document | None = None
    next_date: datetime.date | None = None

    @property
    def moneybird_next_date(self) -> datetime.date:
        return self.schedule.next_date

    @property
    def moved(self) -> bool:
        """Moneybird's next date had passed, so Huismus chose a later one."""
        return self.next_date is not None and self.next_date != self.schedule.next_date

    @property
    def end_date(self) -> datetime.date | None:
        return self.schedule.end_date


def take_over(schedules: list[Schedule], today: datetime.date) -> list[Outcome]:
    """Starts a series for every schedule that matches an invoice; returns
    what happened to each, in the order given."""
    return [_take_over(schedule, today) for schedule in schedules]


def _take_over(schedule: Schedule, today: datetime.date) -> Outcome:
    if RecurringInvoice.objects.filter(source=SOURCE, external_id=schedule.external_id).exists():
        return Outcome(schedule, "already")
    next_date = _next_date(schedule, today)
    if schedule.end_date is not None and schedule.end_date < next_date:
        return Outcome(schedule, "ended", next_date=next_date)
    invoice = _matching_invoice(schedule)
    if invoice is None:
        return Outcome(schedule, "not_found", next_date=next_date)
    start_series(
        invoice,
        schedule.frequency,
        next_date,
        day=schedule.start_date.day,
        source=SOURCE,
        external_id=schedule.external_id,
    )
    return Outcome(schedule, "taken_over", invoice=invoice, next_date=next_date)


def _next_date(schedule: Schedule, today: datetime.date) -> datetime.date:
    if schedule.next_date > today:
        return schedule.next_date
    return first_date_after(schedule.start_date, schedule.frequency, today)


def _matching_invoice(schedule: Schedule) -> Document | None:
    in_running_series = RecurringInvoiceDocument.objects.filter(series__stopped_on=None).values(
        "document"
    )
    candidates = (
        Document.objects.filter(kind="invoice", status="issued", total_cents=schedule.total_cents)
        .exclude(pk__in=in_running_series)
        .select_related("contact")
        .prefetch_related("lines")
        .order_by("-issue_date", "-pk")
    )
    if schedule.customer_number:
        candidates = candidates.filter(contact__customer_number=schedule.customer_number)
    wanted = _line_set(schedule.lines)
    for invoice in candidates:
        if not schedule.customer_number and invoice.contact.display_name != schedule.contact_name:
            continue
        if _line_set(invoice.lines.all()) == wanted:
            return invoice
    return None


def _line_set(lines) -> Counter:
    """The lines as a multiset: their order doesn't count, how often a line
    occurs does. Equal Decimals hash alike, so 1 and 1.00 are one quantity."""
    return Counter(
        (
            line.description.replace("\r\n", "\n").strip(),
            Decimal(line.quantity),
            line.unit_price_cents,
            line.tax_rate_bp,
        )
        for line in lines
    )
