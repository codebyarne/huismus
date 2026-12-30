# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An expense to check from a supplier's e-invoice (issue #378;
huismus/expenses/einvoice_expense.py): gross lines per VAT rate, the PDF as
receipt, the .xml along with it, and an ordinary receipt for anything
Huismus can't read to the cent."""

import datetime

import pytest
from django.core.files.base import ContentFile

from huismus.business.models import Settings
from huismus.core.models import Attachment
from huismus.demo.einvoice import PDF, invoice, line, subtotal
from huismus.expenses import einvoice_expense, inbox, reading
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, VatRate

pytestmark = pytest.mark.django_db


def _tray(content: bytes, name="factuur.xml") -> Attachment:
    return Attachment.objects.create(
        file=ContentFile(content, name=name), kind="receipt", source=inbox.SOURCE
    )


def test_an_expense_to_check_with_gross_lines_per_rate():
    xml = invoice(
        lines=line("Boek", "50.00", percent="9") + line("Licentie", "100.00"),
        subtotals=subtotal("100.00", "21.00") + subtotal("50.00", "4.50", percent="9"),
        tax_total="25.50",
        exclusive="150.00",
        inclusive="175.50",
    )
    outcome = einvoice_expense.fill(_tray(xml))
    expense = outcome.expense
    assert expense.date == datetime.date(2026, 11, 20)
    assert expense.supplier == "Hosting De Wolk B.V."
    assert expense.description == "Factuur F-2026-0815"
    assert expense.needs_review
    assert expense.source == einvoice_expense.SOURCE
    # Gross, invariant 7: the total of the e-invoice, to the cent.
    assert expense.amount_cents == 17550
    assert expense.vat_info_cents == 2550
    assert [
        (line.description, line.amount_cents, line.vat_info_cents, line.vat_rate, line.category)
        for line in expense.lines.all()
    ] == [
        ("Licentie", 12100, 2100, VatRate.HIGH, None),
        ("Boek", 5450, 450, VatRate.LOW, None),
    ]


def test_the_embedded_pdf_is_the_receipt_and_the_xml_goes_along():
    receipt = _tray(invoice())
    expense = einvoice_expense.fill(receipt).expense
    files = {a.filename: a for a in expense.attachments.all()}
    assert set(files) == {"factuur.xml", "factuur.pdf"}
    with files["factuur.pdf"].file.open("rb") as pdf:
        assert pdf.read() == PDF
    assert not Attachment.objects.in_tray().exists()
    receipt.refresh_from_db()
    assert receipt.read_at is not None


def test_without_a_pdf_huismus_renders_a_readable_one():
    expense = einvoice_expense.fill(_tray(invoice(pdf=None), name="wolk.xml")).expense
    pdf = expense.attachments.get(file__endswith=".pdf")
    assert pdf.filename == "wolk.pdf"
    with pdf.file.open("rb") as file:
        assert file.read().startswith(b"%PDF-")


def test_the_readable_pdf_names_supplier_number_and_total():
    from io import BytesIO

    from pypdf import PdfReader

    from huismus.expenses.einvoice import read

    data = einvoice_expense.readable_pdf(read(invoice(pdf=None)))
    text = PdfReader(BytesIO(data)).pages[0].extract_text()
    assert "Hosting De Wolk B.V." in text
    assert "F-2026-0815" in text
    assert "145,20" in text


def test_under_the_kor_the_expense_is_gross_too():
    settings = Settings.load()
    settings.kor_enabled = True
    settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.save()
    expense = einvoice_expense.fill(_tray(invoice())).expense
    assert expense.amount_cents == 14520


@pytest.mark.parametrize("only_private", [True, False])
def test_with_only_a_private_account_it_is_paid_privately(only_private):
    """No form makes this expense, so it follows the setting itself (M59)."""
    settings = Settings.load()
    settings.only_private_account = only_private
    settings.save()
    expense = einvoice_expense.fill(_tray(invoice())).expense
    assert expense.paid_privately is only_private


def test_an_unreadable_xml_stays_in_the_tray_with_its_reason():
    receipt = _tray(b"<iets>anders</iets>")
    outcome = einvoice_expense.fill(receipt)
    assert outcome.expense is None
    receipt.refresh_from_db()
    assert receipt.expense is None
    assert receipt.read_reason == einvoice_expense.NOT_FILLED
    # Read: never sent to an AI service.
    assert receipt.read_at is not None
    assert not reading.receipts_to_read().exists()
    assert reading.reason_sentence(receipt) == (
        "Huismus kan deze e-factuur niet invullen. Maak de uitgave zelf."
    )
    assert not Expense.objects.exists()


def test_like_an_expense_that_is_there():
    there = create_expense(
        [ExpenseLineInput("Hosting", 14520, 2520, None, VatRate.HIGH)],
        date=datetime.date(2026, 11, 20),
        supplier="Hosting De Wolk",
    )
    receipt = _tray(invoice())
    outcome = einvoice_expense.fill(receipt)
    assert outcome.expense is None
    receipt.refresh_from_db()
    assert receipt.read_reason == reading.SIMILAR
    assert receipt.read_similar == there
    assert Expense.objects.count() == 1


