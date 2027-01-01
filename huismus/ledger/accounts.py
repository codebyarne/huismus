# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The chart of accounts (issue #397): the accounts Huismus keeps itself,
and an account per expense category. Every account has a code from the
Referentie Grootboekschema (RGS 3.8) and a kind, which follows from that
code. Sources: docs/rgs.md and docs/auditfile.md, section 3."""

from dataclasses import dataclass

from django.db import models
from django.db.models import Min
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.bank.models import BankBalance, BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import Loan
from huismus.expenses.models import AssetKind, ExpenseCategory

from . import rgs as category_codes


class Kind(models.TextChoices):
    FIXED_ASSETS = "fixed_assets", gettext_lazy("Vaste activa")
    CURRENT_ASSETS = "current_assets", gettext_lazy("Vlottende activa")
    EQUITY = "equity", gettext_lazy("Eigen vermogen")
    PROVISIONS = "provisions", gettext_lazy("Voorzieningen")
    LONG_TERM_DEBT = "long_term_debt", gettext_lazy("Langlopende schulden")
    SHORT_TERM_DEBT = "short_term_debt", gettext_lazy("Kortlopende schulden")
    REVENUE = "revenue", gettext_lazy("Omzet")
    COST_OF_SALES = "cost_of_sales", gettext_lazy("Kostprijs van de omzet")
    COSTS = "costs", gettext_lazy("Kosten")
    OTHER = "other", gettext_lazy("Overige baten en lasten")


# The kind of each group of RGS 3.8 (level 2, the first four letters of a
# code), from the sheet MKB-RGS3.8-def (docs/rgs.md, section 2). Only the
# groups Huismus gives a code from: another group has no kind until it is
# in docs/rgs.md first (product-owner agent 2026-11-29). Huismus never
# guesses a kind.
KIND_BY_GROUP = {
    "BIva": Kind.FIXED_ASSETS,  # Immateriële vaste activa
    "BMva": Kind.FIXED_ASSETS,  # Materiële vaste activa
    "BFva": Kind.FIXED_ASSETS,  # Financiële vaste activa
    "BVrd": Kind.CURRENT_ASSETS,  # Voorraden
    "BVor": Kind.CURRENT_ASSETS,  # Vorderingen
    "BLim": Kind.CURRENT_ASSETS,  # Liquide middelen
    "BEiv": Kind.EQUITY,  # Groepsvermogen - Eigen vermogen - Kapitaal
    "BVrz": Kind.PROVISIONS,  # Voorzieningen
    "BLas": Kind.LONG_TERM_DEBT,  # Langlopende schulden
    "BSch": Kind.SHORT_TERM_DEBT,  # Kortlopende schulden
    "WOmz": Kind.REVENUE,  # Netto-omzet
    "WKpr": Kind.COST_OF_SALES,  # Kostprijs van de omzet
    "WAfs": Kind.COSTS,  # Afschrijvingen op immateriële en materiële vaste activa
    "WBed": Kind.COSTS,  # Overige bedrijfskosten
    "WOvb": Kind.OTHER,  # Overige bedrijfsopbrengsten
    "WFbe": Kind.OTHER,  # Financiële baten en lasten
}


def kind_of(rgs: str) -> Kind:
    """The kind of an account with RGS code `rgs`."""
    try:
        return KIND_BY_GROUP[rgs[:4]]
    except KeyError:
        raise ValueError(f"Geen RGS-code: {rgs!r}") from None


@dataclass(frozen=True)
class Account:
    number: str
    name: str
    rgs: str

    @property
    def kind(self) -> Kind:
        return kind_of(self.rgs)

    @property
    def balance_sheet(self) -> bool:
        """On the balance sheet (RGS B), else on the profit and loss (W)."""
        return self.rgs.startswith("B")


DEBTORS = "1100"
BANK = "1200"
OPENING_SUSPENSE = "1290"
# What a bank line was for passes through here (#397, part 3).
BANK_SUSPENSE = "1291"
INPUT_VAT = "1560"
# VAT paid to and received from the Belastingdienst (#110), and what was
# still to pay when the balance sheet begins.
VAT_PAID = "1580"
VAT_ELSEWHERE = "1590"
CREDITORS = "1600"
EQUITY = "0500"
PRIVATE_WITHDRAWALS = "0510"
PRIVATE_DEPOSITS = "0520"
RESULT = "0590"
REVENUE_ELSEWHERE = "8090"
NO_CATEGORY = "4999"
# What is there to sell, and its change over a year in the costs (#110).
STOCK = "0700"
STOCK_CHANGE = "7000"
# The interest on loans (#110); a loan itself has an account of its own.
INTEREST = "4980"
# The cents between a VAT return and its payment (ledger.vat_payments).
VAT_ROUNDING = "4990"


@dataclass(frozen=True)
class AssetAccounts:
    """The accounts of one kind of investment (#124): what it cost, what
    is written off so far, and the depreciation as costs. RGS 3.8, EZ/VOF
    selection (docs/rgs.md, section 7)."""

    cost: str
    written_off: str
    depreciation: str


ASSET_ACCOUNTS = {
    AssetKind.GOODWILL: AssetAccounts("0100", "0109", "4910"),
    AssetKind.MACHINES: AssetAccounts("0200", "0209", "4920"),
    AssetKind.VEHICLES: AssetAccounts("0300", "0309", "4930"),
    AssetKind.INVENTORY: AssetAccounts("0400", "0409", "4940"),
}
DEPRECIATION_ACCOUNTS = {accounts.depreciation for accounts in ASSET_ACCOUNTS.values()}

# The VAT to pay and the revenue per box of the VAT return.
VAT_TO_PAY = {"1a": "1510", "1b": "1520", "2a": "1530", "4a": "1540", "4b": "1550"}
REVENUE = {"1a": "8010", "1b": "8020", "1e": "8050", "3b": "8080"}

BANK_RGS = "BLimBanRba"

# docs/auditfile.md, section 3, and docs/rgs.md; the RGS codes from RGS 3.8.
# Equity, the result and creditors have no bookings yet: #110 and #398
# book on them. A private bank line books on private withdrawals or
# deposits (#160).
FIXED_ACCOUNTS = [
    # Investments (#124), per kind: the cost, then what is written off.
    ("0100", gettext_lazy("Goodwill"), "BIvaGooVvp"),
    ("0109", gettext_lazy("Goodwill, afgeschreven"), "BIvaGooCae"),
    ("0200", gettext_lazy("Machines en installaties"), "BMvaMeiVvp"),
    ("0209", gettext_lazy("Machines en installaties, afgeschreven"), "BMvaMeiCae"),
    ("0300", gettext_lazy("Auto's en andere vervoermiddelen"), "BMvaTevVvp"),
    ("0309", gettext_lazy("Auto's en andere vervoermiddelen, afgeschreven"), "BMvaTevCae"),
    ("0400", gettext_lazy("Inventaris"), "BMvaBeiVvp"),
    ("0409", gettext_lazy("Inventaris, afgeschreven"), "BMvaBeiCae"),
    (EQUITY, gettext_lazy("Eigen vermogen"), "BEivKapOnd"),
    (PRIVATE_WITHDRAWALS, gettext_lazy("Privé-opnamen"), "BEivKapPro"),
    (PRIVATE_DEPOSITS, gettext_lazy("Privé-stortingen"), "BEivKapPrs"),
    # In the EZ/VOF selection, but under "overige reserves": an assumption
    # for #110 to check (product-owner agent 2026-11-29, docs/rgs.md).
    (RESULT, gettext_lazy("Resultaat lopend jaar"), "BEivOreRvh"),
    (STOCK, gettext_lazy("Voorraad"), "BVrdHanVoo"),
    (DEBTORS, gettext_lazy("Debiteuren"), "BVorDebHad"),
    (BANK, gettext_lazy("Bank"), BANK_RGS),
    (OPENING_SUSPENSE, gettext_lazy("Beginbalans, nog in te delen"), "BVorTusTov"),
    (BANK_SUSPENSE, gettext_lazy("Bankregels nog te verwerken"), "BVorTusTbt"),
    ("1510", gettext_lazy("Btw 1a hoog tarief"), "BSchBepBtwOla"),
    ("1520", gettext_lazy("Btw 1b laag tarief"), "BSchBepBtwOlv"),
    ("1530", gettext_lazy("Btw 2a verlegd naar jou"), "BSchBepBtwOlw"),
    ("1540", gettext_lazy("Btw 4a uit landen buiten de EU"), "BSchBepBtwOlb"),
    ("1550", gettext_lazy("Btw 4b uit landen binnen de EU"), "BSchBepBtwOlu"),
    (INPUT_VAT, gettext_lazy("Voorbelasting"), "BSchBepBtwVoo"),
    (VAT_PAID, gettext_lazy("Btw betaald en teruggekregen"), "BSchBepBtwOvm"),
    (VAT_ELSEWHERE, gettext_lazy("Btw, niet in een rubriek"), "BSchBepBtwOvm"),
    (CREDITORS, gettext_lazy("Crediteuren"), "BSchCreHac"),
    ("4910", gettext_lazy("Afschrijving goodwill"), "WAfsAivGoo"),
    ("4920", gettext_lazy("Afschrijving machines en installaties"), "WAfsAmvMei"),
    ("4930", gettext_lazy("Afschrijving auto's en andere vervoermiddelen"), "WAfsAmvTev"),
    ("4940", gettext_lazy("Afschrijving inventaris"), "WAfsAmvBei"),
    (INTEREST, gettext_lazy("Rente op leningen"), "WFbeRlsRle"),
    (VAT_ROUNDING, gettext_lazy("Afronding btw"), "WBedAlkOal"),
    (STOCK_CHANGE, gettext_lazy("Verandering van je voorraad"), "WKprVomVom"),
    ("8010", gettext_lazy("Omzet 1a hoog tarief"), "WOmzNodOdh"),
    ("8020", gettext_lazy("Omzet 1b laag tarief"), "WOmzNodOdl"),
    ("8050", gettext_lazy("Omzet 1e 0% of niet bij jou belast"), "WOmzNodOdg"),
    ("8080", gettext_lazy("Omzet 3b binnen de EU"), "WOmzNodOdi"),
    (REVENUE_ELSEWHERE, gettext_lazy("Omzet, niet in een rubriek"), "WOmzNoo"),
]
# The costs without a category: Algemene kosten.
COSTS_RGS = "WBedAlkOal"
# "Hoofdsom overige schulden (langlopend)" and "Overige schulden".
LONG_TERM_LOAN_RGS, SHORT_TERM_LOAN_RGS = "BLasOlsOsl", "BSchOvsOvs"


def category_account(category: ExpenseCategory) -> str:
    """The account number of a category: from the category itself, so it
    stays the same when categories are added or put in another order. From
    category 10000 on it has six digits; the auditfile allows 35."""
    return f"4{category.pk:04d}"


def loan_account(loan: Loan) -> Account:
    """The account of a loan, numbered by the loan itself as a category's."""
    rgs = LONG_TERM_LOAN_RGS if loan.long_term else SHORT_TERM_LOAN_RGS
    return Account(f"06{loan.pk:04d}", loan.name, rgs)


def _grouped(iban: str) -> str:
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))


