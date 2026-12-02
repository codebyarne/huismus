# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A made-up e-invoice (UBL 2.1, as SI-UBL 2.0 and Peppol BIS write it)
from a made-up supplier (#378): for the demo administration
(demo/receipts.py) and the tests of huismus/expenses/einvoice.py. Every
name and number here is fictional, as CLAUDE.md's privacy rules ask."""

import base64

PDF = b"%PDF-1.4\n% fictieve factuur van een leverancier\n%%EOF\n"


def line(name, net, category="S", percent="21", quantity="1"):
    pct = f"<cbc:Percent>{percent}</cbc:Percent>" if percent is not None else ""
    return f"""
  <cac:InvoiceLine>
    <cbc:ID>1</cbc:ID>
    <cbc:InvoicedQuantity unitCode="C62">{quantity}</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount currencyID="EUR">{net}</cbc:LineExtensionAmount>
    <cac:Item>
      <cbc:Name>{name}</cbc:Name>
      <cac:ClassifiedTaxCategory>
        <cbc:ID>{category}</cbc:ID>{pct}
        <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>
      </cac:ClassifiedTaxCategory>
    </cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="EUR">{net}</cbc:PriceAmount></cac:Price>
  </cac:InvoiceLine>"""


def subtotal(taxable, tax, category="S", percent="21"):
    pct = f"<cbc:Percent>{percent}</cbc:Percent>" if percent is not None else ""
    return f"""
    <cac:TaxSubtotal>
      <cbc:TaxableAmount currencyID="EUR">{taxable}</cbc:TaxableAmount>
      <cbc:TaxAmount currencyID="EUR">{tax}</cbc:TaxAmount>
      <cac:TaxCategory>
        <cbc:ID>{category}</cbc:ID>{pct}
        <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>
      </cac:TaxCategory>
    </cac:TaxSubtotal>"""


DEFAULT_LINES = line("Webhosting 2027", "100.00") + line("Domeinnaam", "20.00")
DEFAULT_SUBTOTALS = subtotal("120.00", "25.20")


def invoice(
    *,
    number="F-2026-0815",
    issue_date="2026-11-20",
    supplier="Hosting De Wolk B.V.",
    country="NL",
    currency="EUR",
    root="Invoice",
    type_code="380",
    lines=DEFAULT_LINES,
    subtotals=DEFAULT_SUBTOTALS,
    tax_total="25.20",
    exclusive="120.00",
    inclusive="145.20",
    payable=None,
    rounding=None,
    tax_currency=None,
    pdf=PDF,
) -> bytes:
    namespace = f"urn:oasis:names:specification:ubl:schema:xsd:{root}-2"
    rounding_tag = (
        f'    <cbc:PayableRoundingAmount currencyID="{currency}">{rounding}'
        "</cbc:PayableRoundingAmount>"
        if rounding is not None
        else ""
    )
    type_tag = "InvoiceTypeCode" if root == "Invoice" else "CreditNoteTypeCode"
    attachment = ""
    for one in [] if pdf is None else pdf if isinstance(pdf, list) else [pdf]:
        attachment += f"""
  <cac:AdditionalDocumentReference>
    <cbc:ID>{number}.pdf</cbc:ID>
    <cac:Attachment>
      <cbc:EmbeddedDocumentBinaryObject mimeCode="application/pdf" filename="{number}.pdf">{
            base64.b64encode(one).decode()
        }</cbc:EmbeddedDocumentBinaryObject>
    </cac:Attachment>
  </cac:AdditionalDocumentReference>"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<{root} xmlns="{namespace}"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:fdc:nen.nl:nlcius:v1.0</cbc:CustomizationID>
  <cbc:ID>{number}</cbc:ID>
  <cbc:IssueDate>{issue_date}</cbc:IssueDate>
  <cbc:{type_tag}>{type_code}</cbc:{type_tag}>
  <cbc:DocumentCurrencyCode>{currency}</cbc:DocumentCurrencyCode>{attachment}
  <cac:AccountingSupplierParty>
    <cac:Party>
      <cac:PartyName><cbc:Name>{supplier}</cbc:Name></cac:PartyName>
      <cac:PostalAddress>
        <cbc:CityName>Ergens</cbc:CityName>
        <cac:Country><cbc:IdentificationCode>{country}</cbc:IdentificationCode></cac:Country>
      </cac:PostalAddress>
      <cac:PartyLegalEntity><cbc:RegistrationName>{supplier}</cbc:RegistrationName></cac:PartyLegalEntity>
    </cac:Party>
  </cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty>
    <cac:Party>
      <cac:PartyLegalEntity>
        <cbc:RegistrationName>Studio Voorbeeld</cbc:RegistrationName>
      </cac:PartyLegalEntity>
    </cac:Party>
  </cac:AccountingCustomerParty>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="{tax_currency or currency}">{tax_total}</cbc:TaxAmount>{subtotals}
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="{currency}">{exclusive}</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="{currency}">{exclusive}</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="{currency}">{inclusive}</cbc:TaxInclusiveAmount>
{rounding_tag}
    <cbc:PayableAmount currencyID="{currency}">{payable or inclusive}</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>{lines}
</{root}>
""".encode()
