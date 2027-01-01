# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bookings of VAT paid and received (issue #110): from a bank line, or
filled in with the return, each with the return it was for, and what the
bank page proposes. Which return that is, is worked out in vat_payments.py."""

from collections import defaultdict
from dataclasses import replace
from datetime import date

from django.utils.translation import gettext as _

from huismus.bank.models import BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import OpeningBalance
from huismus.reports.models import VatPayment

from .accounts import BANK, PRIVATE_DEPOSITS, PRIVATE_WITHDRAWALS, VAT_PAID, VAT_ROUNDING
from .booking import BANK_JOURNAL, VAT_RETURN_ACCOUNTS, Line, Transaction
from .costs import purchase_bookings
from .sales import sale_bookings
from .vat_payments import Paid, ReturnPaid, returns_paid

# In the name or description of a bank line to or from the tax office.
TAX_OFFICE = "belastingdienst"
# A payment of VAT filled in by hand, and a bank line with the same amount
# this many days from it: the same payment, read from a statement later.
SAME_PAYMENT_DAYS = 7


def _vat_by_hand(
    lines: list[BankTransaction],
) -> tuple[list[VatPayment], dict[int, VatPayment]]:
    """The VAT payments filled in with the return (#110), and per bank line
    (one of `lines`) the one it turns out to be. That one counts as the line
    from then on, so the money leaves the bank once, and it stays the
    payment of the return the user named. A line stands for one payment:
    two of the same amount in a week need two lines."""
    left = sorted(lines, key=lambda line: (line.booked_on, line.pk))
    by_hand, on_a_line = [], {}
    for paid in VatPayment.objects.order_by("paid_on", "pk"):
        line = None if paid.privately else _same_payment(paid, left)
        if line is None:
            by_hand.append(paid)
        else:
            on_a_line[line.pk] = paid
            left.remove(line)
    return by_hand, on_a_line


def _same_payment(paid: VatPayment, lines: list[BankTransaction]) -> BankTransaction | None:
    for line in lines:
        days_apart = abs((line.booked_on - paid.paid_on).days)
        if -line.amount_cents == paid.amount_cents and days_apart <= SAME_PAYMENT_DAYS:
            return line
    return None


def _vat_lines() -> list[BankTransaction]:
    """Every bank line the user marked as VAT."""
    return list(
        BankTransaction.objects.filter(state=BankTransaction.State.VAT).exclude(
            account_iban__in=private_ibans()
        )
    )


def _hand_key(paid: VatPayment) -> int:
    """Its key among the payments of vat_payments: below zero, so it never
    is the one of a bank line."""
    return -paid.pk


def _returns_paid(payments: list[Paid], last_day: date) -> dict[int, ReturnPaid]:
    """The return each of these VAT payments was for (ledger.vat_payments)."""
    if not payments:
        return {}
    # The year before the first payment: the longest return there is.
    first = min(date(payment.day.year - 1, 1, 1) for payment in payments)
    since = min([first, *(payment.period[0] for payment in payments if payment.period)])
    owed: dict[date, int] = defaultdict(int)
    for transaction in sale_bookings(since, last_day) + purchase_bookings(since, last_day):
        for line in transaction.lines:
            if line.account in VAT_RETURN_ACCOUNTS:
                owed[transaction.day] -= line.cents
    opening = OpeningBalance.current()
    begin = (opening.starts_on, opening.vat_to_pay_cents) if opening else None
    return returns_paid(payments, owed, begin)


def vat_returns_paid(last_day: date) -> list[tuple[ReturnPaid, BankTransaction | VatPayment]]:
    """Every VAT payment up to `last_day` with the return it was for, all of
    them each time, so a period always goes with the same payment, whichever
    period is asked for."""
    lines = _vat_lines()
    by_hand, on_a_line = _vat_by_hand(lines)
    by_key: dict[int, BankTransaction | VatPayment] = {
        **{line.pk: line for line in lines if line.booked_on <= last_day},
        **{_hand_key(p): p for p in by_hand if p.paid_on <= last_day},
    }
    payments = [_paid(key, payment, on_a_line.get(key)) for key, payment in by_key.items()]
    found = _returns_paid(payments, last_day)
    return [(paid, by_key[key]) for key, paid in found.items()]


def _paid(
    key: int, payment: BankTransaction | VatPayment, by_hand: VatPayment | None = None
) -> Paid:
    """`by_hand`: the payment filled in with a return that this bank line is."""
    named = payment if isinstance(payment, VatPayment) else by_hand
    period = (named.first_day, named.last_day) if named else None
    if isinstance(payment, BankTransaction):
        return Paid(key, payment.booked_on, -payment.amount_cents, period)
    return Paid(key, payment.paid_on, payment.amount_cents, period)


def proposed_returns(waiting: list[BankTransaction]) -> dict[int, ReturnPaid]:
    """Of the bank lines that wait the ones that are a payment of VAT (the
    owner, 2026-12-31), by pk with their return: to or from the
    Belastingdienst, with the amount of a return that isn't paid yet. The
    user confirms; the Belastingdienst collects other taxes too."""
    waiting = [
        line
        for line in waiting
        if TAX_OFFICE in f"{line.counterparty_name} {line.description}".casefold()
    ]
    if not waiting:
        return {}
    last_day = max(line.booked_on for line in waiting)
    lines = _vat_lines()
    by_hand, on_a_line = _vat_by_hand([*lines, *waiting])
    booked = [_paid(line.pk, line, on_a_line.get(line.pk)) for line in lines]
    found = _returns_paid(booked, last_day)
    payments = [
        # Its return is taken, whatever waits.
        replace(paid, period=(found[paid.key].first, found[paid.key].last))
        for paid in booked
        if paid.key in found
    ]
    payments += [_paid(_hand_key(paid), paid) for paid in by_hand]
    payments += [_paid(line.pk, line, on_a_line.get(line.pk)) for line in waiting]
    proposed = _returns_paid(payments, last_day)
    return {line.pk: proposed[line.pk] for line in waiting if line.pk in proposed}


def vat_payment_booking(paid: VatPayment, rounding: int) -> Transaction:
    """VAT paid or received without a statement (#110): off the VAT to pay,
    through the bank or privately, with the cents between the return and its
    payment as rounding."""
    if not paid.privately:
        through = BANK
    elif paid.amount_cents > 0:
        through = PRIVATE_DEPOSITS  # the owner paid it for the business
    else:
        through = PRIVATE_WITHDRAWALS
    return Transaction(
        BANK_JOURNAL,
        paid.paid_on,
        _("Btw %(period)s") % {"period": paid.period},
        f"btw-{paid.period}",
        lines=[
            Line(VAT_PAID, paid.amount_cents + rounding),
            Line(VAT_ROUNDING, -rounding),
            Line(through, -paid.amount_cents),
        ],
    )