def bank_accounts() -> dict[str, Account]:
    """An account per IBAN of a statement (#397, part 3), numbered 1201,
    1202 … in the order Huismus first met them, in a balance or a line, so
    a number stays when another account comes. "Bank" (1200) is for a
    payment or expense without a line."""
    first_seen: dict = {}
    for model in (BankBalance, BankTransaction):
        rows = model.objects.exclude(account_iban="").order_by().values("account_iban")
        for row in rows.annotate(first=Min("created_at")):
            iban, seen = row["account_iban"], row["first"]
            if iban not in first_seen or seen < first_seen[iban]:
                first_seen[iban] = seen
    ibans = sorted(first_seen, key=lambda iban: (first_seen[iban], iban))
    # A private account (#160, part 3) is no bank of the business. It is
    # left out after numbering, so no other account's number moves.
    private = private_ibans()
    return {
        iban: Account(f"12{index:02d}", _("Bank %(iban)s") % {"iban": _grouped(iban)}, BANK_RGS)
        for index, iban in enumerate(ibans, 1)
        if iban not in private
    }


def chart() -> list[Account]:
    """Every account: the fixed ones with an account per loan after equity
    and a bank account per IBAN after Bank, then one per category in the
    order of the list, then the costs without a category."""
    accounts = []
    for number, name, rgs in FIXED_ACCOUNTS:
        accounts.append(Account(number, str(name), rgs))
        if number == BANK:
            accounts += bank_accounts().values()
        if number == RESULT:
            accounts += [loan_account(loan) for loan in Loan.objects.all()]
    accounts += [
        Account(category_account(category), category.name[:255], category_codes.code_of(category))
        for category in ExpenseCategory.objects.order_by("sort_order", "name", "pk")
    ]
    accounts.append(Account(NO_CATEGORY, _("Kosten zonder categorie"), COSTS_RGS))
    return accounts
