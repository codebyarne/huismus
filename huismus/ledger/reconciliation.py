# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Does the bank in the ledger match the statements? (issue #397, part 3;
product-owner agent 2026-11-29, point 8)

The bank account of an IBAN holds the opening balance of its first
statement and every line read in (journal.py), so at the end of each
statement it should be that statement's closing balance. Where it isn't,
the lines of that statement don't add up to its balance: a payment in
another currency or a reversal, which Huismus doesn't read as a line
(bank/lines.py). The bank page names the first statement where it starts.

An account where a statement is missing (bank.balances.gaps) gets no
difference: the missing statement explains it, and the page already says
so. The balance shown stays the bank's (M29); this only compares.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from huismus.bank import balances
from huismus.bank.models import BankBalance, BankTransaction

from .accounts import bank_accounts
from .journal import journal


@dataclass(frozen=True)
class Difference:
    account_iban: str
    # The first statement whose closing balance the ledger doesn't reach.
    opening_on: date
    closing_on: date
    ledger_cents: int
    statement_cents: int
    # A statement file with lines of that period, to show on the bank page.
    statement_id: int | None

    @property
    def cents(self) -> int:
        return self.ledger_cents - self.statement_cents


def _closing_per_day(iban: str) -> list[BankBalance]:
    """The account's statements by closing day, one per day: of two pages
    of one day (or a year next to its last month) the one read last, as
    balances.balance_on takes it."""
    per_day = {}
    for balance in BankBalance.objects.filter(account_iban=iban).order_by("closing_on", "pk"):
        per_day[balance.closing_on] = balance
    return list(per_day.values())


def _statement_id(iban: str, balance: BankBalance) -> int | None:
    return (
        BankTransaction.objects.filter(
            account_iban=iban, booked_on__range=(balance.opening_on, balance.closing_on)
        )
        .order_by("pk")
        .values_list("statement_id", flat=True)
        .first()
    )


def differences() -> list[Difference]:
    """Per account without a missing statement, the first statement where
    the ledger's bank isn't the statement's closing balance."""
    rows = BankBalance.objects.order_by("opening_on")
    if not rows.exists():
        return []
    with_gap = {gap.account_iban for gap in balances.gaps()}
    last_day = BankBalance.objects.order_by("-closing_on").first().closing_on
    movements: dict[str, list[tuple[date, int]]] = defaultdict(list)
    for transaction in journal(rows.first().opening_on, last_day):
        for line in transaction.lines:
            movements[line.account].append((transaction.day, line.cents))

    found = []
    for iban, account in bank_accounts().items():
        if iban in with_gap:
            continue
        for balance in _closing_per_day(iban):
            ledger = sum(c for day, c in movements[account.number] if day <= balance.closing_on)
            if ledger != balance.closing_cents:
                found.append(
                    Difference(
                        iban,
                        balance.opening_on,
                        balance.closing_on,
                        ledger,
                        balance.closing_cents,
                        _statement_id(iban, balance),
                    )
                )
                break
    return found
