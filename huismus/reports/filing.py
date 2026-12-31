# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A VAT return recorded as filed (issue #377; product-owner agent
2026-11-29, huismus-intern/besluiten.md, "Btw-aangifte afsluiten").

"Ik heb aangifte gedaan" keeps what compute_vat_return() counts for a
finished period. From then on the report compares that with what it counts
now, so a change in the period shows, whichever way it came in (a form,
Verwerken, the bank, an import, the AI connection). Huismus warns before
saving where it can (expenses, the editor, "Toch bewerken"), but never
refuses: a correction stays the user's call.

Each day is in at most one recorded return, so a month inside a recorded
quarter (or a year around one) can't be recorded on its own.

With the KOR, or without VAT for another reason, there is no return: none
of this shows, and nothing can be recorded (CLAUDE.md, hard rule 7). What
was recorded stays, and is back when the user charges VAT again."""

from dataclasses import dataclass
from datetime import date, datetime

from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.ledger.vat_boxes import BOX_LABELS, BOX_ORDER

from .closing import closed_year_of
from .models import VatFiling
from .periods import Period, period_name
from .vat_return import VatReturn, compute_vat_return


class FilingError(Exception):
    """A period that can't be recorded: a user-facing refusal."""


def amounts(report: VatReturn) -> dict:
    """What a VatFiling keeps of a report, in integer cents. "Waarvan
    verlegd" is kept with it, as the page showed it, but differences()
    doesn't compare it on its own: it is part of 5b, which it compares."""
    return {
        "boxes": {box.code: [box.revenue_cents, box.tax_cents] for box in report.boxes},
        "owed": report.owed_cents,
        "input_vat": report.input_vat_cents,
        "reverse_charged": report.reverse_charged_input_vat_cents,
    }


def charges_vat() -> bool:
    """Whether there is a VAT return at all: not under the KOR, nor
    without VAT for another reason."""
    return not Settings.load().no_vat


def filing_for(period: Period) -> VatFiling | None:
    return VatFiling.objects.filter(period=str(period)).first()


def overlapping_filing(period: Period) -> VatFiling | None:
    """Another recorded return that shares a day with this period."""
    return (
        VatFiling.objects.filter(first_day__lte=period.last_day, last_day__gte=period.first_day)
        .exclude(period=str(period))
        .first()
    )


def filing_covering(day: date | None) -> VatFiling | None:
    """The recorded return a day falls in, or None. None too under the KOR:
    then there is no return to warn about."""
    if day is None or not charges_vat():
        return None
    return VatFiling.objects.filter(first_day__lte=day, last_day__gte=day).first()


def filing_covering_any(*days: date | None) -> VatFiling | None:
    """The first recorded return one of these days falls in: an expense's
    date before and after a change."""
    for day in days:
        if found := filing_covering(day):
            return found
    return None


def file_return(period: Period, *, now: datetime) -> VatFiling:
    if not charges_vat():
        raise FilingError(str(_("Je rekent geen btw, dus er is geen aangifte vast te leggen.")))
    if period.last_day >= period.today:
        raise FilingError(str(_("Deze periode is nog niet voorbij.")))
    with transaction.atomic():
        if overlapping_filing(period):
            raise FilingError(str(_("Een deel van deze periode is al vastgelegd.")))
        try:
            return VatFiling.objects.create(
                period=str(period),
                first_day=period.first_day,
                last_day=period.last_day,
                filed_at=now,
                amounts=amounts(compute_vat_return(period)),
            )
        except IntegrityError:
            raise FilingError(str(_("Deze periode is al vastgelegd."))) from None


def undo_filing(period: Period) -> None:
    VatFiling.objects.filter(period=str(period)).delete()


# counted() of an expense that isn't there: a new one, or a deleted one.
NOTHING: tuple[date | None, list] = (None, [])


def line_order(line: tuple[int, int | None, str, str]):
    """A fixed order for (gross, VAT, rate, used for) per line, also when a
    VAT is None: comparing None with a number would fail."""
    gross, vat, rate, used_for = line
    return gross, vat is None, vat or 0, rate, used_for


