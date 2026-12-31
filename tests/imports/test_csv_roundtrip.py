# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The import of Huismus's own format (SPEC.md M22) against the export
(M19): what one writes, the other reads back, to the cent."""

import csv
import io
import zipfile
from datetime import date
from decimal import Decimal

import pytest
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import translation

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.core.models import Attachment
from huismus.demo import history
from huismus.documents.drafts import create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine, DocumentVatRow, Payment
from huismus.documents.quoting import accept_quote, convert_to_invoice, send_quote
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, ExpenseCategory
from huismus.export import bundle
from huismus.imports.models import ImportRun
from huismus.imports.pipeline import run_import
from huismus.imports.sources import ImportSourceError
from huismus.reports.year_overview import compute_year_overview

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _fake_pdfs(monkeypatch):
    """Rendering every PDF takes long and isn't what these tests are about."""
    monkeypatch.setattr(bundle, "_pdf", lambda document: b"%PDF-" + document.number.encode())


def _export_bytes(year=None) -> bytes:
    buffer = io.BytesIO()
    bundle.write_zip(buffer, year)
    return buffer.getvalue()


def _exported_and_gone(make, *, language="nl") -> tuple[bytes, dict]:
    """The export of what `make()` creates, and its figures; after it the
    database is as empty as before, like a new Huismus."""
    with transaction.atomic():
        make()
        with translation.override(language):
            content = _export_bytes()
        figures = _figures()
        transaction.set_rollback(True)
    assert not Document.objects.exists()
    return content, figures


def _expenses_cents(year: int) -> int:
    """Without the stock and the interest (#110): those come from the balance
    sheet and the bank, which the CSV files don't hold; a backup does."""
    overview = compute_year_overview(year)
    return overview.expenses_cents - overview.stock_change_cents - overview.interest_cents


def _figures() -> dict:
    years = sorted(bundle.years())
    documents = Document.objects.with_payment_totals()
    return {
        "contacts": Contact.objects.count(),
        "invoices": Document.objects.filter(kind="invoice", status="issued").count(),
        "credit_notes": Document.objects.filter(kind="credit_note", status="issued").count(),
        "quotes": Document.objects.filter(kind="quote").exclude(status="draft").count(),
        "expenses": Expense.objects.count(),
        "years": {
            year: (
                compute_year_overview(year).revenue_cents,
                _expenses_cents(year),
            )
            for year in years
        },
        "vat": sorted(
            (
                row.document.number,
                row.rate_bp,
                row.reverse_charge,
                row.vat_exempt,
                row.revenue_cents,
                row.tax_cents,
            )
            for row in DocumentVatRow.objects.select_related("document")
        ),
        "paid": sorted(
            (d.number, d.paid_cents, d.outstanding_cents, d.payment_state)
            for d in documents.filter(kind="invoice", status="issued")
        ),
    }


def _csv(content: bytes, name: str) -> list[dict]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        text = archive.read(name).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