def test_attach_to_an_expense_there_is_keeps_its_fields():
    expense = create_expense(
        [ExpenseLineInput("Hosting", 9999, None, None, "")],
        date=datetime.date(2026, 1, 2),
        supplier="Zelf getypt",
    )
    einvoice_expense.attach_to(expense, ContentFile(invoice(), name="factuur.xml"))
    expense.refresh_from_db()
    assert expense.amount_cents == 9999
    assert expense.supplier == "Zelf getypt"
    assert sorted(a.filename for a in expense.attachments.all()) == [
        "factuur.pdf",
        "factuur.xml",
    ]


def test_attach_an_unreadable_xml_keeps_just_the_xml():
    expense = create_expense(
        [ExpenseLineInput("Hosting", 9999, None, None, "")],
        date=datetime.date(2026, 1, 2),
    )
    einvoice_expense.attach_to(expense, ContentFile(b"<x/>", name="x.xml"))
    assert [a.filename for a in expense.attachments.all()] == ["x.xml"]


def test_reverse_charge_has_its_rate_but_the_vat_is_yours_to_fill_in():
    xml = invoice(
        country="DE",
        lines=line("Software", "100.00", category="AE", percent="0"),
        subtotals=subtotal("100.00", "0.00", category="AE", percent="0"),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    expense = einvoice_expense.fill(_tray(xml)).expense
    [only] = expense.lines.all()
    assert (only.amount_cents, only.vat_info_cents, only.vat_rate) == (
        10000,
        None,
        VatRate.REVERSE_EU,
    )
    assert expense.needs_review


def test_zero_rate_has_vat_zero():
    xml = invoice(
        lines=line("Boek", "100.00", category="Z", percent="0"),
        subtotals=subtotal("100.00", "0.00", category="Z", percent="0"),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    [only] = einvoice_expense.fill(_tray(xml)).expense.lines.all()
    assert (only.vat_info_cents, only.vat_rate) == (0, VatRate.ZERO)


def test_more_than_one_pdf_the_view_is_the_receipt_and_all_go_along():
    second = b"%PDF-1.4\n% voorwaarden\n%%EOF\n"
    expense = einvoice_expense.fill(_tray(invoice(pdf=[PDF, second]))).expense
    files = {a.filename: a for a in expense.attachments.order_by("pk")}
    assert list(files) == ["factuur.xml", "factuur.pdf", "factuur-1.pdf", "factuur-2.pdf"]
    with files["factuur.pdf"].file.open("rb") as view:
        assert view.read() not in (PDF, second)
    with files["factuur-2.pdf"].file.open("rb") as file:
        assert file.read() == second


def test_the_xml_stays_byte_for_byte():
    xml = invoice()
    expense = einvoice_expense.fill(_tray(xml)).expense
    with expense.attachments.get(file__endswith=".xml").file.open("rb") as file:
        assert file.read() == xml


def test_choosing_an_expense_from_the_tray_takes_the_pdfs_along_and_undo_removes_them():
    from huismus.expenses import adding

    expense = create_expense(
        [ExpenseLineInput("Hosting", 14520, 2520, None, VatRate.HIGH)],
        date=datetime.date(2026, 11, 20),
    )
    receipt = _tray(invoice())
    einvoice_expense.fill(receipt)  # "lijkt op": stays in the tray
    receipt.refresh_from_db()
    adding.attach_receipt(expense, receipt, to_check=False)
    assert sorted(a.filename for a in expense.attachments.all()) == ["factuur.pdf", "factuur.xml"]
    assert adding.detach_receipt(expense, receipt)
    assert not expense.attachments.exists()
    assert Attachment.objects.in_tray().get() == receipt


def test_deleting_the_xml_from_the_expense_deletes_its_pdfs(client, django_user_model):
    from django.urls import reverse

    client.force_login(django_user_model.objects.create_user("t", password="x"))
    expense = einvoice_expense.fill(_tray(invoice())).expense
    xml = expense.attachments.get(file__endswith=".xml")
    client.post(reverse("expenses:receipt_delete", args=[expense.pk, xml.pk]))
    assert not expense.attachments.exists()


def test_counts_on_the_overview_as_a_new_expense_to_check():
    assert reading.EINVOICE_SOURCE == einvoice_expense.SOURCE
    einvoice_expense.fill(_tray(invoice()))
    assert reading.new_expenses() == 1


def test_the_readable_pdf_says_verlegd_for_reverse_charge():
    from io import BytesIO

    from pypdf import PdfReader

    from huismus.expenses.einvoice import read

    xml = invoice(
        pdf=None,
        country="DE",
        lines=line("Software", "100.00", category="AE", percent="0"),
        subtotals=subtotal("100.00", "0.00", category="AE", percent="0"),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    text = PdfReader(BytesIO(einvoice_expense.readable_pdf(read(xml)))).pages[0].extract_text()
    assert "verlegd" in text
    assert "(UBL)" not in text


def test_the_amount_in_like_an_expense_never_wraps():
    """Design #378, point 7: "(€ 145,20)" stays on one line on a phone."""
    create_expense(
        [ExpenseLineInput("Hosting", 14520, 2520, None, VatRate.HIGH)],
        date=datetime.date(2026, 11, 20),
    )
    receipt = _tray(invoice())
    einvoice_expense.fill(receipt)
    receipt.refresh_from_db()
    assert "€\u00a0145,20" in reading.reason_sentence(receipt)


def test_from_the_folder_in_the_administrations_language():
    from django.utils import translation

    settings = Settings.load()
    settings.default_language = "en"
    settings.save()
    receipt = _tray(invoice())
    with translation.override("nl"):
        expense = einvoice_expense.fill_if_einvoice(receipt).expense
    assert expense.description == "Invoice F-2026-0815"
