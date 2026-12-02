# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which box of the VAT return a sale or a purchase belongs in: one rule
for the ledger (journal.py, and with it the auditfile) and the VAT return
report (reports.vat_return), which reads the same boxes."""

from django.utils.translation import gettext_lazy as _

from huismus.core.countries import EU_COUNTRIES
from huismus.expenses.models import VatRate

# The boxes Huismus fills, in the order of the return. Sales at these
# rates (not reverse charged) go in these boxes; any other rate (6% before
# 2019) is named apart.
SALES_BOX_BY_RATE = {2100: "1a", 900: "1b", 0: "1e"}
PURCHASE_BOX_BY_RATE = {
    VatRate.REVERSE_NL: "2a",
    VatRate.REVERSE_NON_EU: "4a",
    VatRate.REVERSE_EU: "4b",
}
BOX_ORDER = ("1a", "1b", "1e", "2a", "3b", "4a", "4b")
# The boxes' titles as in the Belastingdienst's explanation of the return
# (docs/belastingregels.md, "Rubrieken in detail"), word for word, so the
# user finds them back: tax text, approved by the owner.
BOX_LABELS = {
    "1a": _("Leveringen/diensten belast met hoog tarief"),
    "1b": _("Leveringen/diensten belast met laag tarief"),
    "1e": _("Leveringen/diensten belast met 0% of niet bij u belast"),
    "2a": _("Leveringen/diensten waarbij de btw naar u is verlegd"),
    "3b": _("Leveringen naar of diensten in landen binnen de EU"),
    "4a": _("Leveringen/diensten uit landen buiten de EU"),
    "4b": _("Leveringen/diensten uit landen binnen de EU"),
}


def customer_country(document) -> str:
    """The customer's country as on the document (invariant 4)."""
    return ((document.contact_snapshot or {}).get("country") or "").strip().upper()


def sales_box(rate_bp: int, reverse_charge: bool, country: str) -> str | None:
    """The box of one VAT row of a sale, or None when the row is named
    under "Niet meegeteld": reverse charged to a customer outside the EU or
    without a country, or another rate. The auditfile (export.xaf) puts its
    rows in the same boxes."""
    if reverse_charge:
        if country in EU_COUNTRIES and country != "NL":
            return "3b"
        return "1e" if country == "NL" else None
    return SALES_BOX_BY_RATE.get(rate_bp)
