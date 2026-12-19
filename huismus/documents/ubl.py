# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The e-invoice of an issued invoice or credit note (issue #169, SPEC.md
M39): the same document as UBL 2.1 in the Dutch standard SI-UBL 2.0
(NLCIUS on EN 16931), a file a customer's bookkeeping package reads by
itself. Made here, never sent anywhere: it goes with the PDF in the mail
and is a download on the document's page. Sources and the rules it follows:
docs/invoice-requirements.md, "E-factuur (UBL)".

Like the PDF it is made from the document's own fields and snapshots only
(invariant 5), with the amounts of the one totals function (invariant 3):
the stored totals and vat_rows(), and net_line_totals_cents() for the
lines. When the snapshots lack what the standard asks, or the totals don't
follow from the lines, there is no e-invoice: problem() says why, in a
sentence for the user. Huismus never makes a file the customer's package
would refuse (tests/documents/test_ubl.py checks every case against the
official validation).
"""

import base64
from decimal import Decimal

from django.utils.translation import gettext as _

from huismus.core.countries import EU_COUNTRIES

from .totals import net_line_totals_cents, vat_rows

CUSTOMIZATION_ID = "urn:cen.eu:en16931:2017#compliant#urn:fdc:nen.nl:nlcius:v1.0"
PROFILE_ID = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
ROOTS = {
    "invoice": ("Invoice", "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"),
    "credit_note": ("CreditNote", "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"),
}
# Legal registration with the KvK (BR-NL-1, BR-NL-10).
KVK_SCHEME = "0106"
# SEPA credit transfer (BR-NL-12).
SEPA_TRANSFER = "58"
# Units as UN/ECE Recommendation 20 codes; any other unit is "one" (C62).
UNIT_CODES = {
    "uur": "HUR",
    "uren": "HUR",
    "u": "HUR",
    "hour": "HUR",
    "hours": "HUR",
    "dag": "DAY",
    "dagen": "DAY",
    "day": "DAY",
    "days": "DAY",
    "week": "WEE",
    "weken": "WEE",
    "weeks": "WEE",
    "maand": "MON",
    "maanden": "MON",
    "month": "MON",
    "months": "MON",
    "km": "KMT",
}
# The reason when the snapshot has no text of its own (an import): the
# words of BR-AE-10, BR-IC-10 and BR-E-10.
DEFAULT_REASONS = {"AE": "Reverse charge", "K": "Intra-community supply", "E": "Exempt from VAT"}


class Element:
    """One element of the e-invoice: a tag with its prefix ("cbc:ID"), its
    attributes in the order given, and text or children. Written by
    to_bytes() with the standard library only, so the app for iPhone and
    iPad (no lxml) makes the same file as Docker and the desktop apps
    (issue #74, step 6f; tests/documents/test_ubl_bytes.py compares it with
    lxml byte for byte)."""

    __slots__ = ("attrib", "children", "tag", "text")

    def __init__(self, tag: str, *content, **attrib):
        self.tag = tag
        self.attrib = attrib
        self.text: str | None = None
        self.children: list[Element] = []
        for part in content:
            if isinstance(part, str):
                self.text = (self.text or "") + part
            else:
                self.children.append(part)


class _Maker:
    """cbc.ID("1") is Element("cbc:ID", "1"), as lxml's ElementMaker."""

    def __init__(self, prefix: str):
        self._prefix = prefix

    def __getattr__(self, tag: str):
        def make(*content, **attrib):
            return Element(f"{self._prefix}:{tag}", *content, **attrib)

        return make


cac = _Maker("cac")
cbc = _Maker("cbc")

# What XML 1.0 can't hold at all; lxml refuses it the same way.
_NOT_IN_XML = {*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0xFFFE, 0xFFFF}


