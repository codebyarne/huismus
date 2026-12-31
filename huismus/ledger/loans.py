# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What is owed on each loan (issue #110, design ronde-110-aanvullen): the
debt when the balance sheet begins and the bank lines booked on it since,
the same the ledger books (journal._bank_line, journal._begin)."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from huismus.bank.models import BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import Loan, OpeningBalance


@dataclass
class LoanYear:
    loan: Loan
    start_cents: int = 0
    borrowed_cents: int = 0
    # Without the interest; below zero, as it comes off the debt.
    repaid_cents: int = 0
    interest_cents: int = 0

    @property
    def end_cents(self) -> int:
        return self.start_cents + self.borrowed_cents + self.repaid_cents


def loan_years(first_day: date, last_day: date) -> list[LoanYear]:
    """Every loan in a period, by name. What was before the balance sheet
    begins is in the debt the user filled in."""
    opening = OpeningBalance.current()
    lines = (
        BankTransaction.objects.filter(state=BankTransaction.State.LOAN, booked_on__lte=last_day)
        .exclude(account_iban__in=private_ibans())
        .order_by("booked_on", "pk")
    )
    if opening is not None:
        lines = lines.filter(booked_on__gte=opening.starts_on)
    per_loan = defaultdict(list)
    for line in lines:
        per_loan[line.loan_id].append(line)
    years = []
    for loan in Loan.objects.all():
        year = LoanYear(loan)
        if opening is not None and opening.starts_on <= last_day:
            year.start_cents = loan.opening_cents
        for line in per_loan[loan.pk]:
            if line.booked_on < first_day:
                year.start_cents += line.loan_cents
                continue
            if line.is_outgoing:
                year.repaid_cents += line.loan_cents
            else:
                year.borrowed_cents += line.loan_cents
            year.interest_cents += line.interest_cents
        years.append(year)
    return years


def owed_now(loan: Loan) -> int:
    """What is still to pay back, with everything booked so far."""
    return next(y.end_cents for y in loan_years(date.min, date.max) if y.loan == loan)