def _write(tmp_path, content: bytes, name="bundle.zip"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


def _history_settings():
    history._settings()


def test_the_demo_history_comes_back_the_same(tmp_path):
    content, before = _exported_and_gone(history.create_history)
    _history_settings()

    run = run_import(_write(tmp_path, content), commit=True)

    assert run.source == "csv"
    assert run.committed
    assert _figures() == before
    report = run.report
    assert report["sales_invoices"]["new"] == before["invoices"] + before["credit_notes"]
    assert report["sales_invoices"]["discrepancies"] == []
    assert report["sales_invoices"]["refused"] == []
    assert report["sales_invoices"]["missing_pdfs"] == []
    assert report["quotes"]["new"] == before["quotes"]
    assert report["expenses"]["new"] == before["expenses"]
    assert report["contacts"]["new"] == before["contacts"]

    # The export of what came in is the export that went in, but for where
    # it came from, and the expenses' own numbers.
    again = _export_bytes()
    for name in ("klanten.csv", "offertes.csv", "regels.csv"):
        assert _csv(again, name) == _csv(content, name), name
    for old, new in zip(_csv(content, "facturen.csv"), _csv(again, "facturen.csv"), strict=True):
        assert {**old, "bron": ""} == {**new, "bron": ""}
        assert new["bron"] == "CSV-import"


def test_a_second_import_changes_nothing(tmp_path):
    content, before = _exported_and_gone(history.create_history)
    _history_settings()
    path = _write(tmp_path, content)
    run_import(path, commit=True)

    again = run_import(path, commit=True)

    assert _figures() == before
    for section in ("contacts", "sales_invoices", "quotes", "expenses"):
        assert again.report[section]["new"] == 0, section
        assert again.report[section]["unchanged"] == again.report[section]["in_export"]
    assert again.report["contacts"]["updated"] == 0


def test_a_dry_run_saves_nothing(tmp_path):
    content, _before = _exported_and_gone(history.create_history)
    _history_settings()

    run = run_import(_write(tmp_path, content), commit=False)

    assert run.report["sales_invoices"]["new"] > 0
    assert not Document.objects.exists()
    assert not Contact.objects.exists()
    assert not Expense.objects.exists()
    assert not Attachment.objects.exists()
    assert not ImportRun.objects.exists()


def test_numbering_goes_on_after_the_highest_imported_number(tmp_path):
    content, _before = _exported_and_gone(history.create_history)
    _history_settings()
    run_import(_write(tmp_path, content), commit=True)
    numbers = set(Document.objects.filter(kind="invoice").values_list("number", flat=True))

    invoice = Document.objects.create(
        kind="invoice",
        status="draft",
        contact=Contact.objects.first(),
        issue_date=history.LAST_DAY,
    )
    DocumentLine.objects.create(
        document=invoice, description="Werk", quantity=1, unit_price_cents=1000
    )
    issued = issue(invoice)

    assert issued.number not in numbers
    assert run_is_quiet_about_numbering(content, tmp_path)


def run_is_quiet_about_numbering(content, tmp_path) -> bool:
    run = run_import(_write(tmp_path, content), commit=False)
    return run.report["sales_invoices"]["numbering_note"] == ""


def _with_vat():
    """A small administration without the KOR: rates, reverse charge, a
    credit note, payments, a quote that became an invoice, and expenses
    with receipts."""
    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.kor_enabled = False
    settings.reverse_charge_text = "Btw verlegd."
    settings.save()
    contact = Contact.objects.create(
        company_name="Klant BV", customer_number="7", vat_number="NL000099998B57", country="NL"
    )
    person = Contact.objects.create(first_name="Sam", last_name="Jansen", customer_number="8")

    def draft(kind, on, lines, to=contact):
        document = Document.objects.create(
            kind=kind, status="draft", contact=to, issue_date=date.fromisoformat(on)
        )
        for position, (quantity, price, rate, *charged) in enumerate(lines):
            DocumentLine.objects.create(
                document=document,
                position=position,
                description=f"=Regel {position + 1}",
                quantity=quantity,
                unit="uur" if quantity else "",
                unit_price_cents=price,
                tax_rate_bp=rate,
                reverse_charge=bool(charged and charged[0]),
            )
        return document

    first = issue(draft("invoice", "2025-03-10", ((2, 12550, 2100), (None, 999, 900))))
    issue(draft("invoice", "2025-05-01", ((Decimal("1.5"), 3333, 2100), (1, 5000, 0, True))))
    Payment.objects.create(document=first, paid_on=date(2025, 3, 20), amount_cents=10000)
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=first.pk))
    credit_note.issue_date = date(2025, 4, 1)
    credit_note.save()
    issue(credit_note)
    quote = accept_quote(send_quote(draft("quote", "2025-06-01", ((1, 20000, 2100),), to=person)))
    invoice = convert_to_invoice(quote)
    invoice.issue_date = date(2025, 6, 10)
    invoice.save()
    issue(invoice)

    software = ExpenseCategory.objects.create(name="Software", sort_order=0)
    expense = create_expense(
        [
            ExpenseLineInput("Licentie", 12100, 2100, software, vat_rate="21"),
            ExpenseLineInput("Boek", 2180, 180, None, vat_rate="9"),
        ],
        date=date(2025, 2, 2),
        supplier="Hosting BV",
        description="Jaarlicentie",
    )
    Attachment.objects.create(
        expense=expense, file=ContentFile(b"bon-een", name="bon.pdf"), kind="receipt"
    )
    create_expense([ExpenseLineInput("", 500, None, None)], date=date(2025, 2, 3), supplier="Kiosk")
    # Still to pay (#398): one open with a due date, one paid by hand.
    create_expense(
        [ExpenseLineInput("Drukwerk", 6050, 1050, None, vat_rate="21")],
        date=date(2025, 3, 1),
        supplier="Drukkerij",
        to_pay=True,
        due_date=date(2025, 3, 31),
    )
    # Paid in parts (#398, part 2): a part privately; the rest open.
    from huismus.expenses import payment

    payment.mark_paid(
        Expense.objects.get(supplier="Drukkerij"),
        date(2025, 3, 10),
        privately=True,
        amount_cents=2000,
    )
    create_expense(
        [ExpenseLineInput("Hosting", 1210, 210, None, vat_rate="21")],
        date=date(2025, 3, 2),
        supplier="Hosting Noord",
        to_pay=True,
        paid_on=date(2025, 3, 20),
    )


