# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading a supplier's e-invoice (UBL) into what an expense needs
(issue #378; huismus/expenses/einvoice.py). Huismus never guesses: a file
it can't read to the cent is NotFilled, and becomes an ordinary receipt."""

import datetime

import pytest

from huismus.core.demo_einvoice import PDF, invoice, line, subtotal
from huismus.expenses import einvoice
from huismus.expenses.models import VatRate


def test_reads_date_supplier_number_and_total():
    read = einvoice.read(invoice())
    assert read.number == "F-2026-0815"
    assert read.issue_date == datetime.date(2026, 11, 20)
    assert read.supplier == "Hosting De Wolk B.V."
    assert read.total_cents == 14520


def test_one_group_per_vat_rate_exactly_as_the_supplier_charged():
    read = einvoice.read(invoice())
    assert [(g.rate, g.amount_cents, g.vat_cents) for g in read.groups] == [
        (VatRate.HIGH, 14520, 2520)
    ]
    # The names of the invoice lines in that rate.
    assert read.groups[0].description == "Webhosting 2027, Domeinnaam"


def test_two_rates():
    xml = invoice(
        lines=line("Boek", "50.00", percent="9") + line("Licentie", "100.00"),
        subtotals=subtotal("100.00", "21.00") + subtotal("50.00", "4.50", percent="9"),
        tax_total="25.50",
        exclusive="150.00",
        inclusive="175.50",
    )
    read = einvoice.read(xml)
    assert [(g.rate, g.amount_cents, g.vat_cents, g.description) for g in read.groups] == [
        (VatRate.HIGH, 12100, 2100, "Licentie"),
        (VatRate.LOW, 5450, 450, "Boek"),
    ]
    assert sum(g.amount_cents for g in read.groups) == read.total_cents


@pytest.mark.parametrize(
    ("category", "percent", "country", "rate"),
    [
        ("Z", "0", "NL", VatRate.ZERO),
        ("E", "0", "NL", VatRate.ZERO),
        ("O", None, "NL", VatRate.ZERO),
        ("G", "0", "US", VatRate.ZERO),
        ("AE", "0", "NL", VatRate.REVERSE_NL),
        ("AE", "0", "DE", VatRate.REVERSE_EU),
        ("AE", "0", "US", VatRate.REVERSE_NON_EU),
        ("K", "0", "BE", VatRate.REVERSE_EU),
    ],
)
def test_zero_and_reverse_charge(category, percent, country, rate):
    xml = invoice(
        country=country,
        lines=line("Dienst", "100.00", category=category, percent=percent),
        subtotals=subtotal("100.00", "0.00", category=category, percent=percent),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    read = einvoice.read(xml)
    assert [(g.rate, g.amount_cents, g.vat_cents) for g in read.groups] == [(rate, 10000, 0)]


def test_the_embedded_pdf():
    assert einvoice.read(invoice()).pdfs == [PDF]


def test_without_a_pdf():
    assert einvoice.read(invoice(pdf=None)).pdfs == []


def test_an_embedded_file_that_is_no_pdf_is_left_out():
    assert einvoice.read(invoice(pdf=b"<html>geen pdf</html>")).pdfs == []


def test_more_than_one_pdf():
    second = b"%PDF-1.4\n% algemene voorwaarden\n%%EOF\n"
    assert einvoice.read(invoice(pdf=[PDF, second])).pdfs == [PDF, second]


def test_lines_for_the_readable_view():
    read = einvoice.read(invoice())
    assert [(item.name, item.net_cents) for item in read.lines] == [
        ("Webhosting 2027", 10000),
        ("Domeinnaam", 2000),
    ]


@pytest.mark.parametrize(
    "xml",
    [
        b"",
        b"geen xml",
        b"<factuur>iets anders</factuur>",
        # A credit note: not in this step (product-owner, #378).
        invoice(root="CreditNote", type_code="381"),
        invoice(type_code="381"),
        # No type: an invoice must say what it is.
        invoice(type_code=""),
        # Two VAT totals: the second in another currency.
        invoice(
            subtotals=subtotal("120.00", "25.20")
            + '</cac:TaxTotal><cac:TaxTotal><cbc:TaxAmount currencyID="USD">27.00</cbc:TaxAmount>'
        ),
        invoice(currency="USD"),
        # A rate Huismus doesn't know.
        invoice(
            lines=line("Iets", "100.00", percent="13"),
            subtotals=subtotal("100.00", "13.00", percent="13"),
            tax_total="13.00",
            exclusive="100.00",
            inclusive="113.00",
        ),
        invoice(
            lines=line("Iets", "100.00", category="L", percent="7"),
            subtotals=subtotal("100.00", "7.00", category="L", percent="7"),
            tax_total="7.00",
            exclusive="100.00",
            inclusive="107.00",
        ),
        # The VAT per rate doesn't add up to the VAT total.
        invoice(tax_total="25.21", inclusive="145.21"),
        # The groups don't add up to the total.
        invoice(inclusive="150.00"),
        # Fractions of a cent: never rounded.
        invoice(subtotals=subtotal("120.004", "25.20")),
        invoice(issue_date="20-11-2026"),
        invoice(subtotals=""),
        invoice(supplier=""),
        # 0% with VAT on it: the file contradicts itself.
        invoice(
            lines=line("Boek", "100.00", category="Z", percent="0"),
            subtotals=subtotal("100.00", "5.00", category="Z", percent="0"),
            tax_total="5.00",
            exclusive="100.00",
            inclusive="105.00",
        ),
        # Reverse charge with VAT on it.
        invoice(
            country="DE",
            lines=line("Dienst", "100.00", category="AE", percent="0"),
            subtotals=subtotal("100.00", "21.00", category="AE", percent="0"),
            tax_total="21.00",
            exclusive="100.00",
            inclusive="121.00",
        ),
        # The lines don't add up to their total.
        invoice(lines=line("Webhosting 2027", "100.00") + line("Domeinnaam", "25.00")),
        # The total without VAT isn't the breakdown's.
        invoice(exclusive="119.00"),
        # Too many digits for a cent: never rounded by the context.
        invoice(subtotals=subtotal("120.00000000000000000000000000001", "25.20")),
        # Rounded to pay: the expense is the total, so never guessed.
        invoice(rounding="0.01"),
        # The VAT in another currency (BT-111).
        invoice(tax_currency="GBP"),
        # Reverse charge without the supplier's country.
        invoice(
            country="",
            lines=line("Dienst", "100.00", category="AE", percent="0"),
            subtotals=subtotal("100.00", "0.00", category="AE", percent="0"),
            tax_total="0.00",
            exclusive="100.00",
            inclusive="100.00",
        ),
    ],
)
def test_not_filled(xml):
    with pytest.raises(einvoice.NotFilled):
        einvoice.read(xml)


def test_an_xml_bomb_is_not_filled():
    bomb = (
        b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">'
        b'<!ENTITY lol2 "&lol;&lol;&lol;&lol;">]><Invoice>&lol2;</Invoice>'
    )
    with pytest.raises(einvoice.NotFilled):
        einvoice.read(bomb)


def test_an_external_entity_is_not_filled(tmp_path):
    secret = tmp_path / "geheim.txt"
    secret.write_text("geheim")
    xxe = (
        f'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file://{secret}">]>'
        "<Invoice><ID>&e;</ID></Invoice>"
    ).encode()
    with pytest.raises(einvoice.NotFilled):
        einvoice.read(xxe)


def test_no_rounding_is_fine():
    assert einvoice.read(invoice(rounding="0.00")).total_cents == 14520


def test_is_xml_by_name():
    assert einvoice.is_xml("factuur.XML")
    assert not einvoice.is_xml("factuur.pdf")
