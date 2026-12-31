# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What Huismus already knows for the opening balance (issue #110): the day
to begin, the bank per account on that day, the VAT still to pay, and what
is fixed by the invoices, expenses and investments. The user looks it over
once and changes what is different; nothing is stored here."""

from dataclasses import dataclass, field
from datetime import date, timedelta

from huismus.bank.models import BankTransaction
from huismus.business.models import Loan, OpeningBalance

from .accounts import ASSET_ACCOUNTS, BANK_SUSPENSE, CREDITORS, DEBTORS, bank_accounts
from .booking import VAT_RETURN_ACCOUNTS
from .journal import OPENING, balances, first_balances, journal


@dataclass(frozen=True)
class KnownBank:
    iban: str
    name: str
    # What the statements say on the day; None before the first one.
    cents: int | None
    first_statement_on: date | None


@dataclass
class Known:
    """What Huismus knows on the first day of the balance sheet, before its
    first booking. Amounts as on the balance sheet: owed is positive too."""

    day: date
    banks: list[KnownBank] = field(default_factory=list)
    debtors_cents: int = 0
    creditors_cents: int = 0
    # Investments at their book value.
    assets_cents: int = 0
    # Bank lines still to process: money whose place isn't known yet.
    suspense_cents: int = 0
    # Filled in apart, under Je balans aanvullen (#110).
    stock_cents: int = 0
    loans_cents: int = 0
    # The VAT since `vat_since`: the last return and what came after it.
    vat_since: date = date.min
    vat_cents: int = 0

    def equity_cents(self, banks_cents: int, vat_to_pay_cents: int) -> int:
        """What the business had, minus what it owed."""
        had = banks_cents + self.debtors_cents + self.assets_cents + self.suspense_cents
        had += self.stock_cents
        return had - self.creditors_cents - self.loans_cents - vat_to_pay_cents


def suggested_day(year: int) -> date:
    """The first day of the first statement: from there on every amount of
    the bank is known. Without a statement 1 January of `year`."""
    firsts = [b for b in first_balances(date.min, date.max) if b.account_iban in bank_accounts()]
    if not firsts:
        return date(year, 1, 1)
    first = min(firsts, key=lambda balance: balance.opening_on)
    following = first.opening_on + timedelta(days=1)
    # Some banks give the opening balance the last day of the month before
    # (bank.lines.StatementBalance): the statement begins the day after.
    has_line = BankTransaction.objects.filter(
        account_iban=first.account_iban, booked_on=first.opening_on
    ).exists()
    return following if following.day == 1 and not has_line else first.opening_on


def quarter_start(day: date) -> date:
    return date(day.year, (day.month - 1) // 3 * 3 + 1, 1)


def known_on(day: date) -> Known:
    """Everything before `day`, read from the ledger. The bank and the VAT
    are only a suggestion (OpeningBalance has what the user says)."""
    opening = OpeningBalance.current()
    before = balances(journal(date.min, day - timedelta(days=1)))
    first_of = {b.account_iban: b for b in first_balances(date.min, date.max)}
    banks = []
    for iban, account in bank_accounts().items():
        first = first_of.get(iban)
        cents = None
        if first is not None and first.opening_on < day:
            cents = before.get(account.number, 0)
        elif first is not None and first.opening_on == day:
            cents = first.opening_cents
        banks.append(KnownBank(iban, account.name, cents, first.opening_on if first else None))
    # The last finished quarter, and what came after it: the VAT most people
    # haven't paid yet on that day.
    since = quarter_start(quarter_start(day) - timedelta(days=1))
    # Without an opening balance filled in before: that booking takes off all
    # the VAT until its day.
    recent = balances(
        [t for t in journal(since, day - timedelta(days=1)) if t.reference != OPENING]
    )
    asset_accounts = [
        number
        for accounts in ASSET_ACCOUNTS.values()
        for number in (accounts.cost, accounts.written_off)
    ]
    return Known(
        day=day,
        banks=banks,
        debtors_cents=before.get(DEBTORS, 0),
        creditors_cents=-before.get(CREDITORS, 0),
        assets_cents=sum(before.get(number, 0) for number in asset_accounts),
        suspense_cents=before.get(BANK_SUSPENSE, 0),
        stock_cents=opening.stock_cents if opening else 0,
        loans_cents=sum(loan.opening_cents for loan in Loan.objects.all()),
        vat_since=since,
        vat_cents=-sum(recent.get(number, 0) for number in VAT_RETURN_ACCOUNTS),
    )