def _vat_settings():
    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.kor_enabled = False
    settings.reverse_charge_text = "Btw verlegd."
    settings.save()


@pytest.mark.parametrize("language", ["nl", "en"])
def test_without_the_kor_everything_comes_back_in_either_language(tmp_path, language):
    content, before = _exported_and_gone(_with_vat, language=language)
    _vat_settings()

    run = run_import(_write(tmp_path, content), commit=True)

    assert _figures() == before
    assert run.report["sales_invoices"]["discrepancies"] == []
    assert run.report["sales_invoices"]["refused"] == []
    assert run.report["notes"] == []

    # The credit note credits its invoice, the invoice knows its quote.
    credit_note = Document.objects.get(kind="credit_note")
    assert credit_note.related_document.kind == "invoice"
    assert credit_note.total_cents > 0
    assert credit_note.lines.first().description == "=Regel 1"
    quote = Document.objects.get(kind="quote")
    assert quote.status == "accepted"
    assert [d.kind for d in quote.related_documents.all()] == ["invoice"]
    assert quote.contact.last_name == "Jansen"

    # Reverse charge keeps its line and its text.
    charged = DocumentLine.objects.get(reverse_charge=True)
    assert charged.document.reverse_charge_text_snapshot == "Btw verlegd."
    assert charged.document.contact_snapshot["vat_number"] == "NL000099998B57"

    # Every document has the PDF it was exported with as its original.
    for document in Document.objects.all():
        original = document.primary_original_pdf()
        assert original is not None, document.number
        assert original.file.read() == b"%PDF-" + document.number.encode()

    # Expenses: gross, VAT, rate and category per line, and the receipt.
    expense = Expense.objects.get(supplier="Hosting BV")
    assert (expense.amount_cents, expense.vat_info_cents) == (14280, 2280)
    assert [
        (line.description, line.amount_cents, line.vat_info_cents, line.vat_rate)
        for line in expense.lines.all()
    ] == [("Licentie", 12100, 2100, "21"), ("Boek", 2180, 180, "9")]
    assert expense.lines.first().category.name == "Software"
    receipt = expense.attachments.get(kind="receipt")
    assert receipt.file.read() == b"bon-een"
    # Without the expense number the export put in front of it.
    assert receipt.file.name.rsplit("/", 1)[-1].startswith("bon")
    kiosk = Expense.objects.get(supplier="Kiosk")
    assert (kiosk.amount_cents, kiosk.vat_info_cents) == (500, None)
    assert (kiosk.to_pay, kiosk.due_date, kiosk.payments.exists()) == (False, None, False)
    # Still to pay comes back with its due date and the day it was paid.
    printer = Expense.objects.get(supplier="Drukkerij")
    assert (printer.to_pay, printer.due_date) == (True, date(2025, 3, 31))
    assert [(p.paid_on, p.amount_cents, p.privately) for p in printer.payments.all()] == [
        (date(2025, 3, 10), 2000, True)
    ]
    hosting = Expense.objects.get(supplier="Hosting Noord")
    assert hosting.to_pay and hosting.payments.get().paid_on == date(2025, 3, 20)
    assert run.report["expenses"]["missing_receipts"] == ["Kiosk", "Drukkerij", "Hosting Noord"]


def test_a_dry_run_writes_no_files(tmp_path, settings):
    content, _before = _exported_and_gone(_with_vat)
    _vat_settings()
    attachments = settings.DATA_DIR / "attachments"
    before = sorted(attachments.rglob("*")) if attachments.exists() else []

    run_import(_write(tmp_path, content), commit=False)

    assert (sorted(attachments.rglob("*")) if attachments.exists() else []) == before


def test_an_export_from_before_expense_payments_reads_betaald_op(tmp_path):
    """#398, part 2: a ZIP without uitgavebetalingen.csv reads as before:
    "betaald op" of the expense is one payment for its whole amount."""
    content, _before = _exported_and_gone(_with_vat)
    source = zipfile.ZipFile(io.BytesIO(content))
    stripped = io.BytesIO()
    with zipfile.ZipFile(stripped, "w") as archive:
        for name in source.namelist():
            if "uitgavebetalingen" not in name:
                archive.writestr(name, source.read(name))
    _vat_settings()

    run_import(_write(tmp_path, stripped.getvalue()), commit=True)

    hosting = Expense.objects.get(supplier="Hosting Noord")
    assert [(p.paid_on, p.amount_cents) for p in hosting.payments.all()] == [
        (date(2025, 3, 20), 1210)
    ]
    assert not Expense.objects.get(supplier="Drukkerij").payments.exists()


