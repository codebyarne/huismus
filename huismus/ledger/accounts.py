# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The chart of accounts (issue #397): the accounts Huismus keeps itself,
and an account per expense category. Every account has a code from the
Referentie Grootboekschema (RGS 3.8) and a kind, which follows from that
code. Sources: docs/rgs.md and docs/auditfile.md, section 3."""

from dataclasses import dataclass

from django.db import models
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.expenses.models import ExpenseCategory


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
# code), from the sheet MKB-RGS3.8-def (docs/rgs.md, section 2).
KIND_BY_GROUP = {
    "BIva": Kind.FIXED_ASSETS,  # Immateriële vaste activa
    "BMva": Kind.FIXED_ASSETS,  # Materiële vaste activa
    "BVas": Kind.FIXED_ASSETS,  # Vastgoedbeleggingen
    "BFva": Kind.FIXED_ASSETS,  # Financiële vaste activa
    "BVrd": Kind.CURRENT_ASSETS,  # Voorraden
    "BPro": Kind.CURRENT_ASSETS,  # Onderhanden projecten (activa)
    "BVor": Kind.CURRENT_ASSETS,  # Vorderingen
    "BEff": Kind.CURRENT_ASSETS,  # Effecten (kortlopend)
    "BLim": Kind.CURRENT_ASSETS,  # Liquide middelen
    "BEiv": Kind.EQUITY,  # Groepsvermogen - Eigen vermogen - Kapitaal
    "BVrz": Kind.PROVISIONS,  # Voorzieningen
    "BLas": Kind.LONG_TERM_DEBT,  # Langlopende schulden
    "BSch": Kind.SHORT_TERM_DEBT,  # Kortlopende schulden
    "WOmz": Kind.REVENUE,  # Netto-omzet
    "WKpr": Kind.COST_OF_SALES,  # Kostprijs van de omzet
    "WWiv": Kind.COST_OF_SALES,  # Wijziging voorraden
    "WPer": Kind.COSTS,  # Lasten uit hoofde van personeelsbeloningen
    "WAfs": Kind.COSTS,  # Afschrijvingen op immateriële en materiële vaste activa
    "WWvi": Kind.COSTS,  # Waardeveranderingen van immateriële en materiële vaste activa
    "WBwv": Kind.COSTS,  # Overige waardeveranderingen
    "WBed": Kind.COSTS,  # Overige bedrijfskosten
    "WVkf": Kind.COSTS,  # Verkoopkosten
    "WAkf": Kind.COSTS,  # Algemene beheerskosten
    "WOvb": Kind.OTHER,  # Overige bedrijfsopbrengsten
    "WOvt": Kind.OTHER,  # Opbrengst van vorderingen die tot de vaste activa behoren
    "WVhe": Kind.OTHER,  # Vrijval herwaarderingsreserve
    "WWfa": Kind.OTHER,  # Waardeveranderingen van financiële vaste activa
    "WFbe": Kind.OTHER,  # Financiële baten en lasten
    "WBel": Kind.OTHER,  # Belastingen
    "WRed": Kind.OTHER,  # Aandeel in resultaat van deelnemingen
    "WAad": Kind.OTHER,  # Aandeel derden
    "WNer": Kind.OTHER,  # Nettoresultaat
    "WMfo": Kind.OTHER,  # Mutatie fiscale oudedagsreserve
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
INPUT_VAT = "1560"
VAT_ELSEWHERE = "1590"
CREDITORS = "1600"
EQUITY = "0500"
PRIVATE_WITHDRAWALS = "0510"
PRIVATE_DEPOSITS = "0520"
RESULT = "0590"
REVENUE_ELSEWHERE = "8090"
NO_CATEGORY = "4999"
# The VAT to pay and the revenue per box of the VAT return.
VAT_TO_PAY = {"1a": "1510", "1b": "1520", "2a": "1530", "4a": "1540", "4b": "1550"}
REVENUE = {"1a": "8010", "1b": "8020", "1e": "8050", "3b": "8080"}

# docs/auditfile.md, section 3, and docs/rgs.md; the RGS codes from RGS 3.8.
# Equity, private withdrawals and deposits, the result and creditors have
# no bookings yet: they are for #160, #110 and #398, which book on them.
FIXED_ACCOUNTS = [
    (EQUITY, gettext_lazy("Eigen vermogen"), "BEivKapOnd"),
    (PRIVATE_WITHDRAWALS, gettext_lazy("Privé-opnamen"), "BEivKapPro"),
    (PRIVATE_DEPOSITS, gettext_lazy("Privé-stortingen"), "BEivKapPrs"),
    # In the EZ/VOF selection, but under "overige reserves": an assumption
    # for #110 to check (product-owner agent 2026-11-29, docs/rgs.md).
    (RESULT, gettext_lazy("Resultaat lopend jaar"), "BEivOreRvh"),
    (DEBTORS, gettext_lazy("Debiteuren"), "BVorDebHad"),
    (BANK, gettext_lazy("Bank"), "BLimBanRba"),
    (OPENING_SUSPENSE, gettext_lazy("Beginbalans, nog in te delen"), "BVorTusTov"),
    ("1510", gettext_lazy("Btw 1a hoog tarief"), "BSchBepBtwOla"),
    ("1520", gettext_lazy("Btw 1b laag tarief"), "BSchBepBtwOlv"),
    ("1530", gettext_lazy("Btw 2a verlegd naar jou"), "BSchBepBtwOlw"),
    ("1540", gettext_lazy("Btw 4a uit landen buiten de EU"), "BSchBepBtwOlb"),
    ("1550", gettext_lazy("Btw 4b uit landen binnen de EU"), "BSchBepBtwOlu"),
    (INPUT_VAT, gettext_lazy("Voorbelasting"), "BSchBepBtwVoo"),
    (VAT_ELSEWHERE, gettext_lazy("Btw, niet in een rubriek"), "BSchBepBtwOvm"),
    (CREDITORS, gettext_lazy("Crediteuren"), "BSchCreHac"),
    ("8010", gettext_lazy("Omzet 1a hoog tarief"), "WOmzNodOdh"),
    ("8020", gettext_lazy("Omzet 1b laag tarief"), "WOmzNodOdl"),
    ("8050", gettext_lazy("Omzet 1e 0% of niet bij jou belast"), "WOmzNodOdg"),
    ("8080", gettext_lazy("Omzet 3b binnen de EU"), "WOmzNodOdi"),
    (REVENUE_ELSEWHERE, gettext_lazy("Omzet, niet in een rubriek"), "WOmzNoo"),
]
# Every cost account: a category is a name the user chose, so no RGS code
# of its own (product-owner agent 2026-11-23).
COSTS_RGS = "WBedAlkOal"


def category_account(category: ExpenseCategory) -> str:
    """The account number of a category: from the category itself, so it
    stays the same when categories are added or put in another order."""
    return f"4{category.pk:04d}"


def chart() -> list[Account]:
    """Every account: the fixed ones, then one per category in the order
    of the list, then the costs without a category."""
    accounts = [Account(number, str(name), rgs) for number, name, rgs in FIXED_ACCOUNTS]
    accounts += [
        Account(category_account(category), category.name[:255], COSTS_RGS)
        for category in ExpenseCategory.objects.order_by("sort_order", "name", "pk")
    ]
    accounts.append(Account(NO_CATEGORY, _("Kosten zonder categorie"), COSTS_RGS))
    return accounts
