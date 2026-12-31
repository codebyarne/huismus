# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The e-invoice (UBL, SI-UBL 2.0) of an issued invoice or credit note
(issue #169, SPEC.md M39). Every file is checked against the official
validation and the UBL 2.1 schema (tests/fixtures/ubl); sources:
docs/invoice-requirements.md, "E-factuur (UBL)"."""

import base64
import hashlib
import re
from datetime import date
from decimal import Decimal
from importlib.util import find_spec
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from lxml import etree

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents import ubl
from huismus.documents.drafts import create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine
from tests.documents.ubl_validator import Validator

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parents[1] / "fixtures" / "ubl"
XSL = FIXTURES / "si-ubl-2.0.xsl"
NS = {
    "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "svrl": "http://purl.oclc.org/dsdl/svrl",
}
KOR_TEXT = "Vrijgesteld van btw onder de KOR (voorbeeldtekst)."
EXEMPT_TEXT = "Vrijgesteld van btw (voorbeeldtekst)."
REVERSE_TEXT = "Btw verlegd (voorbeeldtekst)."
PDF = ("2026-0001.pdf", b"%PDF-1.4 voorbeeld")


@pytest.fixture(scope="module")
def validation():
    if find_spec("saxonche") is None:
        pytest.skip("saxonche is not installed")
    validator = Validator(XSL)
    schemas = {
        root: etree.XMLSchema(
            etree.parse(str(FIXTURES / "xsd" / "maindoc" / f"UBL-{root}-2.1.xsd"))
        )
        for root in ("Invoice", "CreditNote")
    }

    def check(content: bytes) -> list[str]:
        """Every message of the schema and the validation: none is what
        the tests ask, warnings included."""
        tree = etree.fromstring(content)
        root = etree.QName(tree).localname
        schema = schemas[root]
        messages = [] if schema.validate(tree) else [str(e) for e in schema.error_log]
        report = etree.fromstring(validator.report(content.decode("utf-8")).encode("utf-8"))
        for failed in report.iterfind(".//svrl:failed-assert", NS):
            text = failed.findtext("svrl:text", namespaces=NS)
            messages.append(f"{failed.get('flag')}: {' '.join(text.split())}")
        return messages

    yield check
    validator.close()


def _settings(**fields):
    settings = Settings.load()
    values = {
        "business_name": "Studio Voorbeeld",
        "address_line1": "Hoofdstraat 1",
        "postal_code": "1234 AB",
        "city": "Utrecht",
        "country": "NL",
        "kvk_number": "12345678",
        "vat_number": "NL000099998B57",
        "iban": "NL91ABNA0417164300",
        "email": "info@example.invalid",
        "kor_enabled": False,
        "kor_text": KOR_TEXT,
        "vat_exempt": False,
        "exempt_text": EXEMPT_TEXT,
        "reverse_charge_text": REVERSE_TEXT,
    }
    values.update(fields)
    for key, value in values.items():
        setattr(settings, key, value)
    settings.save()
    return settings


def _contact(**fields):
    values = {
        "company_name": "Klant BV",
        "address_line1": "Kerkstraat 2",
        "postal_code": "5678 CD",
        "city": "Zwolle",
        "country": "NL",
        "kvk_number": "87654321",
    }
    values.update(fields)
    return Contact.objects.create(**values)


def _issued(*lines, kind="invoice", contact=None, **fields):
    """lines: (description, quantity, unit, price_cents, rate_bp, reverse)."""
    document = Document.objects.create(
        kind=kind, status="draft", contact=contact or _contact(), **fields
    )
    for position, (description, quantity, unit, price, rate, reverse) in enumerate(lines):
        DocumentLine.objects.create(
            document=document,
            position=position,
            description=description,
            quantity=quantity,
            unit=unit,
            unit_price_cents=price,
            tax_rate_bp=rate,
            reverse_charge=reverse,
        )
    return issue(document)


def _line(price=10000, rate=2100, *, quantity="1", unit="", reverse=False, text="Ontwerp"):
    return (text, quantity, unit, price, rate, reverse)


def _xml(document):
    return etree.fromstring(ubl.render_ubl(document, pdf=PDF))


def _text(tree, path):
    return tree.findtext(path, namespaces=NS)


def _categories(tree):
    return [
        (_text(sub, "cac:TaxCategory/cbc:ID"), _text(sub, "cac:TaxCategory/cbc:Percent"))
        for sub in tree.iterfind("cac:TaxTotal/cac:TaxSubtotal", NS)
    ]


# --- the official sources ---


def test_the_validation_is_the_one_the_peppol_authority_publishes():
    assert hashlib.sha256(XSL.read_bytes()).hexdigest() == (
        "73da3db0b8cf6a37a8ad17051ac1603a83a695e2fa066820803aa1283a06e140"
    )


def test_the_schemas_are_the_ones_in_the_readme():
    listing = "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  ./{path.relative_to(FIXTURES / 'xsd')}\n"
        for path in sorted((FIXTURES / "xsd").rglob("*.xsd"))
    )
    assert hashlib.sha256(listing.encode()).hexdigest() == (
        "57b5e4bdf5559623f398031b82ca81062031f5f27a90bc9c75d6fc79072635b2"
    )


# --- an invoice with VAT ---


def test_only_the_validator_s_own_process_loads_saxonche():
    """In a test's process it ends the pytest-xdist worker without a word,
    in some later test (ubl_validator.py says why)."""
    root = Path(__file__).parents[2]
    imports = re.compile(r"^\s*(import|from) saxonche|importorskip\(.saxonche", re.MULTILINE)
    found = [
        path.relative_to(root).as_posix()
        for folder in ("huismus", "desktop", "tests", "scripts")
        for path in (root / folder).rglob("*.py")
        if imports.search(path.read_text(encoding="utf-8"))
    ]
    assert found == ["tests/documents/ubl_validator.py"]


def test_an_invoice_with_vat_passes_the_official_validation(validation):
    _settings()
    invoice = _issued(_line(10000, 2100), _line(5000, 900, text="Drukwerk"))
    content = ubl.render_ubl(invoice, pdf=PDF)
    assert validation(content) == []
    tree = etree.fromstring(content)
    assert _text(tree, "cbc:ID") == invoice.number
    assert _text(tree, "cbc:InvoiceTypeCode") == "380"
    assert _text(tree, "cbc:CustomizationID") == (
        "urn:cen.eu:en16931:2017#compliant#urn:fdc:nen.nl:nlcius:v1.0"
    )
    assert _text(tree, "cac:LegalMonetaryTotal/cbc:PayableAmount") == "175.50"
    assert _text(tree, "cac:TaxTotal/cbc:TaxAmount") == "25.50"
    assert _categories(tree) == [("S", "9"), ("S", "21")]


def test_the_amounts_are_those_the_invoice_stores(validation):
    _settings()
    invoice = _issued(_line(3333, 2100, quantity="3"), _line(1999, 2100, quantity="0.5"))
    tree = _xml(invoice)
    total = tree.find("cac:LegalMonetaryTotal", NS)
    assert _text(total, "cbc:TaxExclusiveAmount") == f"{invoice.subtotal_cents / 100:.2f}"
    assert _text(total, "cbc:TaxInclusiveAmount") == f"{invoice.total_cents / 100:.2f}"
    assert validation(etree.tostring(tree)) == []


def test_the_parties_come_from_the_snapshots_not_the_settings(validation):
    _settings()
    invoice = _issued(_line())
    _settings(business_name="Nieuwe naam", city="Elders")
    Contact.objects.filter(pk=invoice.contact_id).update(company_name="Andere klant")
    tree = _xml(invoice)
    supplier = tree.find("cac:AccountingSupplierParty/cac:Party", NS)
    customer = tree.find("cac:AccountingCustomerParty/cac:Party", NS)
    assert _text(supplier, "cac:PartyLegalEntity/cbc:RegistrationName") == "Studio Voorbeeld"
    assert _text(supplier, "cac:PostalAddress/cbc:CityName") == "Utrecht"
    assert _text(supplier, "cac:PartyLegalEntity/cbc:CompanyID") == "12345678"
    assert _text(customer, "cac:PartyLegalEntity/cbc:RegistrationName") == "Klant BV"


def test_the_payment_is_a_transfer_to_the_iban_with_the_number(validation):
    _settings()
    invoice = _issued(_line())
    means = _xml(invoice).find("cac:PaymentMeans", NS)
    assert _text(means, "cbc:PaymentMeansCode") == "58"
    assert _text(means, "cbc:PaymentID") == invoice.number
    assert _text(means, "cac:PayeeFinancialAccount/cbc:ID") == "NL91ABNA0417164300"


def test_the_buyer_reference_is_the_reference_or_else_the_customer(validation):
    _settings()
    with_reference = _issued(_line(), reference="PO-4711")
    without = _issued(_line())
    assert _text(_xml(with_reference), "cbc:BuyerReference") == "PO-4711"
    assert _text(_xml(without), "cbc:BuyerReference") == "Klant BV"


def test_the_pdf_is_inside_as_the_same_bytes():
    _settings()
    invoice = _issued(_line())
    reference = _xml(invoice).find("cac:AdditionalDocumentReference", NS)
    binary = reference.find("cac:Attachment/cbc:EmbeddedDocumentBinaryObject", NS)
    assert binary.get("mimeCode") == "application/pdf"
    assert binary.get("filename") == PDF[0]
    assert base64.b64decode(binary.text) == PDF[1]


def test_the_same_invoice_gives_the_same_file():
    _settings()
    invoice = _issued(_line())
    assert ubl.render_ubl(invoice, pdf=PDF) == ubl.render_ubl(invoice, pdf=PDF)


def test_a_line_with_hours_and_a_second_line_of_text(validation):
    _settings()
    invoice = _issued(_line(8500, quantity="1.5", unit="uur", text="Advies\nWeek 12 en 13"))
    tree = _xml(invoice)
    line = tree.find("cac:InvoiceLine", NS)
    quantity = line.find("cbc:InvoicedQuantity", NS)
    assert (quantity.get("unitCode"), quantity.text) == ("HUR", "1.5")
    assert _text(line, "cac:Item/cbc:Name") == "Advies"
    assert _text(line, "cac:Item/cbc:Description") == "Advies\nWeek 12 en 13"
    assert _text(line, "cbc:LineExtensionAmount") == "127.50"
    assert validation(etree.tostring(tree)) == []


def test_a_line_without_quantity_counts_once(validation):
    _settings()
    invoice = _issued(_line(quantity=None))
    line = _xml(invoice).find("cac:InvoiceLine", NS)
    assert _text(line, "cbc:InvoicedQuantity") == "1"


def test_a_discount_line_has_a_negative_quantity_and_a_positive_price(validation):
    _settings()
    invoice = _issued(_line(10000), _line(-1500, text="Korting"))
    tree = _xml(invoice)
    discount = tree.findall("cac:InvoiceLine", NS)[1]
    assert _text(discount, "cbc:InvoicedQuantity") == "-1"
    assert _text(discount, "cac:Price/cbc:PriceAmount") == "15.00"
    assert _text(discount, "cbc:LineExtensionAmount") == "-15.00"
    assert validation(etree.tostring(tree)) == []


def test_prices_including_vat_have_lines_without_vat_that_add_up(validation):
    _settings()
    invoice = _issued(
        _line(1000, quantity="3"),
        _line(2499, quantity="1"),
        _line(1090, 900, quantity="7"),
        prices_include_vat=True,
    )
    tree = _xml(invoice)
    nets = [
        Decimal(_text(line, "cbc:LineExtensionAmount"))
        for line in tree.iterfind("cac:InvoiceLine", NS)
    ]
    assert sum(nets) * 100 == invoice.subtotal_cents
    assert _text(tree, "cac:LegalMonetaryTotal/cbc:PayableAmount") == (
        f"{invoice.total_cents / 100:.2f}"
    )
    assert validation(etree.tostring(tree)) == []


# --- without VAT ---


def test_under_the_kor_the_lines_are_exempt_with_the_kor_text(validation):
    _settings(kor_enabled=True)
    invoice = _issued(_line(10000, 0))
    tree = _xml(invoice)
    assert _categories(tree) == [("E", "0")]
    assert _text(tree, "cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReason") == (
        KOR_TEXT
    )
    assert tree.find(".//cbc:TaxExemptionReasonCode", NS) is None
    assert validation(etree.tostring(tree)) == []


def test_without_vat_for_another_reason_the_lines_are_exempt_with_that_text(validation):
    _settings(vat_exempt=True)
    invoice = _issued(_line(10000, 0))
    tree = _xml(invoice)
    assert _categories(tree) == [("E", "0")]
    assert _text(tree, ".//cbc:TaxExemptionReason") == EXEMPT_TEXT
    assert validation(etree.tostring(tree)) == []


def test_0_percent_with_vat_is_zero_rated(validation):
    _settings()
    invoice = _issued(_line(10000, 0), _line(10000, 2100))
    tree = _xml(invoice)
    assert _categories(tree) == [("Z", "0"), ("S", "21")]
    assert validation(etree.tostring(tree)) == []


def test_exempt_work_next_to_work_with_vat_is_exempt_with_its_own_text(validation):
    # #282, SPEC.md M52: an exempt line is E with the text for exempt work,
    # a 0% line beside it stays Z, a line with 21% stays S.
    _settings(vat_mixed=True)
    document = Document.objects.create(kind="invoice", status="draft", contact=_contact())
    for position, (rate, exempt) in enumerate([(2100, False), (0, True), (0, False)]):
        DocumentLine.objects.create(
            document=document,
            position=position,
            description="Werk",
            quantity="1",
            unit_price_cents=10000,
            tax_rate_bp=rate,
            vat_exempt=exempt,
        )
    tree = _xml(issue(document))
    assert sorted(_categories(tree)) == [("E", "0"), ("S", "21"), ("Z", "0")]
    reasons = [
        _text(sub, "cac:TaxCategory/cbc:TaxExemptionReason")
        for sub in tree.iterfind("cac:TaxTotal/cac:TaxSubtotal", NS)
        if _text(sub, "cac:TaxCategory/cbc:ID") == "E"
    ]
    assert reasons == [EXEMPT_TEXT]
    lines = [
        _text(line, "cac:Item/cac:ClassifiedTaxCategory/cbc:ID")
        for line in tree.iterfind("cac:InvoiceLine", NS)
    ]
    assert lines == ["S", "E", "Z"]
    assert validation(etree.tostring(tree)) == []


def test_reverse_charge_in_the_netherlands(validation):
    _settings()
    invoice = _issued(_line(10000, 0, reverse=True))
    tree = _xml(invoice)
    assert _categories(tree) == [("AE", "0")]
    assert _text(tree, ".//cbc:TaxExemptionReason") == REVERSE_TEXT
    assert validation(etree.tostring(tree)) == []


def test_reverse_charge_to_another_eu_country(validation):
    _settings()
    customer = _contact(
        country="BE", city="Antwerpen", postal_code="2000", kvk_number="", vat_number="BE0123456789"
    )
    invoice = _issued(
        _line(10000, 0, reverse=True), contact=customer, delivery_date=date(2026, 11, 2)
    )
    tree = _xml(invoice)
    assert _categories(tree) == [("K", "0")]
    assert _text(tree, "cac:Delivery/cbc:ActualDeliveryDate") == "2026-11-02"
    assert (
        _text(
            tree, "cac:Delivery/cac:DeliveryLocation/cac:Address/cac:Country/cbc:IdentificationCode"
        )
        == "BE"
    )
    assert validation(etree.tostring(tree)) == []


# --- a credit note ---


def test_a_credit_note_is_a_credit_note_that_names_its_invoice(validation):
    _settings()
    invoice = _issued(_line(10000), _line(5000, 900))
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    issue(credit_note)
    content = ubl.render_ubl(credit_note, pdf=PDF)
    assert validation(content) == []
    tree = etree.fromstring(content)
    assert etree.QName(tree).localname == "CreditNote"
    assert _text(tree, "cbc:CreditNoteTypeCode") == "381"
    assert _text(tree, "cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID") == (
        invoice.number
    )
    assert _text(tree, "cac:LegalMonetaryTotal/cbc:PayableAmount") == "175.50"
    assert len(tree.findall("cac:CreditNoteLine", NS)) == 2


# --- when there is no e-invoice ---


def test_an_invoice_with_everything_has_no_problem():
    _settings()
    assert ubl.problem(_issued(_line())) is None


def test_a_quote_or_a_draft_has_no_e_invoice():
    _settings()
    draft = Document.objects.create(kind="invoice", status="draft", contact=_contact())
    assert not ubl.applies(draft)
    assert not ubl.applies(Document(kind="quote", status="sent"))
    assert ubl.applies(_issued(_line()))


def test_without_your_vat_number_at_issue_there_is_none():
    _settings(vat_number="")
    invoice = _issued(_line())
    _settings()
    assert "je btw-nummer ontbrak" in ubl.problem(invoice)
    with pytest.raises(ubl.NoEInvoice):
        ubl.render_ubl(invoice, pdf=PDF)


@pytest.mark.parametrize("field", ["address_line1", "postal_code", "city"])
def test_a_dutch_customer_without_a_full_address_has_none(field):
    _settings()
    invoice = _issued(_line(), contact=_contact(**{field: ""}))
    assert "het adres of het land van Klant BV ontbrak" in ubl.problem(invoice)


def test_a_customer_abroad_needs_only_a_country():
    _settings()
    abroad = _contact(country="DE", address_line1="", postal_code="", city="", kvk_number="")
    assert ubl.problem(_issued(_line(), contact=abroad)) is None
    nowhere = _contact(country="", kvk_number="")
    assert "het adres of het land" in ubl.problem(_issued(_line(), contact=nowhere))


def test_reverse_charge_without_a_number_of_the_customer_has_none():
    _settings()
    invoice = _issued(_line(10000, 0, reverse=True), contact=_contact(kvk_number=""))
    assert "het btw-nummer of KvK-nummer van Klant BV" in ubl.problem(invoice)


def test_reverse_charge_outside_the_eu_has_none():
    _settings()
    customer = _contact(country="US", kvk_number="", vat_number="US123")
    invoice = _issued(_line(10000, 0, reverse=True), contact=customer)
    assert "buiten de EU" in ubl.problem(invoice)


def test_reverse_charge_to_another_eu_country_without_a_delivery_date_has_none():
    _settings()
    customer = _contact(country="BE", kvk_number="", vat_number="BE0123456789")
    invoice = _issued(_line(10000, 0, reverse=True), contact=customer)
    assert "hoort een leverdatum" in ubl.problem(invoice)


def _imported(invoice, *, line_cents=10000, **fields):
    """An issued invoice as an import stores it: rows inserted as issued,
    with the snapshots of `invoice` unless `fields` says otherwise."""
    values = {
        "kind": "invoice",
        "status": "issued",
        "number": "2014-0001",
        "issue_date": date(2014, 1, 1),
        "contact": invoice.contact,
        "contact_snapshot": invoice.contact_snapshot,
        "business_snapshot": invoice.business_snapshot,
        "subtotal_cents": 10000,
        "tax_cents": 2100,
        "total_cents": 12100,
        "source": "moneybird",
        "external_id": "1",
    }
    values.update(fields)
    imported = Document.objects.create(**{**values, "status": "draft"})
    DocumentLine.objects.create(
        document=imported,
        description="Werk",
        quantity=1,
        unit_price_cents=line_cents,
        tax_rate_bp=2100,
        line_total_cents=line_cents,
    )
    # Issued the way an import stores it: lines first, then the status.
    Document.objects.filter(pk=imported.pk).update(status="issued")
    imported.refresh_from_db()
    return imported


def test_an_imported_invoice_whose_lines_add_up_has_one(validation):
    _settings()
    imported = _imported(_issued(_line()))
    assert ubl.problem(imported) is None
    assert validation(ubl.render_ubl(imported, pdf=PDF)) == []


def test_an_imported_invoice_whose_totals_dont_follow_from_its_lines_has_none():
    _settings()
    imported = _imported(_issued(_line()), subtotal_cents=9000, tax_cents=1890, total_cents=10890)
    assert "komen uit je vorige pakket" in ubl.problem(imported)


@pytest.mark.parametrize("field", ["kvk_number", "address_line1", "postal_code", "city"])
def test_your_kvk_number_or_address_missing_from_the_snapshot_means_none(field):
    _settings()
    invoice = _issued(_line())
    imported = _imported(invoice, business_snapshot={**invoice.business_snapshot, field: ""})
    assert "je KvK-nummer of adres ontbrak" in ubl.problem(imported)


def test_another_currency_has_none():
    _settings()
    invoice = _issued(_line(), currency="USD")
    assert "alleen bij facturen in euro" in ubl.problem(invoice)


def test_a_credit_note_says_credit_note():
    _settings(vat_number="")
    invoice = _issued(_line())
    credit_note = issue(
        create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    )
    assert "deze creditnota" in ubl.problem(credit_note)


def test_the_file_is_named_after_the_number():
    _settings()
    invoice = _issued(_line())
    assert ubl.filename(invoice) == f"{invoice.number}.xml"


@settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(
    st.lists(
        st.tuples(
            st.one_of(st.none(), st.decimals(min_value=Decimal("0.25"), max_value=40, places=2)),
            st.integers(min_value=-50_000, max_value=250_000),
            st.sampled_from([0, 900, 2100]),
        ),
        min_size=1,
        max_size=6,
    ),
    st.booleans(),
)
def test_any_invoice_with_vat_passes_the_official_validation(validation, lines, include_vat):
    _settings()
    invoice = _issued(
        *(_line(price, rate, quantity=quantity) for quantity, price, rate in lines),
        prices_include_vat=include_vat,
    )
    assert validation(ubl.render_ubl(invoice, pdf=PDF)) == []


def test_the_name_on_the_account_stays_out(validation):
    """The Dutch validation advises against it (BR-NL-30; SPEC.md M61)."""
    _settings(account_name="J. de Vries")
    content = ubl.render_ubl(_issued(_line()), pdf=PDF)
    assert b"J. de Vries" not in content
    assert validation(content) == []
