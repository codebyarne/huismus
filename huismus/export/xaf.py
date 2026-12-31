# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The auditfile of one year (issue #123, SPEC.md M26): XAF 4.0, the format
in which the Belastingdienst publishes the Auditfile Financieel. What it
holds, the accounts and their RGS codes, with sources: docs/auditfile.md.

The accounts and the bookings are the ledger's (huismus/ledger, issue
#397): this module only writes them out, so the auditfile and the profit
and loss statement always agree.

Master data (the business, the customers as relations) is as it is now,
like klanten.csv; a booking names the customer of the document's snapshot.
A 3b row counts on the invoice date here; the VAT return counts it on the
delivery date when there is one, so such a row can fall in another year.

Every amount is written positive with its side, D or C, as the format asks.
"""

from collections import defaultdict
from datetime import date, timedelta

from django.utils.translation import gettext_lazy

from huismus.business.models import OpeningBalance, Settings
from huismus.contacts.models import Contact
from huismus.core.updates import current_version
from huismus.ledger.accounts import (
    ASSET_ACCOUNTS,
    BANK_SUSPENSE,
    CREDITORS,
    DEBTORS,
    EQUITY,
    INPUT_VAT,
    OPENING_SUSPENSE,
    VAT_TO_PAY,
    bank_accounts,
    chart,
)
from huismus.ledger.booking import BANK_JOURNAL, GENERAL, PURCHASES, SALES, Line, Transaction
from huismus.ledger.journal import (
    OPENING,
    balances,
    balances_at_start,
    journal,
    opening_debtors,
    year_journal,
)

# As in the XSD and the test file of the Belastingdienst (docs/auditfile.md).
NAMESPACE = (
    "http://www.odb.belastingdienst.nl/Belastingdienst/BCPP/1.1/structures/XmlauditfileXAF_4.0"
)
RGS_VERSION = "3.8"

# What a VAT code says on a booking line: the boxes of the VAT return, and
# 5b for the input VAT.
VAT_CODES = {
    "1a": gettext_lazy("Hoog tarief"),
    "1b": gettext_lazy("Laag tarief"),
    "1e": gettext_lazy("0% of niet bij jou belast"),
    "3b": gettext_lazy("Btw verlegd, klant in een ander EU-land"),
    "2a": gettext_lazy("Btw verlegd naar jou"),
    "4a": gettext_lazy("Btw verlegd, uit landen buiten de EU"),
    "4b": gettext_lazy("Btw verlegd, uit landen binnen de EU"),
    "5b": gettext_lazy("Voorbelasting"),
}


JOURNALS = [
    (SALES, gettext_lazy("Verkoop"), "S"),
    (BANK_JOURNAL, gettext_lazy("Bank"), "B"),
    (PURCHASES, gettext_lazy("Inkoop"), "P"),
    # Depreciation of investments (#124); "M" is a general journal.
    (GENERAL, gettext_lazy("Memoriaal"), "M"),
]


def _relation_ids(contacts) -> dict[int, str]:
    """A customer's number as its relation id where it has one no other
    customer shares, else one made from its id in Huismus."""
    numbers = defaultdict(int)
    for number in Contact.objects.exclude(customer_number="").values_list(
        "customer_number", flat=True
    ):
        numbers[number] += 1
    return {
        contact.pk: (
            contact.customer_number
            if contact.customer_number
            and numbers[contact.customer_number] == 1
            and len(contact.customer_number) <= 35
            else f"huismus-{contact.pk}"
        )
        for contact in contacts
    }


def _amount(cents: int) -> str:
    whole, part = divmod(abs(cents), 100)
    return f"{whole}.{part:02d}"


def _side(cents: int) -> str:
    return "D" if cents >= 0 else "C"


def _add(parent, tag: str, text=None):
    from lxml import etree

    element = etree.SubElement(parent, f"{{{NAMESPACE}}}{tag}")
    if text is not None:
        element.text = str(text)
    return element


def _country(code: str) -> str:
    code = (code or "").strip().upper()
    return code if len(code) == 2 and code.isalpha() else ""


def _address(parent, line1: str, postal_code: str, city: str, country: str) -> None:
    """One address line, not a street and a number apart: the street goes
    in streetname and the number is "NA" (docs/auditfile.md, section 2)."""
    if not (line1 or postal_code or city):
        return
    address = _add(parent, "streetAddress")
    if line1:
        _add(address, "streetname", line1[:100])
        _add(address, "number", "NA")
    if city:
        _add(address, "city", city[:50])
    if postal_code:
        _add(address, "postalCode", postal_code[:10])
    if _country(country):
        _add(address, "country", _country(country))


def auditfile(year: int) -> bytes:
    """The auditfile of `year`, as UTF-8 XML."""
    settings = Settings.load()
    first_day, last_day = date(year, 1, 1), date(year, 12, 31)

    accounts = chart()
    # Begins on 1 January itself: then it is the opening balance below, not
    # a booking of the year too.
    transactions = [
        transaction
        for transaction in year_journal(year)
        if not (transaction.reference == OPENING and transaction.day == first_day)
    ]

    opening = opening_debtors(first_day)
    closing = defaultdict(int, opening)
    for transaction in transactions:
        for line in transaction.lines:
            if line.account == DEBTORS:
                closing[line.contact_id] += line.cents
    contacts = Contact.objects.filter(pk__in=[pk for pk in closing if pk is not None]).order_by(
        "pk"
    )
    relation = _relation_ids(contacts)

    # Imported here: the app for iPhone and iPad has no lxml (core/abilities.py).
    from lxml import etree

    root = etree.Element(f"{{{NAMESPACE}}}auditfile", nsmap={None: NAMESPACE})
    header = _add(root, "header")
    _add(header, "fiscalYear", year)
    _add(header, "startDate", first_day.isoformat())
    _add(header, "endDate", last_day.isoformat())
    _add(header, "curCode", settings.currency or "EUR")
    _add(header, "dateCreated", date.today().isoformat())
    _add(header, "softwareDesc", "Huismus")
    _add(header, "softwareVersion", current_version()[:20])
    _add(header, "RGSVersion", RGS_VERSION)

    company = _add(root, "company")
    if settings.kvk_number:
        _add(company, "Commercenr", settings.kvk_number)
    _add(company, "companyName", settings.business_name[:255])
    _add(company, "taxRegistrationCountry", _country(settings.country) or "NL")
    _add(company, "taxRegIdent", settings.vat_number[:30])
    _address(company, settings.address_line1, settings.postal_code, settings.city, settings.country)

    if contacts:
        relations = _add(company, "customersSuppliers")
        for contact in contacts:
            element = _add(relations, "customerSupplier")
            _add(element, "custSupID", relation[contact.pk])
            _add(element, "custSupName", contact.display_name[:50])
            if contact.email:
                _add(element, "eMail", contact.email)
            if contact.kvk_number:
                _add(element, "commerceNr", contact.kvk_number[:100])
            if _country(contact.country):
                _add(element, "taxRegistrationCountry", _country(contact.country))
            if contact.vat_number:
                _add(element, "taxRegIdent", contact.vat_number[:30])
            _add(element, "custSupTp", "C")
            _add(element, "opBalDesc", _amount(opening.get(contact.pk, 0)))
            _add(element, "opBalTp", _side(opening.get(contact.pk, 0)))
            _add(element, "clBalDesc", _amount(closing[contact.pk]))
            _add(element, "clBalTp", _side(closing[contact.pk]))
            _address(
                element, contact.address_line1, contact.postal_code, contact.city, contact.country
            )

    ledger = _add(company, "generalLedger")
    for account in accounts:
        element = _add(ledger, "ledgerAccount")
        _add(element, "accID", account.number)
        _add(element, "accDesc", account.name)
        _add(element, "accTp", "B" if account.balance_sheet else "P")
        _add(element, "RGScode", account.rgs)

    codes = _add(company, "vatCodes")
    for code, description in VAT_CODES.items():
        element = _add(codes, "vatCode")
        _add(element, "vatID", code)
        _add(element, "vatDesc", str(description))
        if code in VAT_TO_PAY:
            _add(element, "vatToPayAccID", VAT_TO_PAY[code])
        if code in ("2a", "4a", "4b", "5b"):
            _add(element, "vatToClaimAccID", INPUT_VAT)

    periods = _add(company, "periods")
    for month in range(1, 13):
        following = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        period = _add(periods, "period")
        _add(period, "periodNumber", month)
        _add(period, "startDatePeriod", date(year, month, 1).isoformat())
        _add(period, "endDatePeriod", date.fromordinal(following.toordinal() - 1).isoformat())

    opening_lines = _opening_lines(first_day, sum(opening.values()))
    balance = _add(company, "openingBalance")
    _add(balance, "linesCount", len(opening_lines))
    _add(balance, "totalDebit", _amount(sum(c for _a, c in opening_lines if c > 0)))
    _add(balance, "totalCredit", _amount(sum(c for _a, c in opening_lines if c < 0)))
    for number, (account, cents) in enumerate(opening_lines, 1):
        line = _add(balance, "obLine")
        _add(line, "nr", number)
        _add(line, "accID", account)
        _add(line, "amnt", _amount(cents))
        _add(line, "amntTp", _side(cents))

    lines = [line for transaction in transactions for line in transaction.lines]
    booked = _add(company, "transactions")
    _add(booked, "linesCount", len(lines))
    _add(booked, "totalDebit", _amount(sum(line.cents for line in lines if line.cents > 0)))
    _add(booked, "totalCredit", _amount(sum(line.cents for line in lines if line.cents < 0)))
    for journal_id, name, kind in JOURNALS:
        journal = _add(booked, "journal")
        _add(journal, "jrnID", journal_id)
        _add(journal, "desc", str(name))
        _add(journal, "jrnTp", kind)
        # A booking whose amounts are all 0 (an invoice of € 0) is left out.
        # Within a journal the numbers follow date, then document number.
        in_journal = [t for t in transactions if t.journal == journal_id and t.lines]
        for number, transaction in enumerate(in_journal, 1):
            element = _add(journal, "transaction")
            _add(element, "nr", number)
            _add(element, "desc", transaction.description)
            _add(element, "periodNumber", transaction.day.month)
            _add(element, "trDt", transaction.day.isoformat())
            for line_number, line in enumerate(transaction.lines, 1):
                _write_line(element, line_number, line, transaction, relation)

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def _opening_lines(first_day: date, owed: int) -> list[tuple[str, int]]:
    """The opening balance: what customers owed, what was still to pay to
    suppliers (#398), investments (#124), and the bank of each IBAN and the bank lines still to
    process as they were at the end of the year before (#397, part 3),
    against "Beginbalans, nog in te delen"."""
    begun = OpeningBalance.current()
    if begun is not None and begun.starts_on.year <= first_day.year:
        # The balance sheet has begun, or begins this year (#110): all of it,
        # with the equity. The booking of the opening balance later this year
        # counts from every account as it was.
        at_start = balances_at_start(first_day)
        equity = -sum(at_start.values())
        return sorted(at_start.items()) + ([(EQUITY, equity)] if equity else [])
    before = balances(journal(date.min, first_day - timedelta(days=1)))
    carried = [(DEBTORS, owed)]
    carried += [
        (account.number, before.get(account.number, 0)) for account in bank_accounts().values()
    ]
    carried.append((BANK_SUSPENSE, before.get(BANK_SUSPENSE, 0)))
    # What was still to pay to suppliers (#398): its payment this year
    # books against it.
    carried.append((CREDITORS, before.get(CREDITORS, 0)))
    # Investments (#124): what they cost and what was written off, as they
    # ended the year before.
    for accounts in ASSET_ACCOUNTS.values():
        carried.append((accounts.cost, before.get(accounts.cost, 0)))
        carried.append((accounts.written_off, before.get(accounts.written_off, 0)))
    lines = [(account, cents) for account, cents in carried if cents]
    total = sum(cents for _account, cents in lines)
    return lines + [(OPENING_SUSPENSE, -total)] if lines else []


def _write_line(parent, number: int, line: Line, transaction: Transaction, relation) -> None:
    element = _add(parent, "trLine")
    _add(element, "nr", number)
    _add(element, "accID", line.account)
    _add(element, "docRef", transaction.reference[:255])
    _add(element, "effDate", transaction.day.isoformat())
    if line.description:
        _add(element, "desc", line.description)
    _add(element, "amnt", _amount(line.cents))
    _add(element, "amntTp", _side(line.cents))
    if line.contact_id in relation:
        _add(element, "custSupID", relation[line.contact_id])
    if transaction.invoice:
        _add(element, "invRef", transaction.invoice[:255])
    if line.vat:
        vat = _add(element, "vat")
        _add(vat, "vatID", line.vat.code)
        _add(vat, "vatPerc", line.vat.percent)
        _add(vat, "vatAmnt", _amount(line.vat.cents))
        _add(vat, "vatAmntTp", _side(line.vat.cents))