def _escaped(value: str, *, attribute: bool) -> str:
    if any(ord(c) in _NOT_IN_XML or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ValueError("All strings must be XML compatible")
    value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    value = value.replace("\r", "&#13;")
    if attribute:
        value = value.replace('"', "&quot;").replace("\n", "&#10;").replace("\t", "&#9;")
    return value


def _write(element: Element, depth: int, out: list[str]) -> None:
    """Two spaces per level, a leaf on one line: as lxml's pretty_print."""
    pad = "  " * depth
    attributes = "".join(
        f' {name}="{_escaped(value, attribute=True)}"' for name, value in element.attrib.items()
    )
    if element.children:
        out.append(f"{pad}<{element.tag}{attributes}>\n")
        for child in element.children:
            _write(child, depth + 1, out)
        out.append(f"{pad}</{element.tag}>\n")
    elif element.text is None:
        out.append(f"{pad}<{element.tag}{attributes}/>\n")
    else:
        text = _escaped(element.text, attribute=False)
        out.append(f"{pad}<{element.tag}{attributes}>{text}</{element.tag}>\n")


def to_bytes(root: Element) -> bytes:
    out = ["<?xml version='1.0' encoding='UTF-8'?>\n"]
    _write(root, 0, out)
    return "".join(out).encode("utf-8")


class NoEInvoice(Exception):
    """render_ubl() of a document problem() names a reason for."""


def applies(document) -> bool:
    """Whether the document is one that has an e-invoice: an issued invoice
    or credit note. Whether it can be made: problem()."""
    return document.kind in ROOTS and document.status == "issued"


def filename(document) -> str:
    return f"{document.number}.xml"


def _customer_name(document) -> str:
    customer = document.contact_snapshot or {}
    return customer.get("company_name") or customer.get("display_name", "")


def _country(snapshot) -> str:
    return ((snapshot or {}).get("country") or "").strip().upper()


def problem(document) -> str | None:
    """Why the document has no e-invoice, in a sentence for the user, or
    None when it has one. Everything is as it was when it was issued
    (the snapshots), so the sentences say what to fill in for the next one.
    Each case is a rule of the official validation that would refuse the
    file (docs/invoice-requirements.md, "E-factuur (UBL)")."""
    business = document.business_snapshot or {}
    customer = document.contact_snapshot or {}
    country = _country(customer)
    # "factuur" or "creditnota", in the language of the page.
    values = {"klant": _customer_name(document), "soort": document.get_kind_display()}
    if document.currency != "EUR":
        return _(
            "Geen e-factuur: Huismus maakt die alleen bij facturen in euro. Stuur je klant de pdf."
        )
    rows = _vat_rows(document)
    if rows is None:
        return (
            _(
                "Geen e-factuur: de bedragen van deze %(soort)s komen uit je vorige pakket "
                "en volgen niet precies uit de regels. Stuur je klant de pdf."
            )
            % values
        )
    # BR-NL-1 and BR-NL-3.
    if not all(
        business.get(field) for field in ("kvk_number", "address_line1", "postal_code", "city")
    ):
        return (
            _(
                "Geen e-factuur: je KvK-nummer of adres ontbrak in de gegevens van deze "
                "%(soort)s. Stuur je klant de pdf."
            )
            % values
        )
    # BR-S-02, BR-Z-02, BR-E-02, BR-AE-02 and BR-IC-02: every category asks it.
    if not business.get("vat_number"):
        return (
            _(
                "Geen e-factuur: je btw-nummer ontbrak toen je deze %(soort)s uitgaf. Vul het in "
                "bij Instellingen › Bedrijf, dan krijgen je volgende facturen er een."
            )
            % values
        )
    # BR-11 (a country) and BR-NL-4 (a full address in the Netherlands).
    address = all(customer.get(field) for field in ("address_line1", "postal_code", "city"))
    if not country or (country == "NL" and not address):
        return (
            _(
                "Geen e-factuur: het adres of het land van %(klant)s ontbrak toen je deze "
                "%(soort)s uitgaf. Vul het aan bij de klant, dan krijgen je volgende facturen "
                "er een."
            )
            % values
        )
    if any(row.reverse_charge for row in rows):
        # No category we can choose with a source (the VAT return leaves it
        # out too, ledger.vat_boxes.sales_box).
        if country not in EU_COUNTRIES:
            return _(
                "Geen e-factuur: bij btw verlegd naar een klant buiten de EU maakt Huismus er "
                "geen. Stuur je klant de pdf."
            )
        # BR-AE-02 (VAT or KvK number) and BR-IC-02 (VAT number).
        has_number = customer.get("vat_number") or (country == "NL" and customer.get("kvk_number"))
        if not has_number:
            return (
                _(
                    "Geen e-factuur: bij btw verlegd hoort het btw-nummer of KvK-nummer van "
                    "%(klant)s, en dat ontbrak toen je deze %(soort)s uitgaf. Vul het aan bij de "
                    "klant, dan krijgen je volgende facturen er een."
                )
                % values
            )
        # BR-IC-11.
        if country != "NL" and document.delivery_date is None:
            return _(
                "Geen e-factuur: bij een klant in een ander EU-land hoort een leverdatum op de "
                "factuur. Vul die bij je volgende factuur in."
            )
    return None


def _vat_rows(document):
    return vat_rows(
        document.lines.all(),
        subtotal_cents=document.subtotal_cents,
        tax_cents=document.tax_cents,
        prices_include_vat=document.prices_include_vat,
    )


def _category(document, rate_bp: int, reverse_charge: bool, vat_exempt: bool) -> str:
    """The VAT category of EN 16931 (docs/invoice-requirements.md)."""
    if vat_exempt:
        # Exempt work next to work with VAT (SPEC.md M52): exempt, with
        # the user's own text as the reason.
        return "E"
    if reverse_charge:
        return "AE" if _country(document.contact_snapshot) == "NL" else "K"
    if rate_bp:
        return "S"
    # Under the KOR, or without VAT for another reason, the text under the
    # document says why: exempt. Otherwise 0% with VAT: zero rated.
    return "E" if document.kor_text_snapshot else "Z"


def _reason(document, category: str) -> str:
    if category in ("AE", "K"):
        return document.reverse_charge_text_snapshot or DEFAULT_REASONS[category]
    if category == "E":
        # A document under the KOR has no exempt lines (issuing refuses
        # them), so at most one of the two texts is there.
        return (
            document.kor_text_snapshot or document.exempt_text_snapshot or DEFAULT_REASONS[category]
        )
    return ""


def _amount(tag, cents: int):
    sign = "-" if cents < 0 else ""
    return tag(f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}", currencyID="EUR")


def _percent(rate_bp: int) -> str:
    return format((Decimal(rate_bp) / 100).normalize(), "f")


def _quantity(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _tax_category(tag, document, category: str, rate_bp: int, *, with_reason: bool):
    children = [cbc.ID(category), cbc.Percent(_percent(rate_bp))]
    if with_reason and (reason := _reason(document, category)):
        children.append(cbc.TaxExemptionReason(reason))
    children.append(cac.TaxScheme(cbc.ID("VAT")))
    return tag(*children)


def _address(snapshot):
    children = []
    for tag, field in (
        (cbc.StreetName, "address_line1"),
        (cbc.AdditionalStreetName, "address_line2"),
        (cbc.CityName, "city"),
        (cbc.PostalZone, "postal_code"),
    ):
        if value := (snapshot.get(field) or "").strip():
            children.append(tag(value))
    children.append(cac.Country(cbc.IdentificationCode(_country(snapshot))))
    return cac.PostalAddress(*children)


def _party(snapshot, name: str, *, kvk: str):
    children = [cac.PartyName(cbc.Name(name)), _address(snapshot)]
    if vat_number := (snapshot.get("vat_number") or "").replace(" ", ""):
        children.append(cac.PartyTaxScheme(cbc.CompanyID(vat_number), cac.TaxScheme(cbc.ID("VAT"))))
    legal = [cbc.RegistrationName(name)]
    if kvk:
        legal.append(cbc.CompanyID(kvk, schemeID=KVK_SCHEME))
    children.append(cac.PartyLegalEntity(*legal))
    contact = []
    if phone := snapshot.get("phone"):
        contact.append(cbc.Telephone(phone))
    if email := snapshot.get("email"):
        contact.append(cbc.ElectronicMail(email))
    if contact:
        children.append(cac.Contact(*contact))
    return cac.Party(*children)


def _line(document, root: str, line, net_cents: int):
    """One line. A negative amount (a discount) has a negative quantity:
    the price may not be negative (BR-27). With prices including VAT the
    price is the line without VAT per its quantity (BaseQuantity), so no
    amount is computed here."""
    # An example with prices including VAT: 3 × € 10,00 at 21% is € 24,79
    # without VAT (net_line_totals_cents), written as a price of € 24,79
    # per 3 (BaseQuantity 3), so the package reads 3 × 24,79 / 3. A
    # quantity of 0 or 1 needs no BaseQuantity: the price is the line.
    quantity = Decimal(1) if line.quantity is None else Decimal(line.quantity)
    sign = -1 if net_cents < 0 else 1
    shown = abs(quantity) * sign
    category = _category(document, line.tax_rate_bp, line.reverse_charge, line.vat_exempt)
    quantity_tag = cbc.InvoicedQuantity if root == "Invoice" else cbc.CreditedQuantity
    line_tag = cac.InvoiceLine if root == "Invoice" else cac.CreditNoteLine
    unit = UNIT_CODES.get((line.unit or "").strip().lower(), "C62")
    description = line.description.strip()
    item = []
    if "\n" in description:
        item.append(cbc.Description(description))
    item.append(cbc.Name(description.splitlines()[0] if description else "-"))
    item.append(
        _tax_category(
            cac.ClassifiedTaxCategory, document, category, line.tax_rate_bp, with_reason=False
        )
    )
    if document.prices_include_vat and abs(quantity) not in (0, 1):
        price = cac.Price(
            _amount(cbc.PriceAmount, abs(net_cents)),
            cbc.BaseQuantity(_quantity(abs(quantity)), unitCode=unit),
        )
    elif document.prices_include_vat:
        price = cac.Price(_amount(cbc.PriceAmount, abs(net_cents)))
    else:
        price = cac.Price(_amount(cbc.PriceAmount, abs(line.unit_price_cents)))
    return line_tag(
        cbc.ID(str(line.position + 1)),
        quantity_tag(_quantity(shown), unitCode=unit),
        _amount(cbc.LineExtensionAmount, net_cents),
        cac.Item(*item),
        price,
    )


def render_ubl(document, *, pdf: tuple[str, bytes]) -> bytes:
    """The e-invoice as UTF-8 XML. `pdf`: the name and bytes of the PDF
    that goes with it (mailing.attachment()), put inside so the customer's
    package shows the document as it looks. Raises NoEInvoice when
    problem() names a reason."""
    if not applies(document):
        raise NoEInvoice("")
    if (reason := problem(document)) is not None:
        raise NoEInvoice(reason)
    root, namespace = ROOTS[document.kind]
    business = document.business_snapshot
    customer = document.contact_snapshot
    lines = list(document.lines.all())
    rows = _vat_rows(document)
    nets = net_line_totals_cents(lines, prices_include_vat=document.prices_include_vat)

    children = [
        cbc.UBLVersionID("2.1"),
        cbc.CustomizationID(CUSTOMIZATION_ID),
        cbc.ProfileID(PROFILE_ID),
        cbc.ID(document.number),
        cbc.IssueDate(document.issue_date.isoformat()),
    ]
    if root == "Invoice":
        if document.due_date:
            children.append(cbc.DueDate(document.due_date.isoformat()))
        children.append(cbc.InvoiceTypeCode("380"))
    else:
        children.append(cbc.CreditNoteTypeCode("381"))
    children += [
        cbc.DocumentCurrencyCode("EUR"),
        cbc.BuyerReference(document.reference or _customer_name(document)),
    ]
    if root == "CreditNote" and document.related_document_id:
        children.append(
            cac.BillingReference(
                cac.InvoiceDocumentReference(cbc.ID(document.related_document.number))
            )
        )
    pdf_name, pdf_bytes = pdf
    children.append(
        cac.AdditionalDocumentReference(
            cbc.ID(pdf_name),
            cac.Attachment(
                cbc.EmbeddedDocumentBinaryObject(
                    base64.b64encode(pdf_bytes).decode("ascii"),
                    mimeCode="application/pdf",
                    filename=pdf_name,
                )
            ),
        )
    )
    customer_kvk = customer.get("kvk_number", "") if _country(customer) == "NL" else ""
    children += [
        cac.AccountingSupplierParty(
            _party(business, business.get("business_name", ""), kvk=business["kvk_number"])
        ),
        cac.AccountingCustomerParty(_party(customer, _customer_name(document), kvk=customer_kvk)),
    ]
    if document.delivery_date:
        # Delivered in the customer's country, as the VAT return counts it
        # (3b, ledger.vat_boxes.sales_box); asked for "K" (BR-IC-12).
        children.append(
            cac.Delivery(
                cbc.ActualDeliveryDate(document.delivery_date.isoformat()),
                cac.DeliveryLocation(
                    cac.Address(cac.Country(cbc.IdentificationCode(_country(customer))))
                ),
            )
        )
    if root == "Invoice" and business.get("iban"):
        account = [cbc.ID(business["iban"].replace(" ", ""))]
        if business.get("bic"):
            account.append(cac.FinancialInstitutionBranch(cbc.ID(business["bic"])))
        children.append(
            cac.PaymentMeans(
                cbc.PaymentMeansCode(SEPA_TRANSFER),
                cbc.PaymentID(document.number),
                cac.PayeeFinancialAccount(*account),
            )
        )
    subtotals = [
        cac.TaxSubtotal(
            _amount(cbc.TaxableAmount, row.revenue_cents),
            _amount(cbc.TaxAmount, row.tax_cents),
            _tax_category(
                cac.TaxCategory,
                document,
                _category(document, row.rate_bp, row.reverse_charge, row.vat_exempt),
                row.rate_bp,
                with_reason=True,
            ),
        )
        for row in rows
    ]
    children += [
        cac.TaxTotal(_amount(cbc.TaxAmount, document.tax_cents), *subtotals),
        cac.LegalMonetaryTotal(
            _amount(cbc.LineExtensionAmount, document.subtotal_cents),
            _amount(cbc.TaxExclusiveAmount, document.subtotal_cents),
            _amount(cbc.TaxInclusiveAmount, document.total_cents),
            _amount(cbc.PayableAmount, document.total_cents),
        ),
    ]
    children += [_line(document, root, line, net) for line, net in zip(lines, nets, strict=True)]
    tree = Element(root, *children, xmlns=namespace, **{"xmlns:cac": CAC, "xmlns:cbc": CBC})
    return to_bytes(tree)
