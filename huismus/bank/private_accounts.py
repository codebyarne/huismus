# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which bank accounts are private (#160, part 3; product-owner agent
2026-12-01). Any account can be, also the one on the invoices (the owner,
2026-12-01: someone may use one private account for everything).

The set is compared with `account_iban` of lines and balances as stored:
reading a statement cleans every IBAN (camt.py, mt940.py: clean_iban), so
both sides are spaceless and upper case."""

from huismus.business.models import Settings

from .lines import clean_iban
from .models import BankBalance, BankTransaction, PrivateAccount


def business_iban() -> str:
    return clean_iban(Settings.load().iban or "")


def private_ibans() -> set[str]:
    """The IBANs whose lines stay out of the books, cleaned for comparing."""
    ibans = {clean_iban(iban) for iban in PrivateAccount.objects.values_list("iban", flat=True)}
    ibans.discard("")
    return ibans


def is_private(iban: str) -> bool:
    return bool(iban) and clean_iban(iban) in private_ibans()


def mark_new_as_private(ibans: set[str]) -> None:
    """With only a private account (Settings.only_private_account, SPEC.md
    M59) an account Huismus never read before is a private one. One it
    knows stays as it is: the user's choice on Bank."""
    if not Settings.load().only_private_account:
        return
    for iban in ibans:
        known = (
            BankTransaction.objects.filter(account_iban=iban).exists()
            or BankBalance.objects.filter(account_iban=iban).exists()
        )
        if iban and not known:
            PrivateAccount.objects.get_or_create(iban=iban)
