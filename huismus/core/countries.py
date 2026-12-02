# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Countries as tax rules group them, for the VAT return, e-invoices and
the profile."""

# docs/belastingregels.md, "Landen van de EU" (ISO 3166 codes, as a
# contact stores its country).
EU_COUNTRIES = frozenset(
    "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
)
