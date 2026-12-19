# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Moneybird's incoming documents become Expense rows with their receipts
(SPEC.md section 7): gross amounts (invariant 7), idempotent, dry run
writes nothing, every total checked to the cent (invariant 6)."""

import shutil
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from django.db import transaction

from huismus.core.models import Attachment
from huismus.expenses.models import Expense, ExpenseCategory
from huismus.imports.commit import import_expenses
from huismus.imports.expenses import ParsedExpense, ParsedExpenseLine, parse_expenses
from huismus.imports.models import ImportRun
from huismus.imports.pipeline import run_import
from huismus.imports.sources import ImportSourceError, read_files
from huismus.ledger import rgs

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "moneybird-example-data"


def _rolled_back(importer, *args, **kwargs):
    """A dry run as imports.pipeline does one: the importer in a
    transaction that is rolled back, so only its report is left."""
    with transaction.atomic():
        report = importer(*args, **kwargs)
        transaction.set_rollback(True)
    return report


@pytest.fixture(autouse=True)
def _media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


def _expense(**overrides) -> ParsedExpense:
    values = {
        "external_id": "1",
        "reference": "F-42",
        "status": "paid",
        "date": date(2014, 5, 1),
        "supplier": "Drukkerij Voorbeeld",
        "currency": "EUR",
        "stated_subtotal_cents": 1000,
        "stated_tax_cents": 210,
        "stated_total_cents": 1210,
        "lines": [ParsedExpenseLine("Visitekaartjes", 1000, "Drukwerk")],
    }
    return ParsedExpense(**{**values, **overrides})


def test_a_document_becomes_one_gross_expense_with_its_lines():
    import_expenses([_expense()], {}, write_attachments=True)

    expense = Expense.objects.get()
    assert expense.date == date(2014, 5, 1)
    assert expense.supplier == "Drukkerij Voorbeeld"
    assert expense.amount_cents == 1210  # gross, invariant 7
    assert expense.vat_info_cents == 210
    assert (expense.source, expense.external_id) == ("moneybird", "1")
    line = expense.lines.get()
    assert (line.description, line.amount_cents, line.vat_info_cents) == (
        "Visitekaartjes",
        1210,
        210,
    )
    assert line.category.name == "Drukwerk"


def test_each_line_keeps_its_vat_rate_and_an_unknown_one_is_named():
    """SPEC.md M21, part 2: a rate Huismus doesn't know stays empty and the
    dry run names it, with the document (hard rule 6)."""
    parsed = _expense(
        lines=[
            ParsedExpenseLine("Visitekaartjes", 500, "Drukwerk", "21", "21% btw"),
            ParsedExpenseLine("Oud tarief", 500, "Drukwerk", "", "6% btw"),
        ]
    )

    report = import_expenses([parsed], {}, write_attachments=True)

    assert [line.vat_rate for line in Expense.objects.get().lines.all()] == ["21", ""]
    assert report.unknown_vat_rates == ["F-42 (Drukkerij Voorbeeld): 6% btw"]


def test_a_rate_without_a_name_is_named_too_and_no_rate_columns_is_no_message():
    with_number = ParsedExpenseLine("Oud", 500, "", "", "", "6")
    without = ParsedExpenseLine("Geen kolommen", 500, "")
    parsed = _expense(lines=[with_number, without], stated_tax_cents=0, stated_total_cents=1000)

    report = import_expenses([parsed], {}, write_attachments=True)

    assert report.unknown_vat_rates == ["F-42 (Drukkerij Voorbeeld): 6%"]


def test_each_line_keeps_its_own_category_and_the_lines_add_up_to_what_was_paid():
    # huismus-intern/besluiten.md, 2026-11-02: the data model follows Moneybird.
    lines = [
        ParsedExpenseLine("Visitekaartjes", 600, "Drukwerk"),
        ParsedExpenseLine("Hosting", 400, "Software"),
    ]

    import_expenses([_expense(lines=lines)], {}, write_attachments=True)

    expense = Expense.objects.get()
    assert [
        (line.description, line.amount_cents, line.vat_info_cents, line.category.name)
        for line in expense.lines.all()
    ] == [("Visitekaartjes", 726, 126, "Drukwerk"), ("Hosting", 484, 84, "Software")]
    assert expense.amount_cents == 1210


def test_a_category_is_found_by_name_or_made_once():
    existing = ExpenseCategory.objects.create(name="Drukwerk", sort_order=3)
    lines = [ParsedExpenseLine("a", 500, "Drukwerk"), ParsedExpenseLine("b", 500, "Software")]

    import_expenses(
        [_expense(lines=lines), _expense(external_id="2", lines=lines)], {}, write_attachments=True
    )

    assert sorted(ExpenseCategory.objects.values_list("name", "sort_order")) == [
        ("Drukwerk", 3),
        ("Software", 4),
    ]
    assert existing.lines.count() == 2
    # Moneybird's export has no RGS code: Huismus's suggestion (#397).
    made = ExpenseCategory.objects.get(name="Software")
    assert made.rgs_code == "" and rgs.code_of(made) == "WBedKanSof"


def test_a_line_without_a_category_stays_without():
    import_expenses(
        [_expense(lines=[ParsedExpenseLine("a", 1000, "")])], {}, write_attachments=True
    )

    assert Expense.objects.get().lines.get().category is None


def test_the_description_is_the_suppliers_reference():
    # The lines have their own descriptions now; the reference makes the
    # expense findable by the supplier's invoice number.
    import_expenses([_expense()], {}, write_attachments=True)

    assert Expense.objects.get().description == "F-42"


def test_a_document_without_lines_gets_one_line_with_the_total():
    import_expenses([_expense(lines=[])], {}, write_attachments=True)

    line = Expense.objects.get().lines.get()
    assert (line.description, line.amount_cents, line.category) == ("", 1210, None)


def test_a_foreign_currency_gets_no_vat_info():
    import_expenses([_expense(currency="GBP", stated_tax_cents=None)], {}, write_attachments=True)

    assert Expense.objects.get().vat_info_cents is None


def test_every_status_becomes_an_expense():
    import_expenses(
        [_expense(status="open"), _expense(external_id="2", status="late")],
        {},
        write_attachments=True,
    )

    assert Expense.objects.count() == 2


def test_lines_that_dont_add_up_to_the_subtotal_are_reported_and_imported_as_stated():
    lines = [ParsedExpenseLine("Visitekaartjes", 999, "")]

    report = import_expenses([_expense(lines=lines)], {}, write_attachments=True)

    assert report.discrepancies == [
        "Uitgave F-42 (Drukkerij Voorbeeld): subtotaal Moneybird € 10,00, Huismus € 9,99"
    ]
    assert Expense.objects.get().amount_cents == 1210


def test_subtotal_plus_vat_not_being_the_total_is_reported():
    report = import_expenses([_expense(stated_total_cents=1211)], {}, write_attachments=True)

    assert report.discrepancies == [
        "Uitgave F-42 (Drukkerij Voorbeeld): totaal Moneybird € 12,11, Huismus € 12,10"
    ]
    assert Expense.objects.get().amount_cents == 1211  # Moneybird's own, as with invoices


def test_vat_is_not_recomputed_from_the_lines():
    # A receipt's VAT is typed over from the receipt (17 of the 54
    # fixture documents differ a cent from 21% of the subtotal). It is for
    # information only under the KOR, so recomputing it would only add
    # false discrepancies (huismus-intern/besluiten.md).
    report = import_expenses(
        [_expense(stated_tax_cents=211, stated_total_cents=1211)], {}, write_attachments=True
    )

    assert report.discrepancies == []


def test_receipts_are_attached_on_a_commit():
    receipts = {"1": [("factuur.pdf", b"%PDF-1.4 bon"), ("foto.jpg", b"jpeg")]}

    import_expenses([_expense()], receipts, write_attachments=True)

    attachments = Attachment.objects.filter(expense=Expense.objects.get()).order_by("pk")
    assert [(a.filename, a.kind, a.source) for a in attachments] == [
        ("factuur.pdf", "receipt", "moneybird"),
        ("foto.jpg", "receipt", "moneybird"),
    ]
    assert attachments[0].file.read() == b"%PDF-1.4 bon"
    assert len(attachments[0].sha256) == 64


def test_a_document_without_a_receipt_is_reported_and_imported():
    report = import_expenses([_expense()], {}, write_attachments=True)

    assert report.missing_receipts == ["F-42 (Drukkerij Voorbeeld)"]
    assert Expense.objects.count() == 1


def test_importing_again_changes_nothing():
    receipts = {"1": [("factuur.pdf", b"%PDF-1.4 bon")]}
    import_expenses([_expense()], receipts, write_attachments=True)

    report = import_expenses([_expense(stated_total_cents=9999)], receipts, write_attachments=True)

    assert (report.new, report.unchanged) == (0, 1)
    assert Expense.objects.get().amount_cents == 1210
    assert Attachment.objects.count() == 1


def test_receipts_are_not_written_without_write_attachments(tmp_path, settings):
    receipts = {"1": [("factuur.pdf", b"%PDF-1.4 bon")]}

    import_expenses([_expense()], receipts, write_attachments=False)

    assert Attachment.objects.count() == 0
    assert not (tmp_path / "media").exists()


# The whole export, through the pipeline.


@pytest.mark.parametrize(("year", "count"), [(2013, 22), (2014, 32)])
def test_a_year_export_imports_every_expense_with_its_receipt_to_the_cent(year, count):
    files = read_files(FIXTURES / f"lindeboom_communicatie_{year}")
    parsed = parse_expenses(files["documents/inkoop.xlsx"], files["documents_details/inkoop.xlsx"])

    run = run_import(FIXTURES / f"lindeboom_communicatie_{year}.zip", commit=True)

    report = run.report["expenses"]
    assert (report["new"], report["discrepancies"], report["missing_receipts"]) == (count, [], [])
    assert Expense.objects.count() == count
    assert sum(e.amount_cents for e in Expense.objects.all()) == sum(
        p.stated_total_cents for p in parsed
    )
    assert Expense.objects.filter(attachments__isnull=True).count() == 0


def test_a_known_expense_from_the_2014_export():
    run_import(FIXTURES / "lindeboom_communicatie_2014.zip", commit=True)

    expense = Expense.objects.get(external_id="145604905446409463")
    assert expense.date == date(2014, 12, 16)
    assert expense.supplier == "Gouden Bron Studio"
    assert expense.amount_cents == 4894
    assert expense.vat_info_cents == 850
    assert expense.description == "F1114394793"
    assert [
        (line.description, line.amount_cents, line.category.name) for line in expense.lines.all()
    ] == [
        ("Afsprakenkaartjes Tom Vrije Vallei Groep", 3914, "Ongecategoriseerde uitgaven"),
        ("Visitekaartjes Tom Vrije Vallei Groep", 980, "Ongecategoriseerde uitgaven"),
    ]
    assert [a.filename for a in expense.attachments.all()] == ["factuur.pdf"]


def test_both_years_together_and_again_change_nothing_the_second_time(tmp_path):
    for year in (2013, 2014):
        (tmp_path / f"lindeboom_communicatie_{year}.zip").write_bytes(
            (FIXTURES / f"lindeboom_communicatie_{year}.zip").read_bytes()
        )
    run_import(tmp_path, commit=True)
    attachments = Attachment.objects.count()

    second = run_import(tmp_path, commit=True)

    assert Expense.objects.count() == 54
    assert (second.report["expenses"]["new"], second.report["expenses"]["unchanged"]) == (0, 54)
    assert Attachment.objects.count() == attachments


def test_a_dry_run_writes_no_expense_and_no_receipt_file(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path

    run = run_import(FIXTURES / "lindeboom_communicatie_2014.zip", commit=False)

    assert run.report["expenses"]["new"] == 32
    assert Expense.objects.count() == 0
    assert ImportRun.objects.count() == 0
    assert list(tmp_path.iterdir()) == []


def test_an_export_without_incoming_documents_has_no_expenses_section():
    run = run_import(FIXTURES / "lindeboom_communicatie_2019.zip", commit=False)

    assert run.report["expenses"] is None


def test_another_kind_of_incoming_document_is_named_in_the_report(tmp_path):
    import io
    import zipfile

    import openpyxl

    source = (FIXTURES / "lindeboom_communicatie_2014.zip").read_bytes()
    target = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(source)) as zin, zipfile.ZipFile(target, "w") as zout:
        for info in zin.infolist():
            zout.writestr(info, zin.read(info))
        workbook = openpyxl.load_workbook(
            io.BytesIO(zin.read("lindeboom_communicatie_2014/documents/inkoop.xlsx"))
        )
        workbook.active.title = "memoriaal"
        buffer = io.BytesIO()
        workbook.save(buffer)
        zout.writestr("lindeboom_communicatie_2014/documents/memoriaal.xlsx", buffer.getvalue())
    (tmp_path / "lindeboom_communicatie_2014.zip").write_bytes(target.getvalue())

    run = run_import(tmp_path / "lindeboom_communicatie_2014.zip", commit=False)

    assert (
        "In memoriaal.xlsx staat een tabblad dat Huismus niet kent: memoriaal. "
        "Huismus neemt het niet over, maar bewaart het wel." in run.report["notes"]
    )
    assert run.report["expenses"]["new"] == 32


def test_parsed_expense_is_comparable_for_combining_exports():
    # pipeline._combine() counts identical copies once by comparing them.
    assert _expense() == replace(_expense())


def test_expenses_without_their_lines_fail_clearly(tmp_path):
    # (Without documents/ the copy in documents_archive/ still holds the
    # documents, as with invoices: that imports normally.)
    shutil.copytree(FIXTURES / "lindeboom_communicatie_2014", tmp_path / "2014")
    shutil.rmtree(tmp_path / "2014" / "documents_details")

    with pytest.raises(ImportSourceError, match="uitgaveregels"):
        run_import(tmp_path / "2014", commit=False)


def test_the_vat_stays_exactly_moneybirds_even_when_its_totals_dont_add_up():
    lines = [ParsedExpenseLine("a", 600, ""), ParsedExpenseLine("b", 400, "")]

    import_expenses([_expense(lines=lines, stated_total_cents=1215)], {}, write_attachments=True)

    expense = Expense.objects.get()
    assert (expense.amount_cents, expense.vat_info_cents) == (1215, 210)


def test_the_report_names_the_categories_the_import_makes():
    ExpenseCategory.objects.create(name="Drukwerk")
    lines = [ParsedExpenseLine("a", 500, "Drukwerk"), ParsedExpenseLine("b", 500, "Software")]

    report = _rolled_back(
        import_expenses,
        [_expense(lines=lines), _expense(external_id="2", lines=lines)],
        {},
        write_attachments=False,
    )

    assert report.new_categories == ["Software"]
    assert ExpenseCategory.objects.count() == 1  # a dry run keeps nothing


# Still to pay (#398; product-owner agent 2026-12-18, point 1).


def test_not_paid_in_moneybird_is_still_to_pay_with_its_due_date():
    report = import_expenses(
        [_expense(status="open", due_date=date(2014, 3, 1))], {}, write_attachments=True
    )

    expense = Expense.objects.get()
    assert (expense.to_pay, expense.due_date) == (True, date(2014, 3, 1))
    assert not expense.payments.exists()
    assert len(report.still_to_pay) == 1


def test_paid_after_its_date_is_paid_on_that_day():
    parsed = _expense(status="paid", due_date=date(2014, 5, 31), paid_on=date(2014, 5, 20))
    report = import_expenses([parsed], {}, write_attachments=True)

    expense = Expense.objects.get()
    assert expense.to_pay
    assert expense.payments.get().paid_on == date(2014, 5, 20)
    assert report.still_to_pay == []


def test_paid_on_or_before_its_date_is_paid_at_once():
    parsed = _expense(status="paid", due_date=date(2014, 3, 1), paid_on=_expense().date)
    import_expenses([parsed], {}, write_attachments=True)

    expense = Expense.objects.get()
    assert (expense.to_pay, expense.due_date) == (False, None)
    assert not expense.payments.exists()


def test_the_fixtures_read_due_date_and_paid_on():
    year = FIXTURES / "lindeboom_communicatie_2014"
    parsed = parse_expenses(
        (year / "documents" / "inkoop.xlsx").read_bytes(),
        (year / "documents_details" / "inkoop.xlsx").read_bytes(),
    )

    assert all(expense.paid_on is not None for expense in parsed)
    assert any(expense.due_date is not None for expense in parsed)


def test_a_status_huismus_does_not_know_is_paid_at_once():
    # Only Moneybird's statuses of a document not paid yet make it still to
    # pay; another one isn't guessed (CLAUDE.md rule 6).
    report = import_expenses([_expense(status="uncollectible")], {}, write_attachments=True)

    assert not Expense.objects.get().to_pay
    assert report.still_to_pay == []