def _mixed_settings():
    settings = Settings.load()
    settings.business_name = "Voorbeeld Praktijk"
    settings.kor_enabled = False
    settings.vat_mixed = True
    settings.exempt_text = "Vrijgesteld van btw."
    settings.save()


def _with_exempt_work():
    """An invoice with a line with VAT and an exempt line (#282)."""
    _mixed_settings()
    contact = Contact.objects.create(company_name="Klant", country="NL", customer_number="1")
    document = Document.objects.create(
        kind="invoice", status="draft", contact=contact, issue_date=date(2026, 3, 1)
    )
    for position, (price, rate, exempt) in enumerate(((10000, 2100, False), (8000, 0, True))):
        DocumentLine.objects.create(
            document=document,
            position=position,
            description=f"Regel {position}",
            quantity=Decimal(1),
            unit_price_cents=price,
            tax_rate_bp=rate,
            vat_exempt=exempt,
        )
    issue(document)


def test_exempt_work_comes_back_with_its_line_row_and_text(tmp_path):
    content, before = _exported_and_gone(_with_exempt_work)
    assert _csv(content, "facturen.csv")[0]["omzet vrijgesteld"] == "80,00"
    _mixed_settings()

    run = run_import(_write(tmp_path, content), commit=True)

    assert _figures() == before
    assert run.report["sales_invoices"]["discrepancies"] == []
    exempt = DocumentLine.objects.get(vat_exempt=True)
    assert exempt.document.exempt_text_snapshot == "Vrijgesteld van btw."
    assert exempt.document.kor_text_snapshot == ""
    assert DocumentVatRow.objects.get(vat_exempt=True).revenue_cents == 8000


def _with_shared_costs():
    """Expense lines for each kind of work and an own percentage (#282)."""
    from huismus.expenses.models import UsedFor, VatDeductionPercentage, VatRate

    _mixed_settings()
    create_expense(
        [
            ExpenseLineInput("Huur", 12100, 2100, None, VatRate.HIGH, used_for=UsedFor.BOTH),
            ExpenseLineInput("Boek", 1090, 90, None, VatRate.LOW, used_for=UsedFor.EXEMPT),
            ExpenseLineInput("Papier", 1210, 210, None, VatRate.HIGH),
        ],
        date=date(2026, 3, 2),
        supplier="Leverancier",
    )
    VatDeductionPercentage.objects.create(year=2026, percent_bp=4025)


def test_which_work_and_the_own_percentage_come_back(tmp_path):
    from huismus.expenses.models import ExpenseLine, UsedFor, VatDeductionPercentage

    content, _before = _exported_and_gone(_with_shared_costs)
    assert [row["voor welk werk"] for row in _csv(content, "uitgaveregels.csv")] == [
        "Allebei",
        "Vrijgesteld werk",
        "Werk met btw",
    ]
    assert _csv(content, "aftrekpercentages.csv") == [
        {"jaar": "2026", "aftrekbaar percentage": "40,25"}
    ]
    _mixed_settings()

    run = run_import(_write(tmp_path, content), commit=True)

    assert [line.used_for for line in ExpenseLine.objects.order_by("position")] == [
        UsedFor.BOTH,
        UsedFor.EXEMPT,
        UsedFor.TAXED,
    ]
    assert VatDeductionPercentage.objects.get().percent_bp == 4025
    assert "Eigen percentage voor 2026: 40,25%." in run.report["notes"]

    # Again: nothing changes, and a year that has one keeps it.
    VatDeductionPercentage.objects.update(percent_bp=5000)
    run = run_import(_write(tmp_path, content, name="again.zip"), commit=True)
    assert VatDeductionPercentage.objects.get().percent_bp == 5000
    assert ExpenseLine.objects.count() == 3
    assert any("staat al op 50%" in note for note in run.report["notes"])


def _with_projects():
    from huismus.expenses.models import Project, VatRate

    workshops = Project.at_the_bottom("Workshops")
    done = Project.objects.create(name="Najaar 2025", archived=True)
    create_expense(
        [
            ExpenseLineInput("Zaal", 18150, 3150, None, VatRate.HIGH, project=workshops),
            ExpenseLineInput("Drukwerk", 2420, 420, None, VatRate.HIGH, project=done),
            ExpenseLineInput("Koffie", 1090, 90, None, VatRate.LOW),
        ],
        date=date(2026, 3, 2),
        supplier="Buurthuis",
    )


