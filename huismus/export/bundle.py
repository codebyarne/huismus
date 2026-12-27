# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The export (SPEC.md M19): everything, or one year, as one ZIP that can be
read without Huismus. A backup is for putting Huismus back; this is for the
accountant, and for keeping invoices readable anywhere else.

In the ZIP: a CSV each for invoices and credit notes, quotes, their lines,
customers, their contact persons, expenses and expense lines, and hours and
trips when there are any in the period (core.csv_files), the
recorded VAT returns when there are any (#406), the
PDF of every document and every receipt, and an auditfile per year
(export.xaf). Never a draft, nor a document back in
draft through "Toch bewerken". A year counts by document date, as on the
year overview, and an expense by its own date; customers are always all of
them.

Every amount comes from the stored totals or documents.totals (invariant
3). A credit note is negative, so a year's "bedrag excl. btw" adds up to
the year overview's revenue. The customer of a document is the one in its
snapshot (invariant 4), never the contact as it is now.

File names, column names and values such as kind and status are in the
language of the request; amounts and dates look the same in both.
"""

import zipfile
from pathlib import PurePosixPath

from django.db.models import Prefetch, Q
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, pgettext

from huismus.business.models import Settings
from huismus.contacts.models import Contact, ContactPerson
from huismus.core.csv_files import Amount, csv_bytes
from huismus.documents.models import Document
from huismus.documents.payment_link import payment_link_for
from huismus.documents.pdf import render_pdf
from huismus.documents.totals import compute_totals, revenue_by_rate
from huismus.expenses.models import Expense
from huismus.expenses.payment import paid_on as expense_paid_on
from huismus.hours.models import TimeEntry
from huismus.ledger.vat_boxes import BOX_LABELS, BOX_ORDER
from huismus.mileage.models import Trip
from huismus.reports import filing
from huismus.reports.models import VatFiling

from . import csv_format, xaf
from .csv_format import expense_labels, labels

QUOTE_STATUSES = ["sent", "accepted", "declined", "expired"]

# The names of where a document came from (Document.source).
SOURCE_NAMES = {"": "Huismus", "moneybird": "Moneybird", "csv": gettext_lazy("CSV-import")}


def _exported_documents():
    """Issued invoices and credit notes, and quotes once sent. "Toch
    bewerken" (documents.reopening, invoices and credit notes only) puts a
    document back to status "draft", so it is left out until issued again."""
    return Document.objects.filter(
        Q(kind__in=["invoice", "credit_note"], status="issued")
        | Q(kind="quote", status__in=QUOTE_STATUSES)
    )


def years() -> list[int]:
    """The years with a document or expense in them, newest first."""
    found = {day.year for day in _exported_documents().dates("issue_date", "year")}
    found |= {day.year for day in Expense.objects.dates("date", "year")}
    return sorted(found, reverse=True)


def filename(year: int | None) -> str:
    # Outside the f-string: makemessages (xgettext) doesn't see a call inside one.
    which = year or pgettext("export of", "alles")
    return f"huismus-export-{which}.zip"


def _yes_no(value: bool) -> str:
    return _("ja") if value else _("nee")


def percent(rate_bp: int) -> str:
    """Basis points as a percentage: 2100 -> "21", 550 -> "5,5"."""
    whole, remainder = divmod(rate_bp, 100)
    return f"{whole},{remainder:02d}".rstrip("0").rstrip(",")


def payment_state_name(state: str) -> str:
    return {
        "unpaid": pgettext("payment status", "open"),
        "partial": pgettext("payment status", "deels betaald"),
        "paid": pgettext("payment status", "betaald"),
        "credited": pgettext("payment status", "gecrediteerd"),
    }[state]


def _customer(document) -> dict:
    return document.contact_snapshot or {}


def _invoices(year):
    documents = _exported_documents().filter(kind__in=["invoice", "credit_note"])
    if year:
        documents = documents.filter(issue_date__year=year)
    documents = (
        documents.with_payment_totals()
        .select_related("related_document")
        .prefetch_related("lines", "payments")
        .order_by("issue_date", "number", "pk")
    )
    rows = list(documents)
    revenue_of = {document.pk: revenue_by_rate(document, document.lines.all()) for document in rows}
    # Every rate on a line in the export, also of a document whose split
    # stays empty (revenue_by_rate() is None); reverse charge has a column
    # of its own, and so does exempt work (#282).
    rates = sorted(
        {
            line.tax_rate_bp
            for document in rows
            for line in document.lines.all()
            if not line.reverse_charge and not line.vat_exempt
        }
    )

    header = labels(csv_format.INVOICE_COLUMNS)
    for rate in rates:
        header += [
            _(csv_format.RATE_REVENUE) % {"rate": percent(rate)},
            _(csv_format.RATE_TAX) % {"rate": percent(rate)},
        ]
    header += labels(csv_format.INVOICE_COLUMNS_AFTER_RATES)

    # Each row fills its cells in the order of the header above.
    def table():
        for document in rows:
            sign = -1 if document.kind == "credit_note" else 1
            customer = _customer(document)
            row = [
                document.get_kind_display(),
                document.number,
                document.issue_date,
                document.due_date,
                document.delivery_date,
                # An imported credit note may not name the invoice it credits.
                document.related_document.number if document.related_document else "",
                customer.get("customer_number", ""),
                customer.get("display_name", ""),
                customer.get("vat_number", ""),
                customer.get("kvk_number", ""),
                customer.get("country", ""),
                document.reference,
                document.currency,
                Amount(sign * document.subtotal_cents),
                Amount(sign * document.tax_cents),
                Amount(sign * document.total_cents),
            ]
            revenue = revenue_of[document.pk]
            per_rate = {}
            if revenue:
                per_rate = {rate: (cents, tax) for rate, cents, tax in revenue.per_rate}
            for rate in rates:
                if rate in per_rate:
                    cents, tax = per_rate[rate]
                    row += [Amount(sign * cents), Amount(sign * tax)]
                else:
                    row += [None, None]
            row.append(
                Amount(sign * revenue.reverse_charge_cents)
                if revenue and revenue.reverse_charge_cents
                else None
            )
            row.append(
                Amount(sign * revenue.exempt_cents) if revenue and revenue.exempt_cents else None
            )
            if document.kind == "invoice":
                paid_on = [payment.paid_on for payment in document.payments.all()]
                row += [
                    payment_state_name(document.payment_state),
                    Amount(document.paid_cents),
                    Amount(document.outstanding_cents),
                    max(paid_on, default=None),
                ]
            else:
                row += [None, None, None, None]
            row.append(SOURCE_NAMES.get(document.source, document.source))
            row.append(_yes_no(document.prices_include_vat))
            row.append(payment_link_for(document))
            yield row

    return rows, header, table()


def _quotes(year):
    documents = _exported_documents().filter(kind="quote")
    if year:
        documents = documents.filter(issue_date__year=year)
    invoices = Document.objects.filter(kind="invoice", status="issued").order_by("issue_date")
    documents = documents.prefetch_related(
        "lines", Prefetch("related_documents", queryset=invoices, to_attr="invoices")
    ).order_by("issue_date", "number", "pk")
    rows = list(documents)
    header = labels(csv_format.QUOTE_COLUMNS)
    table = (
        [
            quote.number,
            quote.issue_date,
            quote.expiry_date,
            _customer(quote).get("customer_number", ""),
            _customer(quote).get("display_name", ""),
            quote.reference,
            quote.get_shown_status_display(),
            quote.accepted_on,
            quote.declined_on,
            Amount(quote.subtotal_cents),
            Amount(quote.tax_cents),
            Amount(quote.total_cents),
            ", ".join(invoice.number for invoice in quote.invoices),
            _yes_no(quote.prices_include_vat),
        ]
        for quote in rows
    )
    return rows, header, table


def _lines(documents):
    header = labels(csv_format.LINE_COLUMNS)

    def table():
        for document in documents:
            sign = -1 if document.kind == "credit_note" else 1
            lines = list(document.lines.select_related("project"))
            line_totals = compute_totals(
                lines, prices_include_vat=document.prices_include_vat
            ).line_totals_cents
            for position, (line, cents) in enumerate(zip(lines, line_totals, strict=True), 1):
                yield [
                    document.get_kind_display(),
                    document.number,
                    position,
                    line.description,
                    line.quantity,
                    line.unit,
                    Amount(sign * line.unit_price_cents),
                    percent(line.tax_rate_bp),
                    _yes_no(line.reverse_charge),
                    _yes_no(line.vat_exempt),
                    Amount(sign * cents),
                    line.project_name,
                ]

    return header, table()


def _contacts():
    header = labels(csv_format.CONTACT_COLUMNS)
    table = (
        [
            contact.customer_number,
            contact.company_name,
            contact.first_name,
            contact.last_name,
            contact.attention,
            contact.address_line1,
            contact.address_line2,
            contact.postal_code,
            contact.city,
            contact.country,
            contact.email,
            contact.quote_email,
            contact.phone,
            contact.birth_date,
            contact.kvk_number,
            contact.vat_number,
            contact.iban,
            contact.payment_terms_days,
            contact.notes,
            _yes_no(contact.archived),
        ]
        for contact in Contact.objects.all()
    )
    return header, table


def _contact_persons():
    """The persons at every contact, by the contact's customer number."""
    persons = ContactPerson.objects.select_related("contact").order_by(
        "contact__customer_number", "contact__pk", "name", "pk"
    )
    table = (
        [
            person.contact.customer_number,
            person.name,
            person.email,
            person.phone,
            person.department,
        ]
        for person in persons
    )
    return labels(csv_format.CONTACT_PERSON_COLUMNS), table


def _receipt_name(expense, attachment) -> str:
    """<expense id>-<the name it was uploaded with>."""
    return f"{expense.pk}-{PurePosixPath(attachment.file.name).name}"


def _expenses(year):
    expenses = (
        Expense.objects.prefetch_related("bank_lines", "payments", "assets")
        .prefetch_related(
            "lines__category", "lines__project", Prefetch("attachments", to_attr="all_attachments")
        )
        .order_by("date", "pk")
    )
    if year:
        expenses = expenses.filter(date__year=year)
    expenses = list(expenses)
    for expense in expenses:
        expense.receipts = [a for a in expense.all_attachments if a.kind == "receipt"]
    # As on the expense page: "ter info" only without VAT (SPEC.md M21).
    kor_enabled = Settings.load().no_vat
    header = expense_labels(csv_format.EXPENSE_COLUMNS, kor_enabled=kor_enabled)
    table = (
        [
            expense.pk,
            expense.date,
            expense.supplier,
            expense.description,
            Amount(expense.amount_cents),
            None if expense.vat_info_cents is None else Amount(expense.vat_info_cents),
            csv_format.RECEIPT_SEPARATOR.join(
                _receipt_name(expense, receipt) for receipt in expense.receipts
            ),
            _yes_no(expense.to_pay),
            expense.due_date,
            expense_paid_on(expense) if expense.to_pay else None,
        ]
        for expense in expenses
    )
    line_header = expense_labels(csv_format.EXPENSE_LINE_COLUMNS, kor_enabled=kor_enabled)
    line_table = (
        [
            expense.pk,
            position,
            line.description,
            Amount(line.amount_cents),
            None if line.vat_info_cents is None else Amount(line.vat_info_cents),
            # The name as in the choice on the page, in the screen's language.
            line.get_vat_rate_display() if line.vat_rate else "",
            line.category.name if line.category else "",
            line.get_used_for_display(),
            line.project.name if line.project else "",
        ]
        for expense in expenses
        for position, line in enumerate(expense.lines.all(), 1)
    )
    return expenses, (header, table), (line_header, line_table)


def _expense_payments(expenses):
    """uitgavebetalingen.csv (#398, part 2): every payment of the expenses
    in the export, oldest first per expense."""
    table = [
        [
            expense.pk,
            paid.paid_on,
            Amount(paid.amount_cents),
            _yes_no(paid.privately),
            _yes_no(paid.bank_line_id is not None),
        ]
        for expense in expenses
        for paid in expense.payments.all()
    ]
    return labels(csv_format.EXPENSE_PAYMENT_COLUMNS), table


def _assets(expenses):
    """investeringen.csv (#124): every investment of the expenses in the
    export, with the positions of its lines (as in uitgaveregels.csv) and
    its cost as the ledger counts it."""
    from huismus.ledger.journal import asset_cost_cents

    no_vat = Settings.load().no_vat
    table = []
    for expense in expenses:
        positions = {line.pk: position for position, line in enumerate(expense.lines.all(), 1)}
        for asset in expense.assets.all():
            table.append(
                [
                    asset.name,
                    asset.get_kind_display(),
                    expense.pk,
                    csv_format.RECEIPT_SEPARATOR.join(
                        str(positions[line.pk]) for line in asset.lines.order_by("position")
                    ),
                    Amount(asset_cost_cents(asset, no_vat)),
                    asset.in_use_from,
                    asset.life_years,
                    Amount(asset.residual_cents),
                ]
            )
    return labels(csv_format.ASSET_COLUMNS), table


def _deduction_percentages(year):
    """aftrekpercentages.csv (#282): the own percentage of each year, or of
    the year of the export."""
    from huismus.expenses.models import VatDeductionPercentage

    found = VatDeductionPercentage.objects.all()
    if year:
        found = found.filter(year=year)
    table = [[item.year, percent(item.percent_bp)] for item in found]
    return labels(csv_format.DEDUCTION_PERCENTAGE_COLUMNS), table


def _hours(year):
    """uren.csv (#80): every entry of the period, oldest first. The amount
    is the entry's own (hours.entries), empty without a rate; the invoice
    the number of the one it is on (#81), empty on a draft or none."""
    entries = TimeEntry.objects.select_related("contact", "invoice").order_by("date", "pk")
    if year:
        entries = entries.filter(date__year=year)
    table = [
        [
            entry.date,
            entry.contact.customer_number,
            entry.contact.display_name,
            entry.description,
            entry.hours,
            None if entry.rate_cents is None else Amount(entry.rate_cents),
            None if entry.amount_cents is None else Amount(entry.amount_cents),
            entry.invoice.number if entry.invoice else "",
        ]
        for entry in entries
    ]
    return labels(csv_format.HOURS_COLUMNS), table


def _trips(year):
    """kilometers.csv (#125): every trip of the period, oldest first."""
    trips = Trip.objects.order_by("date", "pk")
    if year:
        trips = trips.filter(date__year=year)
    table = [
        [trip.date, trip.origin, trip.destination, trip.purpose, trip.distance_km] for trip in trips
    ]
    return labels(csv_format.MILEAGE_COLUMNS), table


def _filing_row(recorded, box, description, tax, revenue=None) -> list:
    """One row of btw-aangiftes.csv."""
    return [
        recorded.period,
        timezone.localdate(recorded.filed_at),
        box,
        description,
        None if revenue is None else Amount(revenue),
        Amount(tax),
    ]


def _vat_filings(year):
    """btw-aangiftes.csv (#406): per recorded VAT return (reports.filing)
    the amounts as Huismus recorded them, in the form of the report's own
    CSV (reports.vat_return_csv): a row per box, 5a, 5b and "waarvan
    verlegd" when there is some. The box titles are those of now. Nothing
    under the KOR or without VAT, as the issue asks (CLAUDE.md, hard rule
    7): what was recorded stays in the database and the backup, and is
    back in the export when the user charges VAT again.

    `amounts` is what reports.filing.amounts() kept: {"boxes": {code:
    [revenue, vat]}, "owed", "input_vat", "reverse_charged"}, all integer
    cents. It holds every box of BOX_ORDER."""
    if not filing.charges_vat():
        return [], []
    filings = VatFiling.objects.order_by("first_day")
    if year:
        filings = filings.filter(first_day__year=year)
    table = []
    for recorded in filings:
        amounts = recorded.amounts
        for code in BOX_ORDER:
            revenue, tax = amounts["boxes"][code]
            table.append(_filing_row(recorded, code, BOX_LABELS[code], tax, revenue))
        table.append(_filing_row(recorded, "5a", _("Verschuldigde btw"), amounts["owed"]))
        table.append(_filing_row(recorded, "5b", _("Voorbelasting"), amounts["input_vat"]))
        if amounts["reverse_charged"]:
            # Without a box code: it is part of 5b, as in the report's CSV.
            table.append(
                _filing_row(recorded, "", _("waarvan verlegd"), amounts["reverse_charged"])
            )
    return labels(csv_format.VAT_FILING_COLUMNS), table


def pdf_folder(kind: str) -> str:
    return {
        "invoice": pgettext("export folder", "facturen"),
        "credit_note": pgettext("export folder", "creditnotas"),
        "quote": pgettext("export folder", "offertes"),
    }[kind]


def _pdf(document) -> bytes:
    """What the Download button gives: the imported original while it is
    still the document itself, else the PDF from the snapshots."""
    original = document.primary_original_pdf()
    if original is None:
        return render_pdf(document)
    with original.file.open("rb") as file:
        return file.read()


def write_zip(file, year: int | None) -> None:
    """Writes the export of `year` (None: everything) into `file`, a binary
    file object: a temporary file for a download, so a large export never
    sits in memory whole."""
    invoices, invoice_header, invoice_table = _invoices(year)
    quotes, quote_header, quote_table = _quotes(year)
    documents = invoices + quotes
    expenses, expense_csv, expense_line_csv = _expenses(year)

    tables = [
        (pgettext("export file", "facturen"), invoice_header, invoice_table),
        (pgettext("export file", "offertes"), quote_header, quote_table),
        (pgettext("export file", "regels"), *_lines(documents)),
        (pgettext("export file", "klanten"), *_contacts()),
        (pgettext("export file", "contactpersonen"), *_contact_persons()),
        (pgettext("export file", "uitgaven"), *expense_csv),
        (pgettext("export file", "uitgaveregels"), *expense_line_csv),
    ]
    payments_header, payments_table = _expense_payments(expenses)
    if payments_table:
        tables.append(
            (pgettext("export file", "uitgavebetalingen"), payments_header, payments_table)
        )
    assets_header, assets_table = _assets(expenses)
    if assets_table:
        tables.append((pgettext("export file", "investeringen"), assets_header, assets_table))
    percentages_header, percentages_table = _deduction_percentages(year)
    if percentages_table:
        tables.append(
            (pgettext("export file", "aftrekpercentages"), percentages_header, percentages_table)
        )
    hours_header, hours_table = _hours(year)
    if hours_table:
        tables.append((pgettext("export file", "uren"), hours_header, hours_table))
    trips_header, trips_table = _trips(year)
    if trips_table:
        tables.append((pgettext("export file", "kilometers"), trips_header, trips_table))
    filings_header, filings_table = _vat_filings(year)
    if filings_table:
        tables.append((pgettext("export file", "btw-aangiftes"), filings_header, filings_table))

    with zipfile.ZipFile(file, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for stem, header, table in tables:
            archive.writestr(f"{stem}.csv", csv_bytes(header, table))
        # The auditfile has the same name in both languages: the name of
        # the format (issue #123).
        for each_year in [year] if year else sorted(years()):
            archive.writestr(f"auditfile-{each_year}.xaf", xaf.auditfile(each_year))

        # PDFs and receipts are compressed already: stored as they are.
        taken = set()
        for document in documents:
            # A "/" in a number would make a folder of it.
            number = document.number.replace("/", "-").replace("\\", "-")
            path = f"pdf/{pdf_folder(document.kind)}/{number}.pdf"
            suffix = 2
            while path in taken:
                path = f"pdf/{pdf_folder(document.kind)}/{number}-{suffix}.pdf"
                suffix += 1
            taken.add(path)
            archive.writestr(path, _pdf(document), compress_type=zipfile.ZIP_STORED)
        receipts = pgettext("export folder", "bonnetjes")
        for expense in expenses:
            for receipt in expense.receipts:
                with receipt.file.open("rb") as content:
                    archive.writestr(
                        f"{receipts}/{_receipt_name(expense, receipt)}",
                        content.read(),
                        compress_type=zipfile.ZIP_STORED,
                    )
