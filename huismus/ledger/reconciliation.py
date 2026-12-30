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
from .journal import OPENING, first_balances, journal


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
    """The account's statements by closing day, one per day: the one that
    ends the day. Of two pages of one day that is the page no other page
    of that day opens from, whichever was read first; a year next to its
    last month closes the same, so either will do."""
    per_day: dict[date, list[BankBalance]] = defaultdict(list)
    for balance in BankBalance.objects.filter(account_iban=iban).order_by("closing_on", "pk"):
        per_day[balance.closing_on].append(balance)
    ends = []
    for pages in per_day.values():
        openings = {page.opening_cents for page in pages if page.opening_on == page.closing_on}
        last = [page for page in pages if page.closing_cents not in openings]
        ends.append((last or pages)[-1])
    return ends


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
    the ledger's bank isn't the statement's closing balance. It reads the
    whole journal of the statements' period each time the bank page opens:
    nothing is stored, so nothing can be out of date."""
    rows = BankBalance.objects.order_by("opening_on")
    if not rows.exists():
        return []
    with_gap = {gap.account_iban for gap in balances.gaps()}
    last_day = BankBalance.objects.order_by("-closing_on").first().closing_on
    movements: dict[str, list[tuple[date, int]]] = defaultdict(list)
    # Compare only the bank's own lines: start from what the first statement
    # opens with, and skip the ledger's own bookings of that balance and of
    # the opening balance (#110), which move money without a bank line.
    first_of = {b.account_iban: b for b in first_balances(date.min, last_day)}
    own_openings = {f"saldo-{balance.pk}" for balance in first_of.values()}
    for transaction in journal(rows.first().opening_on, last_day):
        if transaction.reference == OPENING or transaction.reference in own_openings:
            continue
        for line in transaction.lines:
            movements[line.account].append((transaction.day, line.cents))

    found = []
    for iban, account in bank_accounts().items():
        statements = _closing_per_day(iban)
        if iban in with_gap or not statements:
            continue
        # From the account's first statement on: a line of a file before it
        # without balances is already in that statement's opening balance.
        first_day = min(b.opening_on for b in BankBalance.objects.filter(account_iban=iban))
        own = [(day, c) for day, c in movements[account.number] if day >= first_day]
        start = first_of[iban].opening_cents
        for balance in statements:
            ledger = start + sum(c for day, c in own if day <= balance.closing_on)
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
                # Only the first: the statements after it differ by the same
                # amount, and that one is where to look.
                break
    return found
