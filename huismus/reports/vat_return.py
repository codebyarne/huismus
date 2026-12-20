# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The VAT return report (SPEC.md M21, part 4; issue #78; product-owner
agent 2026-11-07, huismus-intern/besluiten.md, "Btw-aangifterapport"):
the amounts of one period per box of the return, and what Huismus could
not put in a box.

It only reads. Sales come from the VAT per rate stored when an invoice or
credit note was issued (DocumentVatRow, part 1), never from the lines
again: those rows are what the PDF said (invariant 3). A credit note's
rows are positive and count negative here. Purchases come from the VAT the
user entered per expense line with its rate (part 2): Huismus never
computes a VAT amount, and the stored gross amounts stay as they are
(CLAUDE.md, hard rule 7).

Which box takes what is in docs/belastingregels.md, "Rubrieken in detail";
the owner approved that mapping (escalation list 1). Documents count on
their invoice date, except a 3b row: it counts on the delivery date when
the document has one (issue #113).
"""

from dataclasses import dataclass, field
from datetime import date

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.documents.models import Document
from huismus.expenses.deduction import (
    Share,
    correction_share,
    has_vat,
    input_vat_cents,
    share_of,
)
from huismus.expenses.deduction import year_correction_cents as year_correction
from huismus.expenses.models import INPUT_VAT_RATES, ExpenseLine, UsedFor
from huismus.ledger.vat_boxes import (
    BOX_LABELS,
    BOX_ORDER,
    PURCHASE_BOX_BY_RATE,
    customer_country,
    sales_box,
)

from .periods import Period

# The headings of "Niet meegeteld" on the page, per list of VatReturn:
# the CSV and the AI connection name them the same way (issue #112).
NOT_COUNTED_TITLES = {
    "without_rows": _("Facturen zonder btw per tarief"),
    "other_rates": _("Facturen met een ander tarief"),
    "reverse_charge_elsewhere": _("Btw verlegd, klant buiten de EU of zonder land"),
    "kor_documents": _("Facturen met KOR-tekst"),
    "back_in_draft": _("Terug in concept"),
    "lines_missing": _("Uitgaveregels zonder btw-tarief of btw"),
}
# What the page says instead of figures while the KOR is on.
EXEMPT_NOTE = _(
    "Je rekent geen btw. Dan telt Huismus geen btw, dus dit rapport heeft geen bedragen. "
    "Reken je btw, dan zie je hier per rubriek de omzet en btw uit je facturen en uitgaven."
)

KOR_NOTE = _(
    "De KOR staat aan. Dan telt Huismus geen btw, dus dit rapport heeft geen bedragen. "
    "Staat de KOR uit, dan zie je hier per rubriek de omzet en btw uit je facturen en "
    "uitgaven."
)


@dataclass
class Box:
    code: str
    revenue_cents: int = 0
    tax_cents: int = 0

    @property
    def title(self) -> str:
        """The box's title as the Belastingdienst writes it: for the CSV
        and the AI connection."""
        return str(BOX_LABELS[self.code])

    @property
    def label(self) -> str:
        # A zero-width space after each slash: on a phone the title may
        # break there, so it stays on the line of its code.
        return self.title.replace("/", "/\u200b")


@dataclass
class DocumentAmount:
    """A document (or one rate of it) named under "Niet meegeteld", with
    its amounts as stored, negative for a credit note."""

    document: Document
    revenue_cents: int
    tax_cents: int
    rate_bp: int | None = None
    country: str = ""

    @property
    def number(self) -> str:
        return self.document.number

    @property
    def issue_date(self) -> date:
        return self.document.issue_date


@dataclass
class VatReturn:
    period: Period
    kor_on: bool
    boxes: list[Box]
    # 5b: the VAT on expense lines at 21, 9 or 0%, plus the reverse
    # charged VAT of 2a, 4a and 4b.
    input_vat_cents: int
    reverse_charged_input_vat_cents: int
    is_empty: bool
    without_rows: list[DocumentAmount] = field(default_factory=list)
    other_rates: list[DocumentAmount] = field(default_factory=list)
    reverse_charge_elsewhere: list[DocumentAmount] = field(default_factory=list)
    kor_documents: list[DocumentAmount] = field(default_factory=list)
    back_in_draft: list[Document] = field(default_factory=list)
    lines_missing: list[ExpenseLine] = field(default_factory=list)
    # Exempt work (#282, huismus/expenses/deduction.py). Exempt revenue is
    # in no box; it is only named.
    exempt_revenue_cents: int = 0
    # The share for lines for both kinds of work, when the period has one.
    share: Share | None = None
    shared_vat_cents: int = 0
    shared_input_vat_cents: int = 0
    # VAT on expense lines that is no input VAT: for exempt work, and the
    # rest of the lines for both. It stays in the costs.
    not_deductible_cents: int = 0
    # In the last quarter or month of the year; in input_vat_cents too.
    year_correction_cents: int = 0
    # The share of the year the correction is worked out with (the page).
    year_share: Share | None = None
    # The VAT on lines for exempt work alone: not deductible.
    exempt_vat_cents: int = 0

    @property
    def shows_input_vat_card(self) -> bool:
        """The card Voorbelasting (#282): only when a line of the period is
        for exempt work or for both, or there is a correction."""
        return bool(self.share or self.exempt_vat_cents or self.year_share)

    @property
    def explains_revenue_share(self) -> bool:
        """The note under the page on shared costs by the revenue: when the
        period has a share from its revenue, or a correction for the year;
        not with an own percentage."""
        if self.year_share:
            return True
        return bool(self.share) and self.share.own_percent_bp is None

    @property
    def taxed_input_vat_cents(self) -> int:
        """5b without the shared costs and the correction: the VAT on costs
        for work with VAT (reverse charged included)."""
        return self.input_vat_cents - self.shared_input_vat_cents - self.year_correction_cents

    @property
    def owed_cents(self) -> int:
        """5a: the VAT of boxes 1 to 4."""
        return sum(box.tax_cents for box in self.boxes)

    @property
    def balance_cents(self) -> int:
        """5a minus 5b: to pay when positive, to get back when negative."""
        return self.owed_cents - self.input_vat_cents

    @property
    def balance_abs_cents(self) -> int:
        """What you pay or get back, without its sign: the page says which."""
        return abs(self.balance_cents)

    @property
    def not_counted(self) -> int:
        """How many things "Niet meegeteld" names."""
        return (
            len(self.without_rows)
            + len(self.other_rates)
            + len(self.reverse_charge_elsewhere)
            + len(self.kor_documents)
            + len(self.back_in_draft)
            + len(self.lines_missing)
        )


def _in(period: Period, day: date) -> bool:
    return period.first_day <= day <= period.last_day


def _issued_in(period: Period):
    """The issued invoices and credit notes invoiced in the period, or
    delivered in it: a 3b row counts in the period of its delivery date
    when there is one (issue #113; docs/belastingregels.md, "Rubrieken in
    detail", 3b), so a document invoiced in another period can still have
    a row here."""
    invoiced = Q(issue_date__gte=period.first_day, issue_date__lte=period.last_day)
    delivered = Q(delivery_date__gte=period.first_day, delivery_date__lte=period.last_day)
    return (
        Document.objects.filter(kind__in=("invoice", "credit_note"), status="issued")
        .filter(invoiced | delivered)
        .prefetch_related("vat_rows")
        .order_by("issue_date", "number")
    )


@dataclass
class Row3b:
    """One VAT row of a sale in box 3b, negative for a credit note."""

    document: Document
    revenue_cents: int
    tax_cents: int


def rows_in_3b(period: Period, issued=None) -> list[Row3b]:
    """The VAT rows that box 3b adds up for the period. The VAT return and
    the summary for the ICP return (reports.icp) both read these, so the
    ICP total is always that of 3b (docs/belastingregels.md, "Opgaaf ICP").
    `issued`: _issued_in(period) when the caller has it already, so it is
    read from the database once (Te doen counts every recorded return, #406)."""
    found = []
    for document in _issued_in(period) if issued is None else issued:
        if document.kor_text_snapshot:
            continue
        # 3b: the date that counts is the delivery date, and without one
        # the invoice date.
        if not _in(period, document.delivery_date or document.issue_date):
            continue
        sign = -1 if document.kind == "credit_note" else 1
        country = customer_country(document)
        for row in document.vat_rows.all():
            if row.vat_exempt:
                continue
            if sales_box(row.rate_bp, row.reverse_charge, country) == "3b":
                found.append(Row3b(document, sign * row.revenue_cents, sign * row.tax_cents))
    return found


def compute_vat_return(period: Period) -> VatReturn:
    boxes = {code: Box(code) for code in BOX_ORDER}
    sales = Document.objects.filter(kind__in=("invoice", "credit_note"))
    invoiced = Q(issue_date__gte=period.first_day, issue_date__lte=period.last_day)
    issued = _issued_in(period)
    rows_3b = rows_in_3b(period, issued)
    for row in rows_3b:
        boxes["3b"].revenue_cents += row.revenue_cents
        boxes["3b"].tax_cents += row.tax_cents

    # Whether the period has anything of its own: a 3b row delivered in it,
    # or a document invoiced in it.
    found_any = bool(rows_3b)
    without_rows, other_rates, elsewhere, kor_documents = [], [], [], []
    exempt_revenue = 0
    for document in issued:
        sign = -1 if document.kind == "credit_note" else 1
        invoiced_here = _in(period, document.issue_date)
        found_any |= invoiced_here
        if document.kor_text_snapshot:
            if invoiced_here:
                kor_documents.append(
                    DocumentAmount(
                        document, sign * document.subtotal_cents, sign * document.tax_cents
                    )
                )
            continue
        rows = list(document.vat_rows.all())
        if not rows:
            if invoiced_here:
                without_rows.append(
                    DocumentAmount(
                        document, sign * document.subtotal_cents, sign * document.tax_cents
                    )
                )
            continue
        country = customer_country(document)
        for row in rows:
            revenue, tax = sign * row.revenue_cents, sign * row.tax_cents
            if row.vat_exempt:
                # Exempt revenue goes in no box ("Over vrijgestelde omzet
                # hoeft u geen btw-aangifte te doen", docs/belastingregels.md
                # section 6); it counts on the invoice date.
                if invoiced_here:
                    exempt_revenue += revenue
                continue
            code = sales_box(row.rate_bp, row.reverse_charge, country)
            if code == "3b":
                # Added up by rows_in_3b() above, on its own date.
                continue
            # Every other row counts on the invoice date.
            if not invoiced_here:
                continue
            if code is None:
                if row.reverse_charge:
                    elsewhere.append(DocumentAmount(document, revenue, tax, country=country))
                else:
                    other_rates.append(DocumentAmount(document, revenue, tax, rate_bp=row.rate_bp))
                continue
            boxes[code].revenue_cents += revenue
            boxes[code].tax_cents += tax

    input_vat = reverse_charged = 0
    lines_missing = []
    kor_on = Settings.load().no_vat
    # Under the KOR, or without VAT for another reason, the VAT on expenses
    # counts nowhere (CLAUDE.md, hard rule 7): no lines are read. The page
    # then shows no figures at all.
    lines = (
        ExpenseLine.objects.none()
        if kor_on
        else ExpenseLine.objects.filter(
            expense__date__gte=period.first_day, expense__date__lte=period.last_day
        )
        .select_related("expense")
        .order_by("expense__date", "expense_id", "position")
    )
    # Lines for exempt work, or for both (#282), are only partly input VAT
    # (huismus/expenses/deduction.py); a line for work with VAT is whole.
    share = share_of(period)
    has_shared = any(line.used_for == UsedFor.BOTH and has_vat(line) for line in lines)
    shared_vat = shared_input_vat = not_deductible = exempt_vat = 0
    for line in lines:
        if not line.vat_rate or line.vat_info_cents is None:
            lines_missing.append(line)
            continue
        deductible = input_vat_cents(line, share)
        if has_vat(line):
            not_deductible += line.vat_info_cents - deductible
            if line.used_for == UsedFor.BOTH:
                shared_vat += line.vat_info_cents
                shared_input_vat += deductible
            elif line.used_for == UsedFor.EXEMPT:
                exempt_vat += line.vat_info_cents
        if line.vat_rate in PURCHASE_BOX_BY_RATE:
            box = boxes[PURCHASE_BOX_BY_RATE[line.vat_rate]]
            # Reverse charged: the supplier charged no VAT, so what was
            # paid is the value without VAT. It is owed whole; only what is
            # input VAT comes back in 5b.
            box.revenue_cents += line.amount_cents
            box.tax_cents += line.vat_info_cents
            reverse_charged += deductible
        elif line.vat_rate in INPUT_VAT_RATES:
            input_vat += deductible
    correction = 0 if kor_on else year_correction(period)

    return VatReturn(
        period=period,
        kor_on=kor_on,
        boxes=[boxes[code] for code in BOX_ORDER],
        input_vat_cents=input_vat + reverse_charged + correction,
        reverse_charged_input_vat_cents=reverse_charged,
        is_empty=not found_any and not lines,
        without_rows=without_rows,
        other_rates=other_rates,
        reverse_charge_elsewhere=elsewhere,
        kor_documents=kor_documents,
        back_in_draft=list(
            sales.filter(invoiced, status="draft")
            .exclude(number="")
            .order_by("issue_date", "number")
        ),
        lines_missing=lines_missing,
        exempt_revenue_cents=exempt_revenue,
        # Only shown when a line of the period is for both kinds of work.
        share=share if has_shared else None,
        shared_vat_cents=shared_vat,
        shared_input_vat_cents=shared_input_vat,
        not_deductible_cents=not_deductible,
        year_correction_cents=correction,
        year_share=None if kor_on else correction_share(period),
        exempt_vat_cents=exempt_vat,
    )
