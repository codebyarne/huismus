# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The RGS code of an expense category (issue #397, part 2): the user's
own choice from a closed list, or else Huismus's suggestion from the
category's name (product-owner agent 2026-11-29). Every code and its
description is from RGS 3.8, sheet MKB-RGS3.8-def, in the selection for an
eenmanszaak and vof (docs/rgs.md, section 6). The descriptions stay Dutch
in both languages: they are the official names."""

import re

from django.utils.translation import gettext_lazy as _

# Every code Huismus gives a category, with its description in RGS 3.8
# ("Omschrijving (verkort)").
COST_CODES = {
    "WBedAlkOal": "Algemene kosten",
    "WBedKanTef": "Telefoonkosten",
    "WBedKanSof": "Kosten software abonnementen",
    "WBedKanCea": "Contributies en abonnementen",
    "WBedKanKan": "Kantoorbenodigdheden",
    "WBedKanPor": "Porti",
    "WBedKanVak": "Vakliteratuur",
    "WBedKanKoa": "Kosten automatisering",
    "WBedVkkRev": "Reis- en verblijfkosten",
    "WBedVkkRea": "Reclame- en advertentiekosten",
    "WBedVkkWeb": "Websitekosten",
    "WBedVkkRep": "Representatiekosten",
    "WBedVkkRel": "Relatiegeschenken",
    "WBedAutBra": "Brandstofkosten auto's en andere vervoermiddelen",
    "WBedAutOak": "Overige autokosten en andere vervoermiddelen",
    "WBedAutAsa": "Assurantiepremie auto's en andere vervoermiddelen",
    "WBedAutPar": "Parkeerkosten auto's en andere vervoermiddelen",
    "WBedAssBea": "Bedrijfsaansprakelijkheidsverzekering",
    "WBedAssOva": "Overige assurantiepremies",
    "WBedOvpOpk": "Opleidingskosten",
    "WBedAeaAea": "Accountants- en advieskosten",
    "WBedAeaAej": "Advocaat en juridisch advies",
    "WBedAdlBan": "Bankkosten",
    "WBedHuiBeh": "Betaalde huur",
    "WBedHuiGwe": "Gas,water en elektra (algemeen)",
    "WKprInh": "Inkoopwaarde handelsgoederen",
    "WKprKuw": "Kosten uitbesteed werk en andere externe kosten",
}
GENERAL = "WBedAlkOal"

# What Huismus looks for in a category's name, in this order: the first
# rule with a word in the name wins, so the specific comes first
# (aansprakelijkheid before verzekering). A word counts anywhere in the
# name, so also inside a compound ("Bedrijfsverzekering"), whatever the
# case; one marked "=" only as a whole word, so "Overige kosten" is not
# "ov". "a+b" needs both (product-owner agent 2026-11-29).
RULES = [
    ("WBedAssBea", "aansprakelijkheid liability"),
    ("WBedAutAsa", "auto+verzekering auto+insurance =car+insurance"),
    ("WBedAutBra", "brandstof benzine diesel tanken fuel"),
    ("WBedVkkRel", "relatiegeschenk gift"),
    # Before software: "Telefoonabonnement" is the phone.
    ("WBedKanTef", "telefoon phone"),
    ("WBedKanSof", "software abonnement subscription"),
    ("WBedVkkWeb", "website hosting domein domain"),
    ("WBedVkkRea", "reclame marketing advertentie advertising"),
    ("WBedVkkRev", "reis reiz trein =ov =taxi travel =train"),
    # Before auto: "Automatisering" is not a car.
    ("WBedKanKoa", "computer automatisering hardware"),
    ("WBedAutPar", "parkeer parking"),
    ("WBedAutOak", "auto =car"),
    ("WBedVkkRep", "representatie lunch =eten diner food"),
    ("WBedKanPor", "porto =post postzegel postage verzend"),
    ("WBedAeaAej", "juridisch advocaat =legal lawyer"),
    # Before boek: "Boekhouder" is not a book.
    ("WBedAeaAea", "accountant boekhoud advies"),
    ("WBedKanVak", "vakliteratuur boek books"),
    ("WBedAssOva", "verzekering insurance"),
    ("WBedOvpOpk", "opleiding cursus training course"),
    ("WBedAdlBan", "bank"),
    ("WBedHuiBeh", "huur =rent"),
    ("WBedHuiGwe", "energie =gas stroom elektra energy"),
    ("WBedKanCea", "contributie lidmaatschap membership"),
    ("WBedKanKan", "kantoor office"),
    ("WKprKuw", "uitbesteed onderaannemer subcontract"),
    ("WKprInh", "inkoop materiaal materials purchase"),
]


def _pattern(word: str) -> re.Pattern:
    """One word of a rule: "telefoon" anywhere, "=ov" only as a whole word."""
    if word.startswith("="):
        return re.compile(rf"\b{re.escape(word[1:])}\b", re.IGNORECASE)
    return re.compile(re.escape(word), re.IGNORECASE)


def _alternative(alternative: str) -> list[re.Pattern]:
    """The words one alternative of a rule needs, all of them: "auto" is
    one word, "=car+insurance" two ("car" whole, "insurance" anywhere)."""
    return [_pattern(word) for word in alternative.split("+")]


# RULES compiled: per code, its alternatives, each a list of patterns.
_COMPILED_RULES = [
    (code, [_alternative(alternative) for alternative in words.split()]) for code, words in RULES
]


def suggest(name: str) -> str:
    """Huismus's RGS code for a category called `name`: that of the first
    rule with a word in it, else Algemene kosten."""
    for code, alternatives in _COMPILED_RULES:
        if any(all(part.search(name) for part in parts) for parts in alternatives):
            return code
    return GENERAL


def code_of(category) -> str:
    """The category's own code when the user chose one, else the
    suggestion for its name."""
    return category.rgs_code or suggest(category.name)


def choices(name: str) -> list[tuple[str, str]]:
    """The choices of the field "Soort kosten" for a category called
    `name`: first the suggestion (an empty value: it follows the name),
    then every code by its description. The code itself isn't in the
    label: the form shows it small under the list (a phone's picker
    can't), and only the accountant needs it."""
    suggestion = COST_CODES[suggest(name)]
    return [("", _("Voorstel van Huismus: %(description)s") % {"description": suggestion})] + [
        (code, description)
        for code, description in sorted(COST_CODES.items(), key=lambda item: item[1].lower())
    ]
