# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which bank accounts are private (#160, part 3; product-owner agent
2026-12-01). The account on the invoices (Instellingen › Bedrijf) is never
private, also when it becomes one of these later: settings win.

The set is compared with `account_iban` of lines and balances as stored:
reading a statement cleans every IBAN (camt.py, mt940.py: clean_iban), so
both sides are spaceless and upper case."""

from huismus.business.models import Settings

from .lines import clean_iban
from .models import PrivateAccount


def business_iban() -> str:
    return clean_iban(Settings.load().iban or "")


def private_ibans() -> set[str]:
    """The IBANs whose lines stay out of the books, cleaned for comparing."""
    ibans = {clean_iban(iban) for iban in PrivateAccount.objects.values_list("iban", flat=True)}
    ibans.discard(business_iban())
    ibans.discard("")
    return ibans


def is_private(iban: str) -> bool:
    return bool(iban) and clean_iban(iban) in private_ibans()