def counted(expense) -> tuple[date | None, list]:
    """What of an expense counts in a VAT return: its date, and gross, VAT
    and rate per line in a fixed order, and which work the line is for
    (SPEC.md M52: it decides how much VAT counts). NOTHING for a new one.
    Read it before a form validates: validating puts the new date on the
    expense."""
    if expense is None or expense.pk is None:
        return NOTHING
    lines = sorted(
        (
            (line.amount_cents, line.vat_info_cents, line.vat_rate, line.used_for)
            for line in expense.lines.all()
        ),
        key=line_order,
    )
    return expense.date, lines


@dataclass
class Stop:
    """What a change to an expense touches: a recorded VAT return, a year
    the user closed (#407), or both."""

    filing: VatFiling | None = None
    closed_year: int | None = None

    def __bool__(self) -> bool:
        return self.filing is not None or self.closed_year is not None


def needs_confirmation(before, after, *, confirmed: bool) -> Stop | None:
    """What a save must stop for: a change to what was counted, not yet
    confirmed with "Toch opslaan". None: save."""
    if confirmed or before == after:
        return None
    found = Stop(expense_warning(before, after), closed_year_of(before[0], after[0]))
    return found or None


def expense_warning(before: tuple[date | None, list], after: tuple[date | None, list]):
    """The recorded return a change to an expense touches, or None: only
    when something it counts changes (the date, a line more or less, a
    line's gross, VAT, rate or the work it is for), not a receipt, category or description
    (product-owner agent 2026-11-29). Either date may fall in it."""
    if before == after:
        return None
    return filing_covering_any(before[0], after[0])


def document_filing(document, *, issue_date=None, delivery_date=None) -> VatFiling | None:
    """The recorded return an invoice or credit note falls in: by its
    invoice date, or by its delivery date when a line is reverse charged
    (3b counts on the delivery date, vat_return.rows_in_3b). The editor
    passes the dates as typed; a date left empty there, or not passed,
    is the saved one."""
    if document.kind not in ("invoice", "credit_note"):
        return None
    issue_date = issue_date or document.issue_date
    delivery_date = delivery_date or document.delivery_date
    reverse_charged = document.pk and document.lines.filter(reverse_charge=True).exists()
    return filing_covering_any(issue_date, delivery_date if reverse_charged else None)


def filing_name(filing: VatFiling, *, today: date) -> str:
    """The period of a recorded return as the pages name it."""
    return period_name(Period.parse(filing.period, today=today))


@dataclass
class Difference:
    """One amount that is not what it was when the return was recorded."""

    code: str
    # "revenue" or "vat": which column of the box.
    part: str
    filed_cents: int
    now_cents: int

    @property
    def difference_cents(self) -> int:
        return self.now_cents - self.filed_cents

    @property
    def label(self) -> str:
        if self.code == "5a":
            return str(_("Verschuldigde btw"))
        if self.code == "5b":
            return str(_("Voorbelasting"))
        return str(_("Omzet") if self.part == "revenue" else _("Btw"))

    @property
    def title(self) -> str:
        """The box's own title, for the AI connection."""
        return str(BOX_LABELS.get(self.code, self.label))


def differences(filing: VatFiling, *, today: date) -> list[Difference]:
    """What differs between the recorded amounts and those counted now, in
    the order of the return; empty when nothing changed."""
    period = Period.parse(filing.period, today=today)
    was, now = filing.amounts, amounts(compute_vat_return(period))
    rows = []
    for code in BOX_ORDER:
        for index, part in enumerate(("revenue", "vat")):
            before, after = was["boxes"][code][index], now["boxes"][code][index]
            if before != after:
                rows.append(Difference(code, part, before, after))
    for code, key in (("5a", "owed"), ("5b", "input_vat")):
        if was[key] != now[key]:
            rows.append(Difference(code, "vat", was[key], now[key]))
    return rows


def changed_filings(*, today: date) -> list[VatFiling]:
    """The recorded returns that differ from what Huismus counts now: one
    notice on every period of the report names them. Counted anew on every
    view, not cached: a user records a few returns a year, and a cache
    could miss a change that came in another way."""
    if not charges_vat():
        return []
    return [filing for filing in VatFiling.objects.all() if differences(filing, today=today)]