def test_the_project_of_a_line_comes_back(tmp_path):
    """#234: the column "project" in uitgaveregels.csv; a project Huismus
    doesn't have yet is made and named in the report; again changes nothing."""
    from huismus.expenses.models import ExpenseLine, Project

    content, _before = _exported_and_gone(_with_projects)
    assert [row["project"] for row in _csv(content, "uitgaveregels.csv")] == [
        "Workshops",
        "Najaar 2025",
        "",
    ]
    Project.at_the_bottom("workshops")

    run = run_import(_write(tmp_path, content), commit=True)

    assert [
        line.project.name if line.project else None
        for line in ExpenseLine.objects.order_by("position")
    ] == ["workshops", "Najaar 2025", None]
    assert run.report["expenses"]["new_projects"] == ["Najaar 2025"]
    run = run_import(_write(tmp_path, content, name="again.zip"), commit=True)
    assert Project.objects.count() == 2
    assert ExpenseLine.objects.count() == 3


def _invoices_with_projects():
    """An invoice with a project, an archived one and none, and a quote
    whose line has a project (#550)."""
    from huismus.expenses.models import Project

    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.kor_enabled = False
    settings.save()
    coaching = Project.at_the_bottom("Coaching")
    done = Project.objects.create(name="Najaar 2025", archived=True)
    contact = Contact.objects.create(company_name="Klant BV", customer_number="7")
    invoice = Document.objects.create(
        kind="invoice", status="draft", contact=contact, issue_date=date(2026, 3, 1)
    )
    for position, project in enumerate((coaching, done, None)):
        DocumentLine.objects.create(
            document=invoice,
            position=position,
            description=f"Regel {position + 1}",
            quantity=1,
            unit_price_cents=10000,
            tax_rate_bp=2100,
            project=project,
        )
    issue(invoice)
    quote = Document.objects.create(
        kind="quote", status="draft", contact=contact, issue_date=date(2026, 2, 1)
    )
    DocumentLine.objects.create(
        document=quote,
        description="Workshop",
        unit_price_cents=45000,
        tax_rate_bp=2100,
        project=coaching,
    )
    send_quote(quote)


def test_the_project_of_an_invoice_and_quote_line_comes_back(tmp_path):
    """#550: the column "project" in regels.csv; a project Huismus doesn't
    have yet is made and named in the report; again changes nothing."""
    from huismus.expenses.models import Project

    content, before = _exported_and_gone(_invoices_with_projects)
    assert [row["project"] for row in _csv(content, "regels.csv")] == [
        "Coaching",
        "Najaar 2025",
        "",
        "Coaching",
    ]
    Project.at_the_bottom("coaching")

    run = run_import(_write(tmp_path, content), commit=True)

    invoice = Document.objects.get(kind="invoice")
    assert [line.project.name if line.project else None for line in invoice.lines.all()] == [
        "coaching",
        "Najaar 2025",
        None,
    ]
    assert Document.objects.get(kind="quote").lines.get().project.name == "coaching"
    assert run.report["sales_invoices"]["new_projects"] == ["Najaar 2025"]
    assert _figures() == before
    run_import(_write(tmp_path, content, name="again.zip"), commit=True)
    assert Project.objects.count() == 2
    assert DocumentLine.objects.count() == 4


def test_a_date_of_birth_comes_back_with_the_customer_but_not_on_the_imported_invoice(tmp_path):
    def make():
        contact = Contact.objects.create(
            last_name="de Wit", customer_number="9", birth_date=date(1985, 3, 14)
        )
        document = Document.objects.create(
            kind="invoice", status="draft", contact=contact, issue_date=date(2026, 3, 1)
        )
        DocumentLine.objects.create(document=document, description="Gesprek", unit_price_cents=9500)
        settings = Settings.load()
        settings.business_name = "Voorbeeld BV"
        settings.save()
        issue(document)

    content, before = _exported_and_gone(make)
    assert _csv(content, "klanten.csv")[0]["geboortedatum"] == "1985-03-14"
    path = _write(tmp_path, content)
    run_import(path, commit=True)

    assert _figures() == before
    assert Contact.objects.get().birth_date == date(1985, 3, 14)
    assert "birth_date" not in Document.objects.get().contact_snapshot
    assert run_import(path, commit=True).report["contacts"]["updated"] == 0


def test_a_date_of_birth_in_the_future_is_refused(tmp_path):
    rows = "klantnummer;bedrijfsnaam;achternaam;geboortedatum\r\n9;;de Wit;2999-01-01\r\n"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("klanten.csv", rows)
    with pytest.raises(ImportSourceError, match="toekomst"):
        run_import(_write(tmp_path, buffer.getvalue()), commit=False)
