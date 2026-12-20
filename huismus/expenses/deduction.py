# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How much of the VAT on an expense line is input VAT, with exempt work
next to work with VAT (#282, SPEC.md M52; decided by the owner on
2026-12-19, huismus-intern/besluiten.md; CLAUDE.md, hard rule 7). The one
place that works it out: the VAT return, the ledger (and with it the year
overview, the profit and loss account and the auditfile) all ask here, so
they count the same cents.

The rules, from docs/belastingregels.md section 6, "Gedeeltelijk
aftrekbaar":

- A line for work with VAT: all of its VAT is input VAT. For exempt work:
  none. For both: the share of the period's revenue that is revenue with
  VAT ("op basis van uw omzetcijfers van het aangiftetijdvak"), or the
  user's own percentage for that year (VatDeductionPercentage).
- Revenue with VAT is that at 21, 9 or 0%, and reverse charged ("voor omzet
  die belast is met 21%, 9% of 0% btw", "of waarbij de heffing van btw is
  verlegd"); exempt revenue is the "vrijgesteld" rows (DocumentVatRow).
  Issued invoices and credit notes on their invoice date, a credit note
  negative. A document without rows, or one with a KOR text, isn't counted:
  Huismus doesn't know its split.
- The share is exact (a Fraction): the source gives no rounding. Each
  line's input VAT is rounded half-up to the cent, so every total is a sum
  of the same line amounts.
- No revenue in a period (or none above 0): nothing of the shared costs is
  deducted then (product-owner agent 2026-12-19); the correction for the
  year counts them.
- At the end of the year: the share of the whole year, on all shared costs
  of the year, less what each period deducted. It goes in the period that
  ends on 31 December ("in uw laatste btw-aangifte van het jaar"). With an
  own percentage the share is the same all year, so there is none.
- The VAT return works per period of its kind: a month for a monthly
  return. The ledger has no kind of period and always counts per quarter
  (Shares, year_corrections). Per year both deduct the same cents (the
  share of the year on every shared line); per month they can differ.
  tests/reports/test_vat_return_mixed.py holds the year.

The stored amounts never change (hard rule 7): this only reads. Under the
KOR, or without VAT for another reason, nothing here applies: the callers
count no VAT at all then.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction

from huismus.documents.models import DocumentVatRow
from huismus.documents.totals import round_half_up_cents
from huismus.ledger.vat_boxes import PURCHASE_BOX_BY_RATE
from huismus.reports.periods import MONTH, QUARTER, YEAR, Period

from .models import INPUT_VAT_RATES, ExpenseLine, UsedFor, VatDeductionPercentage

ALL = Fraction(1)
NONE = Fraction(0)


@dataclass(frozen=True)
class Share:
    """The share of the VAT on shared costs that is input VAT in a period."""

    value: Fraction
    # The user's own percentage for the year, in basis points, or None
    # when the share comes from the revenue.
    own_percent_bp: int | None = None
    # From the revenue, and there was none (or none above 0).
    no_revenue: bool = False

    @property
    def percent(self) -> Decimal:
        """The share in percent, two decimals, for the page only."""
        exact = Decimal(self.value.numerator * 100) / Decimal(self.value.denominator)
        return exact.quantize(Decimal("0.01"))


def has_vat(line) -> bool:
    """Whether a line's VAT can be input VAT at all: a rate whose VAT is
    in what was paid, or reverse charged, and a VAT amount."""
    rate = line.vat_rate
    return line.vat_info_cents is not None and (
        rate in INPUT_VAT_RATES or rate in PURCHASE_BOX_BY_RATE
    )


def input_vat_cents(line, share: Share | None) -> int:
    """The part of a line's VAT that is input VAT, with `share` the share
    of its period for a line for both kinds of work (None for another)."""
    if not has_vat(line):
        return 0
    if line.used_for == UsedFor.EXEMPT:
        return 0
    if line.used_for == UsedFor.BOTH:
        if share is None:
            raise ValueError("A line for both kinds of work needs the share of its period.")
        return _part(line.vat_info_cents, share.value)
    return line.vat_info_cents


def _part(cents: int, share: Fraction) -> int:
    """The share of `cents`, rounded half-up to the cent (Bron ontbreekt for
    rounding, docs/belastingregels.md: as everywhere in Huismus). Decimal
    divides with 28 digits, far more than a cent amount times a share of
    two revenue totals needs, so the rounding is that of the exact value;
    round_half_up_cents rounds a negative amount away from zero as well."""
    if share == ALL:
        return cents
    exact = Decimal(cents * share.numerator) / Decimal(share.denominator)
    return round_half_up_cents(exact)


def revenue_share(first_day: date, last_day: date) -> Fraction | None:
    """Revenue with VAT as a share of all revenue, from the issued
    invoices and credit notes invoiced between the two days. None without
    revenue, or with none above 0."""
    rows = DocumentVatRow.objects.filter(
        document__kind__in=("invoice", "credit_note"),
        document__status="issued",
        document__issue_date__gte=first_day,
        document__issue_date__lte=last_day,
        document__kor_text_snapshot="",
    )
    with_vat = exempt = 0
    for kind, cents, is_exempt in rows.values_list("document__kind", "revenue_cents", "vat_exempt"):
        signed = -cents if kind == "credit_note" else cents
        if is_exempt:
            exempt += signed
        else:
            with_vat += signed
    total = with_vat + exempt
    if total <= 0:
        return None
    return min(ALL, max(NONE, Fraction(with_vat, total)))


def share_of(period: Period) -> Share:
    """The share for the expense lines of `period`."""
    own = VatDeductionPercentage.objects.filter(year=period.year).first()
    if own is not None:
        return Share(Fraction(own.percent_bp, 10000), own_percent_bp=own.percent_bp)
    found = revenue_share(period.first_day, period.last_day)
    if found is None:
        return Share(NONE, no_revenue=True)
    return Share(found)


def _shared_lines(first_day: date, last_day: date):
    return [
        line
        for line in ExpenseLine.objects.filter(
            used_for=UsedFor.BOTH,
            expense__date__gte=first_day,
            expense__date__lte=last_day,
        )
        .select_related("expense")
        .order_by("expense__date", "expense_id", "position")
        if has_vat(line)
    ]


def year_correction_cents(period: Period) -> int:
    """The correction for the year in `period`: only in a quarter or month
    that ends on 31 December, and 0 with an own percentage. Positive is
    extra input VAT, negative is input VAT to give back."""
    return sum(cents for _line, cents in _corrections(period))


def correction_share(period: Period) -> Share | None:
    """The share of the whole year the correction in `period` brings the
    lines for both to, for the page: None where there is no correction (not
    the last period of the year, the year itself, an own percentage, or no
    line for both in the year)."""
    if not _closes_year(period):
        return None
    year = Period(YEAR, period.year, 0, period.today)
    year_share = share_of(year)
    if year_share.own_percent_bp is not None:
        return None
    if not _shared_lines(year.first_day, year.last_day):
        return None
    return year_share


def _closes_year(period: Period) -> bool:
    """The quarter or month that ends on 31 December: the correction for the
    year is in it. Not the year itself: that is counted with its own share."""
    return period.kind != YEAR and (period.last_day.month, period.last_day.day) == (12, 31)


def _corrections(period: Period) -> list[tuple[ExpenseLine, int]]:
    if not _closes_year(period):
        return []
    year = Period(YEAR, period.year, 0, period.today)
    year_share = share_of(year)
    if year_share.own_percent_bp is not None:
        return []
    shares: dict[Period, Share] = {}
    found = []
    for line in _shared_lines(year.first_day, year.last_day):
        own_period = _period_of(line.expense.date, period)
        if own_period not in shares:
            shares[own_period] = share_of(own_period)
        found.append(
            (line, input_vat_cents(line, year_share) - input_vat_cents(line, shares[own_period]))
        )
    return found


def _period_of(day: date, like: Period) -> Period:
    """The period of `like`'s kind that holds `day`."""
    number = day.month if like.kind == MONTH else (day.month - 1) // 3 + 1
    return Period(like.kind, day.year, number, like.today)


def year_share(year: int) -> Share:
    """The share of a whole year: what a line for both ends up with after
    the correction for the year (the ledger's cost of an investment)."""
    return share_of(Period(YEAR, year, 0, date(year, 12, 31)))


class Shares:
    """The share of each quarter, worked out once: for the ledger, which
    books an expense line in the quarter of its date (SPEC.md M52). The
    year adds up the same whatever the period: the correction for the year
    makes it the share of the year."""

    def __init__(self) -> None:
        self._found: dict[tuple[int, int], Share] = {}

    def on(self, day: date) -> Share:
        key = (day.year, (day.month - 1) // 3 + 1)
        if key not in self._found:
            self._found[key] = share_of(Period(QUARTER, key[0], key[1], day))
        return self._found[key]


def year_corrections(year: int) -> list[tuple[ExpenseLine, int]]:
    """Per line for both kinds of work, its correction for the year, by
    quarter: what the ledger books on 31 December. Lines without one are
    left out; empty with an own percentage."""
    last_quarter = Period(QUARTER, year, 4, date(year, 12, 31))
    return [(line, cents) for line, cents in _corrections(last_quarter) if cents]
