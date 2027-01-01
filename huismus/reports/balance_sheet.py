# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The balance sheet of a year (issue #110): what the business owns and
owes on 1 January and on 31 December, next to each other.

Derived from the ledger, with no closing bookings: equity is what the other
accounts add up to, so the results and private money of earlier years are
in it. It begins on the day of the opening balance (business.OpeningBalance):
in that year the first column is that day, and an earlier year has none.

The headings are those of the tax return (docs/belastingregels.md, section
7). A row is only there when it isn't zero on one of the two days, and
every account stays on its own side, below zero if need be (product-owner
agent 2026-12-19).
"""

from dataclasses import dataclass, field
from datetime import date

from django.db.models import QuerySet
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from huismus.bank.models import BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import Loan, OpeningBalance
from huismus.ledger.accounts import (
    ASSET_ACCOUNTS,
    BANK,
    BANK_RGS,
    BANK_SUSPENSE,
    CREDITORS,
    DEBTORS,
    PRIVATE_DEPOSITS,
    PRIVATE_WITHDRAWALS,
    RESULT,
    STOCK,
    AssetAccounts,
    bank_accounts,
    chart,
    loan_account,
)
from huismus.ledger.journal import OPENING, VAT_ACCOUNTS, balances, balances_at_start, journal


@dataclass(frozen=True)
class Row:
    name: str
    rgs: str
    # None: no amount in that column (the result, private money).
    start_cents: int | None
    end_cents: int
    # Its (first) account in the ledger: the name follows the language.
    number: str = ""


@dataclass
class Heading:
    name: str
    rows: list[Row]

    @property
    def start_cents(self) -> int:
        return sum(row.start_cents or 0 for row in self.rows)

    @property
    def end_cents(self) -> int:
        return sum(row.end_cents for row in self.rows)


@dataclass
class BalanceSheet:
    year: int
    # 1 January, or the day the balance sheet begins.
    first_day: date
    last_day: date
    assets: list[Heading] = field(default_factory=list)
    equity_start_cents: int = 0
    equity_end_cents: int = 0
    # From the start to the end: the result, private withdrawals, deposits.
    equity_changes: list[Row] = field(default_factory=list)
    liabilities: list[Heading] = field(default_factory=list)
    # Bank lines the user still has to process, up to the last day.
    has_waiting_lines: bool = False

    @property
    def begins_in_year(self) -> bool:
        return self.first_day != date(self.year, 1, 1)

    @property
    def assets_start_cents(self) -> int:
        return sum(heading.start_cents for heading in self.assets)

    @property
    def assets_end_cents(self) -> int:
        return sum(heading.end_cents for heading in self.assets)

    @property
    def liabilities_start_cents(self) -> int:
        return self.equity_start_cents + sum(h.start_cents for h in self.liabilities)

    @property
    def liabilities_end_cents(self) -> int:
        return self.equity_end_cents + sum(h.end_cents for h in self.liabilities)


class UnplacedBalance(ValueError):
    """The two sides differ: an account without a row. A bug in Huismus."""


def compute_balance_sheet(year: int) -> BalanceSheet | None:
    """None without an opening balance, and for a year before it."""
    opening = OpeningBalance.current()
    last_day = date(year, 12, 31)
    if opening is None or opening.starts_on > last_day:
        return None
    first_day = max(opening.starts_on, date(year, 1, 1))
    start = balances_at_start(first_day)
    # The opening balance is in `start` when it is on the first day.
    moves = balances([t for t in journal(first_day, last_day) if t.reference != OPENING])
    accounts = {account.number: account for account in chart()}

    def row(name: str, rgs: str, *numbers: str, sign: int = 1) -> Row:
        begin = sum(start.get(number, 0) for number in numbers)
        change = sum(moves.get(number, 0) for number in numbers)
        return Row(name, rgs, sign * begin, sign * (begin + change), numbers[0])

    def asset_row(kind_accounts: AssetAccounts) -> Row:
        account = accounts[kind_accounts.cost]
        return row(account.name, account.rgs, kind_accounts.cost, kind_accounts.written_off)

    kinds = [(accounts[a.cost].rgs[:4], asset_row(a)) for a in ASSET_ACCOUNTS.values()]
    banks = [row(a.name, a.rgs, a.number) for a in bank_accounts().values()]
    # Money on Bank itself: payments that are on no statement.
    without = _("Bank, zonder afschrift") if banks else accounts[BANK].name
    banks.append(row(without, BANK_RGS, BANK))
    suspense = accounts[BANK_SUSPENSE]
    waiting = row(suspense.name, suspense.rgs, BANK_SUSPENSE)
    debtors, creditors, stock = accounts[DEBTORS], accounts[CREDITORS], accounts[STOCK]
    loans: dict[bool, list[Row]] = {True: [], False: []}
    for loan in Loan.objects.all():
        account = loan_account(loan)
        loans[loan.long_term].append(row(account.name, account.rgs, account.number, sign=-1))

    result = -sum(c for number, c in moves.items() if not accounts[number].balance_sheet)
    changes = [
        Row(
            _("Resultaat vanaf %(day)s") % {"day": date_format(first_day, "j F")}
            if first_day != date(year, 1, 1)
            else _("Resultaat %(year)s") % {"year": year},
            accounts[RESULT].rgs,
            None,
            result,
            RESULT,
        ),
        *(
            Row(accounts[number].name, accounts[number].rgs, None, -moves[number], number)
            for number in (PRIVATE_WITHDRAWALS, PRIVATE_DEPOSITS)
            if moves.get(number)
        ),
    ]
    equity_start = sum(start.values())
    sheet = BalanceSheet(
        year=year,
        first_day=first_day,
        last_day=last_day,
        assets=_filled(
            Heading(_("Immateriële vaste activa"), [r for group, r in kinds if group == "BIva"]),
            Heading(_("Materiële vaste activa"), [r for group, r in kinds if group == "BMva"]),
            Heading(_("Voorraden"), [row(stock.name, stock.rgs, STOCK)]),
            Heading(_("Vorderingen"), [row(debtors.name, debtors.rgs, DEBTORS)]),
            Heading(_("Liquide middelen"), banks),
            Heading(_("Nog in te delen"), [waiting]),
        ),
        equity_start_cents=equity_start,
        equity_end_cents=equity_start + sum(change.end_cents for change in changes),
        equity_changes=changes,
        liabilities=_filled(
            Heading(_("Langlopende schulden"), loans[True]),
            Heading(
                _("Kortlopende schulden"),
                [
                    *loans[False],
                    row(creditors.name, creditors.rgs, CREDITORS, sign=-1),
                    row(_("Btw te betalen"), "BSchBepBtw", *sorted(VAT_ACCOUNTS), sign=-1),
                ],
            ),
        ),
        has_waiting_lines=waiting_lines(last_day).exists(),
    )
    if (sheet.assets_start_cents, sheet.assets_end_cents) != (
        sheet.liabilities_start_cents,
        sheet.liabilities_end_cents,
    ):
        raise UnplacedBalance(f"Balans {year} sluit niet")
    return sheet


def waiting_lines(last_day: date) -> QuerySet[BankTransaction]:
    """The bank lines that aren't processed. Not whether "Bankregels nog te
    verwerken" is zero: a line that differs from its expense leaves the
    difference there, and two lines can cancel out."""
    state = BankTransaction.State
    return BankTransaction.objects.filter(
        booked_on__lte=last_day, state__in=(state.PROPOSED, state.OPEN, state.SKIPPED)
    ).exclude(account_iban__in=private_ibans())


def _filled(*headings: Heading) -> list[Heading]:
    """Without the rows that are zero on both days, and without a heading
    that has none left."""
    for heading in headings:
        heading.rows = [row for row in heading.rows if row.start_cents or row.end_cents]
    return [heading for heading in headings if heading.rows]
