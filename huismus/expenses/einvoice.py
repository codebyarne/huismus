# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A supplier's e-invoice (UBL 2.1, as SI-UBL 2.0 and Peppol BIS write
it), read into what an expense needs (issue #378; SPEC.md M42).

What Huismus takes, all of it stated in the file, nothing computed but
sums to check:

- the date, the supplier's name and the invoice number;
- one group per VAT rate, from the invoice's VAT breakdown (TaxSubtotal):
  gross = the taxable amount plus its VAT, the VAT as charged. That is to
  the cent what the supplier charged; per invoice line Huismus would have
  to compute the VAT, and that doesn't always add up to the VAT total;
- the PDFs inside the file (only real PDF bytes; their names in the XML
  are not used). Exactly one is the receipt; with more, Huismus doesn't
  guess which is the invoice (product-owner, 2026-12-01).

Reverse charge (AE, K) gets its rate but no VAT amount: the e-invoice says
0, and in Huismus the VAT of such a line is the VAT the user declares
(besluit 2026-11-06). The user fills it in while checking.

Huismus never guesses (CLAUDE.md rule 6): anything it can't read to the
cent raises NotFilled, and the file becomes an ordinary receipt the user
fills in. That is: not an Invoice, a credit note (not in this step), a
currency other than the euro, a VAT category or rate it doesn't know, a
fraction of a cent, or groups that don't add up to the VAT total and the
total. Parsing goes through defusedxml (no entities, no XML bombs), as the
Moneybird import's UBL does (huismus/imports/ubl.py).
"""

import base64
import binascii
import datetime
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath

from huismus.imports.ubl import UblReadError, child, children, parse_root, text
from huismus.reports.vat_return import EU_COUNTRIES

from .models import VatRate

# What an expense's own fields hold (Expense.supplier, the forms).
TEXT_MAX = 200

# Invoice type codes that are an invoice (UNCL1001): commercial, corrected,
# self-billed, prepayment. A credit note (381) is not in this step.
INVOICE_TYPES = {"380", "383", "384", "386", "389", "751"}


class NotFilled(Exception):
    """Not an e-invoice Huismus can fill an expense from to the cent."""


@dataclass(frozen=True)
class Group:
    """The part of the invoice at one VAT rate: one expense line."""

    rate: str  # a VatRate value
    amount_cents: int  # gross: taxable amount plus VAT
    vat_cents: int  # as charged; 0 for reverse charge
    description: str  # the names of the invoice lines at this rate


@dataclass(frozen=True)
class Item:
    """An invoice line, for the readable view of a file without a PDF."""

    name: str
    quantity: str
    net_cents: int
    rate: str


@dataclass(frozen=True)
class SupplierInvoice:
    number: str
    issue_date: datetime.date
    supplier: str
    total_cents: int
    vat_cents: int
    groups: list[Group]
    lines: list[Item]
    pdfs: list[bytes]  # the PDFs inside, in their order


REVERSE_CHARGE = (VatRate.REVERSE_NL, VatRate.REVERSE_EU, VatRate.REVERSE_NON_EU)
# The rates at which the supplier charged no VAT: their VAT amount is 0.
NO_VAT = (VatRate.ZERO, *REVERSE_CHARGE)


def is_xml(name: str) -> bool:
    return PurePosixPath(name).suffix.lower() == ".xml"


def _cents(value: str) -> int:
    """ "145.20" as 14520. A fraction of a cent, or no number, is NotFilled:
    never rounded."""
    try:
        amount = Decimal(value)
    except InvalidOperation as error:
        raise NotFilled(value) from error
    if not amount.is_finite():
        raise NotFilled(value)
    # Read from the digits themselves, never through a Decimal context,
    # which would round a long number: past the cents only zeros.
    _sign, digits, exponent = amount.as_tuple()
    if exponent < -2 and any(digits[exponent + 2 :]):
        raise NotFilled(value)
    return int(amount.scaleb(2))


def _amount(element, *path) -> int:
    value = text(element, *path)
    if not value:
        raise NotFilled("/".join(path))
    return _cents(value)


def _rate(category, supplier_country: str) -> str:
    """The VAT rate of an expense line for a UBL tax category (UNCL5305),
    or NotFilled for one Huismus doesn't know. The categories are the ones
    Huismus writes itself (documents/ubl.py, SPEC.md M39, with its sources
    in docs/invoice-requirements.md, "E-factuur (UBL)"): S with its rate;
    Z, E, G and O are each "no VAT charged" (zero rated, exempt, export,
    outside the scope), which the expense's "0% of geen btw" holds without
    telling them apart; AE and K are reverse charge, and which of Huismus's
    three follows from where the supplier is, as the VAT return asks it
    (2a for a supplier in the Netherlands, 4b in the EU, 4a outside;
    docs/belastingregels.md, section 4)."""
    code = text(category, "ID").upper()
    percent = text(category, "Percent") or "0"
    try:
        percent = Decimal(percent)
    except InvalidOperation as error:
        raise NotFilled(percent) from error
    if code == "S" and percent == 21:
        return VatRate.HIGH
    if code == "S" and percent == 9:
        return VatRate.LOW
    if code in ("Z", "E", "G", "O") and percent == 0:
        return VatRate.ZERO
    if code == "AE" and percent == 0:
        if not supplier_country:
            # Where the supplier is decides which reverse charge.
            raise NotFilled("AE without a country")
        if supplier_country == "NL":
            return VatRate.REVERSE_NL
        if supplier_country in EU_COUNTRIES:
            return VatRate.REVERSE_EU
        return VatRate.REVERSE_NON_EU
    if code == "K" and percent == 0:
        return VatRate.REVERSE_EU
    raise NotFilled(f"{code} {percent}")


def _supplier(root) -> tuple[str, str]:
    """The supplier's name (trade name first) and country code."""
    party = child(child(root, "AccountingSupplierParty"), "Party")
    name = text(party, "PartyName", "Name") or text(party, "PartyLegalEntity", "RegistrationName")
    country = text(party, "PostalAddress", "Country", "IdentificationCode").upper()
    return " ".join(name.split())[:TEXT_MAX], country


def _pdfs(root) -> list[bytes]:
    """The embedded PDFs, each checked to be one."""
    found = []
    for reference in children(root, "AdditionalDocumentReference"):
        embedded = child(child(reference, "Attachment"), "EmbeddedDocumentBinaryObject")
        if embedded is None or embedded.get("mimeCode", "").lower() != "application/pdf":
            continue
        try:
            data = base64.b64decode("".join((embedded.text or "").split()), validate=True)
        except (binascii.Error, ValueError):
            continue
        if data.startswith(b"%PDF-"):
            found.append(data)
    return found


def _items(root, country: str) -> list[Item]:
    items = []
    for line in children(root, "InvoiceLine"):
        item = child(line, "Item")
        category = child(item, "ClassifiedTaxCategory")
        items.append(
            Item(
                name=" ".join((text(item, "Name") or text(item, "Description")).split()),
                quantity=text(line, "InvoicedQuantity"),
                net_cents=_amount(line, "LineExtensionAmount"),
                rate=_rate(category, country),
            )
        )
    return items


def _description(names: list[str]) -> str:
    joined = ", ".join(name for name in names if name)
    return joined if len(joined) <= TEXT_MAX else joined[: TEXT_MAX - 1] + "…"


def read(content: bytes) -> SupplierInvoice:
    """The e-invoice in `content`, or NotFilled."""
    try:
        root = parse_root(content)
    except UblReadError as error:
        raise NotFilled("xml") from error
    if root.tag.rsplit("}", 1)[-1] != "Invoice":
        raise NotFilled(root.tag)
    if text(root, "InvoiceTypeCode") not in INVOICE_TYPES:
        raise NotFilled(text(root, "InvoiceTypeCode"))
    if text(root, "DocumentCurrencyCode").upper() != "EUR":
        raise NotFilled(text(root, "DocumentCurrencyCode"))
    number = text(root, "ID")[:TEXT_MAX]
    try:
        issue_date = datetime.date.fromisoformat(text(root, "IssueDate"))
    except ValueError as error:
        raise NotFilled("IssueDate") from error
    supplier, country = _supplier(root)
    if not number or not supplier:
        raise NotFilled("ID")

    totals = child(root, "LegalMonetaryTotal")
    rounding = text(totals, "PayableRoundingAmount")
    if rounding and _cents(rounding) != 0:
        raise NotFilled("PayableRoundingAmount")
    # One TaxTotal, in euro: a second one is the VAT in another currency
    # (BT-111), and then which is which would have to be chosen.
    tax_totals = children(root, "TaxTotal")
    if len(tax_totals) != 1:
        raise NotFilled("TaxTotal")
    tax_total = tax_totals[0]
    vat_element = child(tax_total, "TaxAmount")
    if vat_element is None or vat_element.get("currencyID", "EUR").upper() != "EUR":
        raise NotFilled("TaxTotal")
    lines = _items(root, country)
    groups = []
    for subtotal in children(tax_total, "TaxSubtotal"):
        rate = _rate(child(subtotal, "TaxCategory"), country)
        vat = _amount(subtotal, "TaxAmount")
        groups.append(
            Group(
                rate=rate,
                amount_cents=_amount(subtotal, "TaxableAmount") + vat,
                vat_cents=vat,
                description=_description([item.name for item in lines if item.rate == rate]),
            )
        )
    if not groups or len({group.rate for group in groups}) != len(groups):
        raise NotFilled("TaxSubtotal")
    if any(group.rate in NO_VAT and group.vat_cents != 0 for group in groups):
        # 0%, exempt or reverse charge with VAT on it: the file contradicts itself.
        raise NotFilled("TaxAmount at 0%")
    vat_cents = _amount(tax_total, "TaxAmount")
    exclusive_cents = _amount(totals, "TaxExclusiveAmount")
    total_cents = _amount(totals, "TaxInclusiveAmount")
    # The checks, the rules EN 16931 sets for an invoice: every total the
    # file states follows from the parts, so no number has to be chosen.
    if lines and sum(item.net_cents for item in lines) != _amount(totals, "LineExtensionAmount"):
        raise NotFilled("LineExtensionAmount")
    if sum(group.amount_cents - group.vat_cents for group in groups) != exclusive_cents:
        raise NotFilled("TaxExclusiveAmount")
    if sum(group.vat_cents for group in groups) != vat_cents:
        raise NotFilled("TaxAmount")
    if exclusive_cents + vat_cents != total_cents:
        raise NotFilled("TaxInclusiveAmount")
    return SupplierInvoice(
        number=number,
        issue_date=issue_date,
        supplier=supplier,
        total_cents=total_cents,
        vat_cents=vat_cents,
        groups=groups,
        lines=lines,
        pdfs=_pdfs(root),
    )
