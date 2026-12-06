# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Huismus next to other bookkeeping packages, for the comparison on Functies
(huismus/website/pages.py, the owner, 2026-12-01).

Per package the cheapest plan that invoices, keeps receipts and gives the VAT
return, as that package's own site said it on CHECKED. Where a site did not
say, the cell says so ("Niet vermeld") rather than guessing. Check every row
against SOURCES again when CHECKED moves.
"""

from dataclasses import dataclass
from datetime import date

from django.utils.translation import gettext_lazy as _

from huismus.core.text import Text

CHECKED = date(2026, 12, 1)

# The pages the rows below were read from.
SOURCES = (
    ("Moneybird", "https://www.moneybird.nl/prijzen/"),
    ("e-Boekhouden.nl", "https://www.e-boekhouden.nl/prijzen"),
    ("Jortt", "https://www.jortt.nl/prijs/"),
    ("Rompslomp", "https://rompslomp.nl/tarieven"),
)

YES = True
NO = False
NOT_LISTED = _("Niet vermeld")


@dataclass(frozen=True)
class Vendor:
    name: str
    price: Text
    plan: Text


VENDORS = (
    Vendor("Huismus", "€ 0", _("altijd")),
    Vendor("Moneybird", _("€ 15"), _("Start, per maand")),
    Vendor("e-Boekhouden", _("€ 9,95"), _("ZZP, per maand")),
    Vendor("Jortt", _("€ 21,95"), _("ZZP, per maand")),
    Vendor("Rompslomp", _("€ 8,95"), _("Puur Factuur, per maand")),
)


@dataclass(frozen=True)
class Row:
    label: Text
    # One cell per package in VENDORS: YES, NO or a short text.
    cells: tuple

    @property
    def same(self) -> bool:
        """Every package does the same: hidden under "Alleen de verschillen"."""
        return all(cell == self.cells[0] for cell in self.cells)

    @property
    def tag(self) -> str:
        """What the row says about Huismus, shown under "Alleen de verschillen"."""
        ours, theirs = self.cells[0], self.cells[1:]
        if ours is NO:
            return _("Huismus nog niet")
        if all(cell is NO for cell in theirs):
            return _("Alleen Huismus")
        return _("Verschilt per pakket")


SECTIONS = (
    (
        _("Je administratie"),
        (
            Row(
                _("Je oude jaren meenemen, met pdf’s"),
                (YES, NOT_LISTED, NOT_LISTED, NO, NOT_LISTED),
            ),
            Row(_("Zonder account"), (YES, NO, NO, NO, NO)),
            Row(_("Staat op je eigen computer"), (YES, NO, NO, NO, NO)),
            Row(_("Open source"), (YES, NO, NO, NO, NO)),
        ),
    ),
    (
        _("Factureren"),
        (
            Row(_("Offertes"), (YES, YES, YES, YES, YES)),
            Row(
                _("Periodieke facturen"),
                (YES, YES, YES, NOT_LISTED, _("Vanaf Professional")),
            ),
            Row(_("Uren bijhouden"), (YES, YES, YES, YES, YES)),
            Row(_("Betaalherinnering"), (YES, YES, YES, YES, YES)),
            Row(
                _("Betaallink op je factuur"),
                (_("Met QR-code"), YES, YES, _("Met QR-code"), YES),
            ),
            Row(
                _("E-factuur"),
                (
                    _("Als bijlage"),
                    _("Via Peppol"),
                    YES,
                    _("Via Peppol"),
                    _("Peppol, per stuk betaald"),
                ),
            ),
        ),
    ),
    (
        _("Uitgaven, bank en btw"),
        (
            Row(
                _("Bonnetjes laten lezen"),
                (
                    _("Met een AI-dienst die jij kiest"),
                    YES,
                    YES,
                    _("Alleen in Plus"),
                    _("Betaalde extra"),
                ),
            ),
            Row(_("Kilometers"), (YES, NOT_LISTED, YES, _("Bèta"), YES)),
            Row(_("Bank koppelen"), (NO, _("Vanaf € 29"), YES, YES, _("€ 3,50 extra"))),
            Row(
                _("Btw-aangifte"),
                (_("Bedragen om over te nemen"), _("Ook direct indienen"), YES, YES, YES),
            ),
        ),
    ),
)


def same_everywhere() -> list[str]:
    """The rows every package does, named above the table when only the
    differences show."""
    return [row.label for _section, rows in SECTIONS for row in rows if row.same]
