# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paid or received privately (issue #160, part 2): an expense paid with the
owner's own money books its costs and input VAT against Privé-stortingen,
an invoice payment received privately books Privé-opnamen against
Debiteuren. Neither touches the bank, and revenue, costs and VAT stay as
they were, with the KOR on and off."""

from datetime import date

import pytest
from lxml import etree

from huismus.bank import reading
from huismus.business.models import Settings
from huismus.documents.models import Payment
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense
from huismus.export import xaf
from huismus.ledger import accounts
from huismus.ledger.journal import journal
from huismus.reports.periods import Period
from huismus.reports.profit_and_loss import compute_profit_and_loss
from huismus.reports.vat_return import compute_vat_return

from ..bank.test_reading import _invoice

pytestmark = pytest.mark.django_db


def _expense(privately=True, day=date(2026, 3, 2)):
    expense = create_expense(
        date=day,
        supplier="Boekhandel De Uil",
        lines=[ExpenseLineInput("Vakboek", 3995, 330, None, "9")],
    )
    Expense.objects.filter(pk=expense.pk).update(paid_privately=privately)
    return Expense.objects.get(pk=expense.pk)


def _lines(day):
    return [
        sorted((line.account, line.cents) for line in t.lines)
        for t in journal(day, day)
        if t.journal == "IK" or t.journal == "BNK"
    ]


def _kor(on):
    settings = Settings.load()
    settings.kor_enabled = on
    settings.kor_text = "Vrijgesteld van btw (KOR)." if on else ""
    settings.save()


def test_an_expense_paid_privately_is_a_private_deposit():
    _kor(False)
    _expense()

    (booking,) = _lines(date(2026, 3, 2))

    assert (accounts.PRIVATE_DEPOSITS, -3995) in booking
    assert (accounts.INPUT_VAT, 330) in booking
    assert all(account != accounts.BANK for account, _cents in booking)


def test_an_expense_paid_privately_under_the_kor_is_gross():
    _kor(True)
    _expense()

    (booking,) = _lines(date(2026, 3, 2))

    assert (accounts.PRIVATE_DEPOSITS, -3995) in booking
    assert all(account != accounts.INPUT_VAT for account, _cents in booking)


def test_a_payment_received_privately_is_a_private_withdrawal():
    invoice = _invoice(121000)
    Payment.objects.create(
        document=invoice, paid_on=date(2026, 3, 5), amount_cents=121000, received_privately=True
    )

    (booking,) = [t for t in journal(date(2026, 3, 5), date(2026, 3, 5)) if t.journal == "BNK"]

    assert sorted((line.account, line.cents) for line in booking.lines) == sorted(
        [(accounts.PRIVATE_WITHDRAWALS, 121000), (accounts.DEBTORS, -121000)]
    )


def test_a_method_that_says_prive_is_not_received_privately():
    """Only the choice sets it: an import's free text never does (rule 6)."""
    invoice = _invoice(121000)
    Payment.objects.create(
        document=invoice, paid_on=date(2026, 3, 5), amount_cents=121000, method="Privé"
    )

    (booking,) = [t for t in journal(date(2026, 3, 5), date(2026, 3, 5)) if t.journal == "BNK"]

    assert accounts.BANK in {line.account for line in booking.lines}


@pytest.mark.parametrize("kor", [True, False])
def test_privately_is_no_revenue_cost_or_vat(kor):
    _kor(kor)
    year = Period("year", 2026, 0, date(2026, 12, 31))
    expense = _expense(privately=False)
    invoice = _invoice(121000)
    payment = Payment.objects.create(document=invoice, paid_on=date(2026, 3, 5), amount_cents=1000)
    before = (compute_profit_and_loss(2026), compute_vat_return(year))

    Expense.objects.filter(pk=expense.pk).update(paid_privately=True)
    Payment.objects.filter(pk=payment.pk).update(received_privately=True)

    assert (compute_profit_and_loss(2026), compute_vat_return(year)) == before


def test_the_next_year_opens_without_the_private_accounts_and_closes():
    _kor(False)
    _expense(day=date(2025, 6, 1))

    root = etree.fromstring(xaf.auditfile(2026))
    ns = {"x": xaf.NAMESPACE}
    opening = {line.findtext("x:accID", namespaces=ns) for line in root.iterfind(".//x:obLine", ns)}

    assert accounts.PRIVATE_DEPOSITS not in opening
    assert accounts.PRIVATE_WITHDRAWALS not in opening


def test_an_expense_paid_privately_waits_for_no_bank_line():
    paid = _expense()
    other = _expense(privately=False)

    waiting = {expense.pk for expense in reading.open_expenses()}

    assert paid.pk not in waiting
    assert other.pk in waiting
