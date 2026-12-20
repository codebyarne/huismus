# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one totals function (SPEC.md invariant 3).

total = Σ line totals + tax. Line total = quantity × unit price (an empty
quantity counts as 1), rounded half-up to the cent. Tax is computed per
document per tax-rate group, not per line (matches Dutch practice and
Moneybird's own behaviour), then summed. Every code path that needs a document
total — the draft-editing UI, PDF rendering, Moneybird import validation — must call this, never
recompute it inline.

With prices including VAT (Document.prices_include_vat, #362) the prices
as typed include the VAT: total = Σ line totals, and the tax of each rate
group is taken out of the group, group × rate / (100% + rate), rounded
half-up to the cent. The subtotal is total − tax. So the total is exactly
what the user typed, and each group's revenue + VAT is that group.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol


@dataclass(frozen=True)
class LineInput:
    """A line's inputs to compute_totals(), independent of the DocumentLine
    model — used directly in tests, and duck-type-compatible with
    DocumentLine instances (same three attribute names)."""

    quantity: Decimal | None
    unit_price_cents: int
    tax_rate_bp: int
    # Read only by with_exempt_row(), never by compute_totals() (#282).
    vat_exempt: bool = False


class TotalsLine(Protocol):
    """What compute_totals() reads of a line: a DocumentLine, or a
    LineInput for a line that isn't saved yet. Read-only, so a frozen
    LineInput fits too."""

    @property
    def quantity(self) -> Decimal | None: ...  # None: a fixed price, counted once

    @property
    def unit_price_cents(self) -> int: ...

    @property
    def tax_rate_bp(self) -> int: ...


@dataclass(frozen=True)
class Totals:
    line_totals_cents: list[int]
    subtotal_cents: int
    tax_cents: int
    total_cents: int
    # (rate in basis points, tax in cents) per rate group, lowest rate
    # first: the groups tax_cents is the sum of, for the PDF's tax lines.
    tax_per_rate: list[tuple[int, int]]
    # (rate in basis points, revenue in cents) per rate group, in the same
    # order: the line totals each group's tax is computed over.
    subtotal_per_rate: list[tuple[int, int]]


def round_half_up_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def line_total_cents(quantity: Decimal | None, unit_price_cents: int) -> int:
    """No quantity means a fixed price: the line total is the price itself."""
    if quantity is None:
        quantity = Decimal(1)
    return round_half_up_cents(Decimal(quantity) * Decimal(unit_price_cents))


def price_including_vat_cents(price_cents: int, rate_bp: int) -> int:
    """A price without VAT as a price including it, rounded half-up to the
    cent: an article (#167), always stored without VAT, picked in a document
    whose prices include VAT."""
    return round_half_up_cents(Decimal(price_cents) * Decimal(10000 + rate_bp) / Decimal(10000))


def _group_tax_cents(group_cents: int, rate_bp: int, prices_include_vat: bool) -> int:
    """The VAT of one rate group: over the group, or out of it when its
    prices include VAT."""
    if prices_include_vat:
        return round_half_up_cents(Decimal(group_cents) * rate_bp / Decimal(10000 + rate_bp))
    return round_half_up_cents(Decimal(group_cents) * Decimal(rate_bp) / Decimal(10000))


def compute_totals(lines: Iterable[TotalsLine], *, prices_include_vat: bool = False) -> Totals:
    """`lines`: DocumentLine instances, or LineInput for tests and previews
    of lines not saved yet (TotalsLine says what is read of them).
    `prices_include_vat`: the document's Document.prices_include_vat. The
    line totals are then amounts including VAT, and subtotal_per_rate is
    each group without its VAT."""
    line_totals = []
    subtotal_by_rate: dict[int, int] = {}
    for line in lines:
        cents = line_total_cents(line.quantity, line.unit_price_cents)
        line_totals.append(cents)
        subtotal_by_rate[line.tax_rate_bp] = subtotal_by_rate.get(line.tax_rate_bp, 0) + cents

    groups = sorted(subtotal_by_rate.items())
    tax_per_rate = [
        (rate_bp, _group_tax_cents(group_cents, rate_bp, prices_include_vat))
        for rate_bp, group_cents in groups
    ]
    tax_cents = sum(cents for _rate_bp, cents in tax_per_rate)
    if prices_include_vat:
        subtotal_per_rate = [
            (rate_bp, group_cents - tax)
            for (rate_bp, group_cents), (_rate_bp, tax) in zip(groups, tax_per_rate, strict=True)
        ]
    else:
        subtotal_per_rate = groups
    subtotal_cents = sum(cents for _rate_bp, cents in subtotal_per_rate)
    return Totals(
        line_totals_cents=line_totals,
        subtotal_cents=subtotal_cents,
        tax_cents=tax_cents,
        total_cents=subtotal_cents + tax_cents,
        tax_per_rate=tax_per_rate,
        subtotal_per_rate=subtotal_per_rate,
    )


def net_line_totals_cents(lines, *, prices_include_vat: bool = False) -> list[int]:
    """Each line's total without VAT, in the order of `lines`: for the
    e-invoice (documents.ubl, #169), which states every line without VAT.

    Without VAT in the prices that is the line total. With prices including
    VAT, compute_totals() takes the VAT out per rate group, not per line, so
    each line gets its share of its group's VAT (line × group VAT / group,
    half-up), and the cent the rounding leaves goes to the group's largest
    line (the first of them). The lines of a group always add up to the
    group without VAT (subtotal_per_rate)."""
    lines = list(lines)
    totals = compute_totals(lines, prices_include_vat=prices_include_vat)
    if not prices_include_vat:
        return totals.line_totals_cents
    tax_by_rate = dict(totals.tax_per_rate)
    group_by_rate: dict[int, int] = {}
    for line, cents in zip(lines, totals.line_totals_cents, strict=True):
        group_by_rate[line.tax_rate_bp] = group_by_rate.get(line.tax_rate_bp, 0) + cents
    nets = []
    for line, cents in zip(lines, totals.line_totals_cents, strict=True):
        group = group_by_rate[line.tax_rate_bp]
        share = (
            round_half_up_cents(Decimal(cents) * tax_by_rate[line.tax_rate_bp] / Decimal(group))
            if group
            else 0
        )
        nets.append(cents - share)
    for rate_bp, subtotal in totals.subtotal_per_rate:
        indexes = [i for i, line in enumerate(lines) if line.tax_rate_bp == rate_bp]
        # The largest line by amount; of equal lines, the first.
        largest = max(indexes, key=lambda i: (abs(totals.line_totals_cents[i]), -i))
        nets[largest] += subtotal - sum(nets[i] for i in indexes)
    return nets


EXEMPT_ROW = "vrijgesteld"


def with_exempt_row(rows, lines) -> list:
    """The VAT rows as shown, with the exempt lines (#282) in a row of their
    own, "Vrijgesteld € 0,00", apart from 0%: the 0% row stays only for
    lines of 0% that are not exempt. Display only: an exempt line has 0%
    and so no VAT, and no amount changes. `lines`: anything with
    tax_rate_bp and vat_exempt."""
    lines = list(lines)
    if not any(getattr(line, "vat_exempt", False) for line in lines):
        return list(rows)
    if any(rate_bp is None for rate_bp, _cents in rows):
        return list(rows)  # the one stored "Btw" row of an import
    plain_zero = any(
        line.tax_rate_bp == 0 and not getattr(line, "vat_exempt", False) for line in lines
    )
    shown = [(rate_bp, cents) for rate_bp, cents in rows if rate_bp != 0 or plain_zero]
    return [*shown, (EXEMPT_ROW, 0)]


def tax_rows(document, lines) -> Sequence[tuple[int | None, int]]:
    """The VAT rows under the subtotal on screen and on the PDF: one per
    rate, from compute_totals(). An imported document keeps Moneybird's
    own totals, which can differ from that (a discount, a rounding cent;
    see imports.commit). Then the rows wouldn't add up to the total shown,
    so there is one row without a rate (None) with the stored VAT."""
    lines = list(lines)
    per_rate = compute_totals(lines, prices_include_vat=document.prices_include_vat).tax_per_rate
    if sum(cents for _rate_bp, cents in per_rate) != document.tax_cents:
        return [(None, document.tax_cents)]
    return with_exempt_row(per_rate, lines)


@dataclass(frozen=True)
class VatRow:
    """Revenue and VAT of one rate on a document, reverse charge apart:
    what an issued document stores (DocumentVatRow) and the VAT return
    reads."""

    rate_bp: int
    reverse_charge: bool
    revenue_cents: int
    tax_cents: int
    # Exempt work (#282): at 0%, like reverse charge, in a row of its own.
    vat_exempt: bool = False


def vat_rows(
    lines, *, subtotal_cents: int, tax_cents: int, prices_include_vat: bool = False
) -> list[VatRow] | None:
    """Revenue and VAT per rate, with the reverse charge lines in a row of
    their own, lowest rate first and reverse charge after plain 0%, and the
    exempt lines (#282) in a row of their own after those, from
    compute_totals(): the VAT is still computed per rate group (invariant
    3), never per line.

    A reverse charge line has 0% (DocumentLine.reverse_charge), so it takes
    no VAT from its group. None when the document's stored totals are not
    those of its lines (an import with Moneybird's own totals, the one
    "Btw" row of tax_rows()): Huismus doesn't guess a split that doesn't
    add up to the totals shown (CLAUDE.md, hard rule 6). `subtotal_cents`
    and `tax_cents`: the document's stored totals.

    The revenue is always without VAT: with prices including VAT, the VAT
    of a rate group comes off the revenue of that rate. A reverse charge
    line has 0%, so it never shares a rate that has VAT."""
    lines = list(lines)
    totals = compute_totals(lines, prices_include_vat=prices_include_vat)
    if (totals.subtotal_cents, totals.tax_cents) != (subtotal_cents, tax_cents):
        return None
    revenue: dict[tuple[int, bool, bool], int] = {}
    for line, cents in zip(lines, totals.line_totals_cents, strict=True):
        key = (line.tax_rate_bp, bool(line.reverse_charge), bool(line.vat_exempt))
        revenue[key] = revenue.get(key, 0) + cents
    tax_by_rate = dict(totals.tax_per_rate)
    if prices_include_vat:
        # The lines as typed include VAT: a rate's revenue is its lines
        # without the VAT of their group. One key per rate has VAT (the
        # reverse charge and exempt lines of 0% are apart, and have none).
        revenue = {
            key: cents - (0 if _without_vat(key) else tax_by_rate[key[0]])
            for key, cents in revenue.items()
        }
    return [
        VatRow(
            rate_bp=key[0],
            reverse_charge=key[1],
            revenue_cents=cents,
            tax_cents=0 if _without_vat(key) else tax_by_rate[key[0]],
            vat_exempt=key[2],
        )
        for key, cents in sorted(revenue.items())
    ]


def _without_vat(key: tuple[int, bool, bool]) -> bool:
    """A row key (rate, reverse charge, exempt) whose lines carry no VAT of
    their own: reverse charge or exempt, both at 0%."""
    return key[1] or key[2]


@dataclass(frozen=True)
class RevenueByRate:
    # (rate in basis points, revenue in cents, tax in cents), lowest rate
    # first, without the reverse charge and exempt lines.
    per_rate: list[tuple[int, int, int]]
    reverse_charge_cents: int
    # Exempt work (#282).
    exempt_cents: int = 0


def revenue_by_rate(document, lines) -> RevenueByRate | None:
    """Revenue and VAT per rate, and the revenue with VAT reverse charged,
    for the export (SPEC.md M19), from vat_rows(). Reverse charge lines
    count only in reverse_charge_cents, not also at 0%. None when
    vat_rows() is None."""
    rows = vat_rows(
        lines,
        subtotal_cents=document.subtotal_cents,
        tax_cents=document.tax_cents,
        prices_include_vat=document.prices_include_vat,
    )
    if rows is None:
        return None
    return RevenueByRate(
        per_rate=[
            (row.rate_bp, row.revenue_cents, row.tax_cents)
            for row in rows
            if not row.reverse_charge and not row.vat_exempt
        ],
        reverse_charge_cents=sum(row.revenue_cents for row in rows if row.reverse_charge),
        exempt_cents=sum(row.revenue_cents for row in rows if row.vat_exempt),
    )
