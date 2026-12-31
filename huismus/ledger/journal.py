# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bookings of a period (issue #397), derived from what is fixed
already and stored nowhere (product-owner agent 2026-11-13 for the
auditfile, and for the ledger on 2026-11-29):

- an invoice: Debiteuren to revenue and VAT per box; a credit note the
  other way round;
- a payment: Bank to Debiteuren;
- an expense: costs per category and input VAT to Bank; one still to pay
  (#398) to Crediteuren, and its payment Crediteuren to Bank on the day it
  was paid. So does one whose bank line has another day than its receipt
  (#110): in between it is owed, or paid ahead.

Derived, because an expense can still change and "Toch bewerken" can take
an invoice back to draft: bookings stored next to them could drift apart.

Amounts come from a document's stored totals and the VAT per rate stored
when it was issued (invariant 3, CLAUDE.md hard rule 4), the same rows the
VAT return reads, in the same boxes (ledger.vat_boxes.sales_box). An
expense's amounts are the user's own: under the KOR, or without VAT for
another reason, its VAT counts nowhere and the costs are gross (hard rule
7), as on the year overview. So the accounts add up to the cent to both
reports.

A booking line carries one signed number, debit positive.
"""

from collections import defaultdict
from datetime import date, timedelta

from django.utils.translation import gettext as _

from huismus.bank.models import BankBalance, BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import Loan, OpeningBalance, Settings
from huismus.documents.models import Payment
from huismus.expenses.models import Asset, ExpensePayment
from huismus.reports.models import VatPayment

from .accounts import (
    BANK,
    BANK_SUSPENSE,
    DEBTORS,
    EQUITY,
    INTEREST,
    OPENING_SUSPENSE,
    PRIVATE_DEPOSITS,
    PRIVATE_WITHDRAWALS,
    STOCK,
    VAT_ELSEWHERE,
    VAT_PAID,
    VAT_ROUNDING,
    bank_accounts,
    chart,
    loan_account,
)
from .booking import BANK_JOURNAL, GENERAL, VAT_RETURN_ACCOUNTS, Line, Transaction
from .costs import (
    asset_plan,
    depreciation_bookings,
    expense_payment_booking,
    paid_through,
    purchase_bookings,
    settlement_bookings,
)
from .sales import booking_sign, issued, sale_bookings
from .stock import stock_bookings
from .vat_bookings import vat_payment_booking, vat_returns_paid

# The reference of the booking that begins the balance sheet (#110).
OPENING = "beginbalans"
# What the opening balance sets: the user's own figures take the place of
# what the ledger had there.
VAT_ACCOUNTS = {*VAT_RETURN_ACCOUNTS, VAT_PAID, VAT_ELSEWHERE}


class UnbalancedBooking(ValueError):
    """A booking whose debit isn't its credit: a bug in Huismus."""


def _payment(payment, private: set[str]) -> Transaction:
    document = payment.document
    cents = booking_sign(document) * payment.amount_cents
    return Transaction(
        BANK_JOURNAL,
        payment.paid_on,
        _("Betaling %(number)s") % {"number": document.number},
        document.number,
        invoice=document.number,
        lines=[
            Line(paid_through(payment, private), cents),
            Line(DEBTORS, -cents, "", document.contact_id),
        ],
    )


def _bank_line(line, bank_account: dict[str, str], rounding: dict[int, int]) -> Transaction:
    """A line of a statement: the bank of its IBAN against "Bankregels nog
    te verwerken". What it paid (a payment, an expense) books the other side
    of that account; a line nobody booked stays on it. A private line books
    Privé-opnamen or Privé-stortingen instead (#160), and VAT paid or
    received takes off the VAT to pay (#110), with the cents between the
    return and its payment as rounding (`rounding`, per line)."""
    account = bank_account.get(line.account_iban, BANK)
    rest = -line.amount_cents
    if line.is_vat:
        cents = rounding.get(line.pk, 0)
        others = [Line(VAT_PAID, rest + cents), Line(VAT_ROUNDING, -cents)]
    elif line.is_loan:
        # Borrowed, or paid back with its interest (#110).
        loan = loan_account(line.loan).number
        others = [Line(loan, -line.loan_cents), Line(INTEREST, line.interest_cents)]
    elif not line.is_private:
        others = [Line(BANK_SUSPENSE, rest)]
    elif line.is_outgoing:
        others = [Line(PRIVATE_WITHDRAWALS, rest)]  # from the business to the owner
    else:
        others = [Line(PRIVATE_DEPOSITS, rest)]  # the owner's own money into the business
    return Transaction(
        BANK_JOURNAL,
        line.booked_on,
        " – ".join(filter(None, [line.counterparty_name, line.description[:100]]))
        or _("Bankregel"),
        line.bank_reference or f"bank-{line.pk}",
        lines=[Line(account, line.amount_cents), *others],
    )


def account_of_the_bank(opening: OpeningBalance) -> str | None:
    """The account the user meant with one amount for "Bank", filled in
    before Huismus read a statement (#110): the first one read since."""
    if opening.banks:
        return None
    firsts = [b for b in first_balances(date.min, date.max) if b.account_iban in bank_accounts()]
    return min(firsts, key=lambda b: (b.opening_on, b.pk)).account_iban if firsts else None


def _banks_at_start(opening: OpeningBalance) -> dict[str, int]:
    """What was on each account whose first statement opens on the day the
    balance sheet begins or later: as filled in, or else what that statement
    opens with, for an account Huismus didn't know yet (a savings account
    read later). `_begin` and `_first_balance` both count with it, so its
    money is there once. The account of `account_of_the_bank` isn't in it:
    its money is on Bank until its first statement."""
    whole = account_of_the_bank(opening)
    later = {
        b.account_iban: b.opening_cents
        for b in first_balances(opening.starts_on, date.max)
        if b.account_iban != whole
    }
    return later | opening.banks


def _first_balance(balance, account: str, opening: OpeningBalance | None) -> Transaction:
    """The opening balance of the first statement of an account, on its
    first day, against "Beginbalans, nog in te delen". Once the balance
    sheet has begun (#110), what was on the account is known already, and
    what came in or went out since was booked on Bank without a statement:
    the difference moves from there."""
    cents, other = balance.opening_cents, OPENING_SUSPENSE
    if opening is not None and balance.opening_on >= opening.starts_on:
        cents -= _banks_at_start(opening).get(balance.account_iban, 0)
        other = BANK
    return Transaction(
        BANK_JOURNAL,
        balance.opening_on,
        _("Beginsaldo van het eerste afschrift"),
        f"saldo-{balance.pk}",
        lines=[
            Line(account, cents),
            Line(other, -cents),
        ],
    )


def _begin(opening: OpeningBalance) -> Transaction:
    """The balance sheet begins (#110): the bank, the VAT to pay, the stock
    and what is owed on loans become what the user filled in, whatever the
    ledger had there, and equity takes the difference. What customers owed,
    what was still to pay to suppliers, investments and the bank lines still
    to process stay as they are."""
    # Ends the day before, so this journal() doesn't come back here.
    before = balances(journal(date.min, opening.starts_on - timedelta(days=1)))
    bank_account = {iban: account.number for iban, account in bank_accounts().items()}
    # An account whose statements began earlier, and that wasn't there when
    # the user filled this in, keeps what its statements say.
    target = {number: before.get(number, 0) for number in bank_account.values()}
    target |= {
        bank_account[iban]: cents
        for iban, cents in _banks_at_start(opening).items()
        if iban in bank_account
    }
    # One amount for the whole bank, and a statement read later that began
    # earlier: that part is on the account itself, not on Bank too.
    whole = bank_account.get(account_of_the_bank(opening) or "")
    target[BANK] = opening.bank_cents - (target[whole] if whole else 0)
    target[OPENING_SUSPENSE] = 0
    target |= dict.fromkeys(VAT_ACCOUNTS, 0)
    target[VAT_PAID] = -opening.vat_to_pay_cents
    target[STOCK] = opening.stock_cents
    target |= {loan_account(loan).number: -loan.opening_cents for loan in Loan.objects.all()}
    lines = [
        Line(number, cents - before.get(number, 0)) for number, cents in sorted(target.items())
    ]
    lines.append(Line(EQUITY, -sum(line.cents for line in lines)))
    return Transaction(GENERAL, opening.starts_on, _("Beginbalans"), OPENING, lines=lines)


def first_balances(first_day: date, last_day: date) -> list:
    """Per account its first statement's balance, when it opens in the
    period. Of two pages of that first day the one no other page closes
    into, whichever was read first. A statement without an IBAN (a CAMT
    without one) has no account to open."""
    per_account: dict[str, list] = defaultdict(list)
    for balance in BankBalance.objects.exclude(account_iban="").order_by("opening_on", "pk"):
        per_account[balance.account_iban].append(balance)
    found = []
    for rows in per_account.values():
        first = [b for b in rows if b.opening_on == rows[0].opening_on]
        closings = {b.closing_cents for b in first if b.closing_on == b.opening_on}
        starts = [b for b in first if b.opening_cents not in closings]
        found.append((starts or first)[0])
    return [b for b in found if first_day <= b.opening_on <= last_day]


def journal(first_day: date, last_day: date) -> list[Transaction]:
    """Every booking from `first_day` up to and including `last_day`: the
    beginning of the balance sheet (#110), sales by invoice date and number,
    then payments, expenses, the opening balance of a first statement and
    the bank lines, each by date. A booking whose amounts are all 0 (an
    invoice of € 0) has no lines. Raises UnbalancedBooking for a booking
    that doesn't close."""
    payments = (
        Payment.objects.filter(paid_on__range=(first_day, last_day), document__in=issued())
        .select_related("document", "bank_transaction", "bank_split__line")
        .order_by("paid_on", "pk")
    )
    # The payments of expenses still to pay, in the period (#398).
    expense_payments = (
        ExpensePayment.objects.filter(paid_on__range=(first_day, last_day), expense__to_pay=True)
        .select_related("expense", "bank_line")
        .order_by("paid_on", "pk")
    )
    no_vat = Settings.load().no_vat
    private = private_ibans()
    opening = OpeningBalance.current()

    transactions = []
    if opening is not None and first_day <= opening.starts_on <= last_day:
        transactions.append(_begin(opening))
    transactions += sale_bookings(first_day, last_day)
    transactions += [_payment(payment, private) for payment in payments]
    transactions += purchase_bookings(first_day, last_day)
    # Only what was in use by the end of the period can have a month in it.
    for asset in Asset.objects.filter(in_use_from__lte=last_day).prefetch_related("lines"):
        transactions += depreciation_bookings(asset, asset_plan(asset, no_vat), first_day, last_day)
    transactions += [expense_payment_booking(paid, private) for paid in expense_payments]
    transactions += settlement_bookings(first_day, last_day, private)
    bank_account = {iban: account.number for iban, account in bank_accounts().items()}
    transactions += [
        _first_balance(balance, bank_account[balance.account_iban], opening)
        for balance in first_balances(first_day, last_day)
        if balance.account_iban not in private
    ]
    transactions += stock_bookings(opening, first_day, last_day)
    # Per VAT payment, by the bank line's or the payment's own key.
    vat_paid = vat_returns_paid(last_day)
    rounding = {
        payment.pk: paid.rounding_cents
        for paid, payment in vat_paid
        if isinstance(payment, BankTransaction)
    }
    transactions += [
        vat_payment_booking(payment, paid.rounding_cents)
        for paid, payment in vat_paid
        if isinstance(payment, VatPayment) and first_day <= payment.paid_on
    ]
    transactions += [
        _bank_line(line, bank_account, rounding)
        for line in BankTransaction.objects.filter(booked_on__range=(first_day, last_day))
        .exclude(account_iban__in=private)
        .select_related("loan")
    ]
    for transaction in transactions:
        transaction.lines = [line for line in transaction.lines if line.cents]
        # Every booking closes by construction; one that doesn't is a bug,
        # and nothing may be read from a ledger with it.
        if sum(line.cents for line in transaction.lines):
            raise UnbalancedBooking(
                f"Boeking sluit niet: {transaction.journal} {transaction.reference}"
            )
    return transactions


def year_journal(year: int) -> list[Transaction]:
    return journal(date(year, 1, 1), date(year, 12, 31))


def balances(transactions: list[Transaction]) -> dict[str, int]:
    """The movement per account, debit positive. Accounts without a
    booking aren't in it."""
    totals: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        for line in transaction.lines:
            totals[line.account] += line.cents
    return dict(totals)


# Equity is what the other accounts of the balance sheet add up to: the
# results and private money of earlier years are in it without a booking.
EQUITY_ACCOUNTS = {EQUITY, PRIVATE_WITHDRAWALS, PRIVATE_DEPOSITS}


def balances_at_start(day: date) -> dict[str, int]:
    """Every account of the balance sheet at the start of `day`, debit
    positive, without the ones at 0 and without equity: that is the sum
    (EQUITY_ACCOUNTS). On the day the balance sheet begins, with its
    opening balance (#110)."""
    transactions = journal(date.min, day - timedelta(days=1))
    opening = OpeningBalance.current()
    if opening is not None and opening.starts_on == day:
        transactions.append(_begin(opening))
    on_sheet = {account.number for account in chart() if account.balance_sheet}
    return {
        account: cents
        for account, cents in balances(transactions).items()
        if cents and account in on_sheet - EQUITY_ACCOUNTS
    }


def opening_debtors(first_day: date) -> dict[int | None, int]:
    """What each customer still owed on `first_day`, from everything
    before it."""
    owed: dict[int | None, int] = defaultdict(int)
    for document in (
        issued().filter(issue_date__lt=first_day).only("kind", "total_cents", "contact_id")
    ):
        owed[document.contact_id] += booking_sign(document) * document.total_cents
    payments = Payment.objects.filter(paid_on__lt=first_day, document__in=issued()).select_related(
        "document"
    )
    for payment in payments:
        owed[payment.document.contact_id] -= booking_sign(payment.document) * payment.amount_cents
    return {contact: cents for contact, cents in owed.items() if cents}
