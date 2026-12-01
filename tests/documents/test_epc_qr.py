# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The QR code with your IBAN and the amount (EPC QR, #375, SPEC.md M37):
a bank app that reads it fills in the transfer. The format is the European
Payments Council's EPC069-12 v3.0 (13 September 2022): one element per line,
version 002 (BIC optional), UTF-8, at most 331 bytes."""

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from huismus.documents.payment_link import epc_payload

from .test_pdf import _configure_settings

pytestmark = pytest.mark.django_db


def _invoice(price_cents=12100, **fields):
    _configure_settings()
    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(kind="invoice", status="draft", contact=contact, **fields)
    DocumentLine.objects.create(document=document, description="Uren", unit_price_cents=price_cents)
    return issue(document)


def test_the_payload_follows_the_epc_guideline():
    invoice = _invoice()
    assert epc_payload(invoice) == "\n".join(
        [
            "BCD",
            "002",
            "1",
            "SCT",
            "",  # BIC: optional in version 002 within the EEA
            "Voorbeeld BV",
            "NL91ABNA0417164300",
            "EUR121.00",
            "",  # purpose
            "",  # structured reference: not with an unstructured one
            invoice.number,
        ]
    )


def test_the_bic_goes_in_when_it_is_set():
    settings = _configure_settings()
    settings.bic = "ABNANL2A"
    settings.save()
    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=document, description="Uren", unit_price_cents=500)
    lines = epc_payload(issue(document)).split("\n")
    assert lines[4] == "ABNANL2A"
    assert lines[7] == "EUR5.00"


def test_a_long_business_name_is_cut_to_70_characters_and_331_bytes():
    invoice = _invoice()
    long_name = {**invoice.business_snapshot, "business_name": "Ä" * 120}
    document = Document(
        kind="invoice", number=invoice.number, total_cents=100, business_snapshot=long_name
    )
    assert epc_payload(document).split("\n")[5] == "Ä" * 70
    # Four bytes a character: then the name gets shorter still.
    wide_name = {**invoice.business_snapshot, "business_name": "😀" * 70}
    document.business_snapshot = wide_name
    assert len(epc_payload(document).encode()) <= 331


def test_no_code_without_an_iban_a_positive_total_or_euros():
    invoice = _invoice()
    snapshot = {**invoice.business_snapshot, "iban": ""}
    assert epc_payload(Document(kind="invoice", total_cents=100, business_snapshot=snapshot)) == ""
    assert epc_payload(_invoice(price_cents=0)) == ""
    assert epc_payload(_invoice(currency="USD")) == ""


@pytest.mark.parametrize("kind", ["credit_note", "quote"])
def test_no_code_on_a_credit_note_or_quote(kind):
    invoice = _invoice()
    document = Document(
        kind=kind, number="X-1", total_cents=100, business_snapshot=invoice.business_snapshot
    )
    assert epc_payload(document) == ""


def test_an_invoice_issued_before_this_version_gets_no_code():
    # The code is new on the invoice: an invoice issued before keeps its
    # PDF as it was (invariant 5). Its snapshot has no "epc_qr".
    invoice = _invoice()
    snapshot = {k: v for k, v in invoice.business_snapshot.items() if k != "epc_qr"}
    assert (
        epc_payload(
            Document(kind="invoice", number="1", total_cents=100, business_snapshot=snapshot)
        )
        == ""
    )


def test_an_imported_invoice_gets_no_code():
    from huismus.documents.snapshots import imported_business_snapshot

    _configure_settings()
    snapshot = imported_business_snapshot(Settings.load())
    assert (
        epc_payload(
            Document(kind="invoice", number="1", total_cents=100, business_snapshot=snapshot)
        )
        == ""
    )


def test_a_name_with_accents_and_the_longest_number_still_fits():
    invoice = _invoice()
    snapshot = {**invoice.business_snapshot, "business_name": ("Café & Zoon é" * 6)[:69]}
    document = Document(
        kind="invoice", number="X" * 50, total_cents=99_999_999_999, business_snapshot=snapshot
    )
    lines = epc_payload(document).split("\n")
    assert lines[5] == snapshot["business_name"]
    assert lines[7] == "EUR999999999.99"
    assert lines[10] == "X" * 50
    assert len("\n".join(lines).encode()) <= 331


def test_above_the_limit_of_the_standard_there_is_no_code():
    invoice = _invoice()
    document = Document(
        kind="invoice",
        number="1",
        total_cents=100_000_000_000,
        business_snapshot=invoice.business_snapshot,
    )
    assert epc_payload(document) == ""


def test_a_drafts_preview_has_no_description_and_no_line_after_the_amount():
    # "The last populated element is not followed by any ... separator."
    from huismus.documents.snapshots import business_snapshot

    _configure_settings()
    draft = Document(
        kind="invoice",
        number="",
        total_cents=12100,
        business_snapshot=business_snapshot(Settings.load()),
    )
    assert epc_payload(draft).endswith("\nEUR121.00")


def test_the_pdf_has_the_code_and_says_what_it_does():
    from huismus.documents.pdf import render_pdf

    from .test_pdf import _pdf_text

    text = _pdf_text(render_pdf(_invoice()))
    assert "Scan hem met je bankapp" in text
    # The IBAN stays as text in the payment sentence.
    assert "NL91 ABNA 0417 1643 00" in text


def test_no_number_longer_than_the_document_allows():
    # The number field holds 50 characters: the test above uses the longest.
    assert Document._meta.get_field("number").max_length == 50
