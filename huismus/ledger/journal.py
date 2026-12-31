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

import calendar
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from django.utils.translation import gettext as _

from huismus.bank.models import BankBalance, BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.business.models import OpeningBalance, Settings
from huismus.documents.models import Document, Payment
from huismus.expenses.deduction import Share, Shares, input_vat_cents, year_corrections, year_share
from huismus.expenses.depreciation import Plan
from huismus.expenses.models import (
    INPUT_VAT_RATES,
    Asset,
    Expense,
    ExpenseCategory,
    ExpensePayment,
    UsedFor,
    VatRate,
)
from huismus.reports.models import VatPayment

from .accounts import (
    ASSET_ACCOUNTS,
    BANK,
    BANK_SUSPENSE,
    CREDITORS,
    DEBTORS,
    EQUITY,
    INPUT_VAT,
    NO_CATEGORY,
    OPENING_SUSPENSE,
    PRIVATE_DEPOSITS,
    PRIVATE_WITHDRAWALS,
    REVENUE,
    REVENUE_ELSEWHERE,
    VAT_ELSEWHERE,
    VAT_PAID,
    VAT_ROUNDING,
    VAT_TO_PAY,
    bank_accounts,
    category_account,
    chart,
)
from .vat_boxes import PURCHASE_BOX_BY_RATE, customer_country, sales_box
from .vat_payments import Paid, ReturnPaid, returns_paid

SALES, BANK_JOURNAL, PURCHASES, GENERAL = "VK", "BNK", "IK", "MEM"
# The reference of a correction for the year of the VAT on shared costs
# (#282), followed by the year.
YEAR_CORRECTION = "correctie-btw-"
# In the name or description of a bank line to or from the tax office.
TAX_OFFICE = "belastingdienst"
# The reference of the booking that begins the balance sheet (#110).
OPENING = "beginbalans"
# The accounts of what is owed and claimed back in the VAT return: not the
# VAT that is in no box.
VAT_RETURN_ACCOUNTS = {*VAT_TO_PAY.values(), INPUT_VAT}
# What the opening balance sets: the user's own figures take the place of
# what the ledger had there.
VAT_ACCOUNTS = {*VAT_RETURN_ACCOUNTS, VAT_PAID, VAT_ELSEWHERE}


# The VAT code of input VAT: box 5b of the VAT return.
INPUT_VAT_CODE = "5b"
# The percentage of an expense line's rate, as the auditfile writes it.
PERCENT_BY_RATE = {VatRate.HIGH: "21", VatRate.LOW: "9", VatRate.ZERO: "0"}


@dataclass(frozen=True)
class VatInfo:
    """The VAT that a revenue or cost line is the base of."""

    code: str  # the box of the VAT return, or INPUT_VAT_CODE
    percent: str  # "21", "9", "0", or another rate of an old document
    cents: int  # debit positive, as the line


@dataclass
class Line:
    account: str
    cents: int  # debit positive, credit negative
    description: str = ""
    contact_id: int | None = None
    vat: VatInfo | None = None


@dataclass
class Transaction:
    journal: str
    day: date
    description: str
    reference: str
    invoice: str = ""
    lines: list[Line] = field(default_factory=list)
    # The correction for the year of VAT on shared costs (#282): its cost
    # lines carry no VatInfo, so the year overview needs this to count them.
    year_correction: bool = False


class UnbalancedBooking(ValueError):
    """A booking whose debit isn't its credit: a bug in Huismus."""


def _sign(document) -> int:
    return -1 if document.kind == "credit_note" else 1


def _vat_rows(document) -> list:
    """The VAT per rate stored at issue, as the VAT return reads it: none
    for a document with the KOR text, which the VAT return names apart
    under "Niet meegeteld" (reports/vat_return.py) instead of in a box.
    An import whose stored totals are not those of its lines has no rows
    (documents.totals.vat_rows)."""
    if document.kor_text_snapshot:
        return []
    return list(document.vat_rows.all())


def _percent(rate_bp: int) -> str:
    whole, remainder = divmod(rate_bp, 100)
    return f"{whole}.{remainder:02d}".rstrip("0").rstrip(".")


def _sale(document) -> Transaction:
    sign = _sign(document)
    customer = (document.contact_snapshot or {}).get("display_name", "")
    transaction = Transaction(
        SALES,
        document.issue_date,
        " ".join(filter(None, [document.get_kind_display(), document.number, customer])),
        document.number,
        invoice=document.number,
    )
    transaction.lines.append(Line(DEBTORS, sign * document.total_cents, "", document.contact_id))
    rows = _vat_rows(document)
    if rows:
        country = customer_country(document)
        for row in rows:
            # Exempt revenue (#282) is in no box of the VAT return.
            code = None if row.vat_exempt else sales_box(row.rate_bp, row.reverse_charge, country)
            vat = VatInfo(code, _percent(row.rate_bp), -sign * row.tax_cents) if code else None
            transaction.lines.append(
                Line(REVENUE.get(code, REVENUE_ELSEWHERE), -sign * row.revenue_cents, vat=vat)
            )
            transaction.lines.append(
                Line(VAT_TO_PAY.get(code, VAT_ELSEWHERE), -sign * row.tax_cents)
            )
    else:
        transaction.lines.append(Line(REVENUE_ELSEWHERE, -sign * document.subtotal_cents))
    # Whatever the rows leave of the stored total: the VAT of a document
    # without rows, or an import whose stated total is not its subtotal
    # plus VAT (a rounding cent of the package it came from).
    rest = -sum(line.cents for line in transaction.lines)
    if rest:
        transaction.lines.append(Line(VAT_ELSEWHERE, rest))
    return transaction


def _payment(payment, private: set[str]) -> Transaction:
    document = payment.document
    cents = _sign(document) * payment.amount_cents
    return Transaction(
        BANK_JOURNAL,
        payment.paid_on,
        _("Betaling %(number)s") % {"number": document.number},
        document.number,
        invoice=document.number,
        lines=[
            Line(_paid_through(payment, private), cents),
            Line(DEBTORS, -cents, "", document.contact_id),
        ],
    )


def _paid_through(payment_or_expense, private: set[str]) -> str:
    """Bank, or for a payment or expense booked from a bank line the
    suspense account: the line itself books the bank of its IBAN (#397,
    part 3), so the money isn't counted twice. Received or paid privately
    (#160): the private account, and no bank at all."""
    # A bank line comes first: its money is on the bank already. Private
    # and a bank line together can't happen (the form hides the tick, and
    # reading.link_expense refuses), but if it did, it would count once.
    # The same rule as Payment.counts_as_private and
    # Expense.counts_as_paid_privately, with the private IBANs read once
    # for the whole journal instead of once per booking.
    if isinstance(payment_or_expense, Payment):
        line = payment_or_expense.bank_line  # also a part of a transfer for several (#255)
    else:
        line = payment_or_expense.bank_line
    if line is not None and line.account_iban in private:
        # From a private account (#160, part 3): that line isn't in the
        # books, so what it paid is private money.
        return PRIVATE_WITHDRAWALS if isinstance(payment_or_expense, Payment) else PRIVATE_DEPOSITS
    if line is not None:
        return BANK_SUSPENSE
    if isinstance(payment_or_expense, Payment) and payment_or_expense.received_privately:
        return PRIVATE_WITHDRAWALS
    if isinstance(payment_or_expense, Expense) and payment_or_expense.paid_privately:
        return PRIVATE_DEPOSITS
    return BANK


def _input_vat_counts(line, no_vat: bool) -> bool:
    return not no_vat and line.vat_info_cents is not None


def line_cost_cents(line, no_vat: bool, share: Share | None = None) -> int:
    """What an expense line costs (or, for an investment, its cost): gross
    minus the input VAT that is claimed back (hard rule 7,
    docs/belastingregels.md section 9). With exempt work next to it only
    the part that is input VAT (#282, expenses.deduction): for a line for
    both, `share` is that of its quarter (_purchase) or else of its year.
    Reverse charged VAT that isn't input VAT is a cost too."""
    if not _input_vat_counts(line, no_vat):
        return line.amount_cents
    if share is None and line.used_for == UsedFor.BOTH:
        # The year: after the correction of 31 December, the ledger books
        # every line for both at the share of its year (_year_corrections).
        share = year_share(line.expense.date.year)
    deductible = input_vat_cents(line, share)
    if line.vat_rate in INPUT_VAT_RATES:
        return line.amount_cents - deductible
    if line.vat_rate in PURCHASE_BOX_BY_RATE:
        return line.amount_cents + line.vat_info_cents - deductible
    return line.amount_cents


def asset_cost_cents(asset: Asset, no_vat: bool | None = None) -> int:
    """The cost of an investment: what the ledger books for its lines. One
    source, so it follows the expense when that changes (product-owner
    agent 2026-12-19)."""
    if no_vat is None:
        no_vat = Settings.load().no_vat
    return sum(line_cost_cents(line, no_vat) for line in asset.lines.all())


def asset_plan(asset: Asset, no_vat: bool | None = None) -> Plan:
    return Plan(
        cost_cents=asset_cost_cents(asset, no_vat),
        residual_cents=asset.residual_cents,
        life_years=asset.life_years,
        start=asset.in_use_from,
    )


def _depreciation(asset: Asset, plan: Plan, first_day: date, last_day: date) -> list[Transaction]:
    """A booking per month of the plan in the period, on the month's last
    day: the depreciation as costs, against what is written off so far."""
    accounts = ASSET_ACCOUNTS[asset.kind]
    transactions = []
    for month, cents in plan.monthly():
        day = _last_day(month)
        if first_day <= day <= last_day and cents:
            transactions.append(
                Transaction(
                    GENERAL,
                    day,
                    _("Afschrijving %(name)s") % {"name": asset.name},
                    f"investering-{asset.pk}-{month:%Y%m}",
                    lines=[Line(accounts.depreciation, cents), Line(accounts.written_off, -cents)],
                )
            )
    return transactions


def _last_day(month: date) -> date:
    return month.replace(day=calendar.monthrange(month.year, month.month)[1])


def _purchase(
    expense,
    cost_account: dict,
    no_vat: bool,
    private: set[str],
    asset_kind: dict[int, str],
    shares: Shares,
) -> Transaction:
    transaction = Transaction(
        PURCHASES,
        expense.date,
        " – ".join(filter(None, [expense.supplier, expense.description])) or _("Uitgave"),
        str(expense.pk),
    )
    lines = transaction.lines
    expense_lines = list(expense.lines.all())
    for line in expense_lines:
        account = cost_account.get(line.category_id, NO_CATEGORY)
        if line.asset_id is not None:
            # An investment (#124): its cost is on the asset account and
            # reaches costs month by month (_depreciation).
            account = ASSET_ACCOUNTS[asset_kind[line.asset_id]].cost
        vat = line.vat_info_cents
        counts = _input_vat_counts(line, no_vat)
        # Only the part that is input VAT (#282, expenses.deduction): for
        # exempt work none, for both the share of the quarter. The rest
        # stays in the costs (line_cost_cents).
        share = shares.on(expense.date) if line.used_for == UsedFor.BOTH else None
        deductible = input_vat_cents(line, share) if counts else 0
        cost = line_cost_cents(line, no_vat, share)
        if counts and line.vat_rate in INPUT_VAT_RATES and line.used_for != UsedFor.EXEMPT:
            info = VatInfo(INPUT_VAT_CODE, PERCENT_BY_RATE[line.vat_rate], deductible)
            lines.append(Line(account, cost, line.description, vat=info))
            lines.append(Line(INPUT_VAT, deductible, line.description))
        elif counts and line.vat_rate in PURCHASE_BOX_BY_RATE:
            # Reverse charged: what was paid has no VAT in it. The VAT is
            # owed and what is input VAT claimed back at once, as the VAT
            # return counts it; VAT that isn't input VAT is a cost.
            box = PURCHASE_BOX_BY_RATE[line.vat_rate]
            lines.append(Line(account, cost, line.description))
            if deductible:
                lines.append(Line(INPUT_VAT, deductible, line.description))
            lines.append(Line(VAT_TO_PAY[box], -vat, line.description))
        else:
            lines.append(Line(account, cost, line.description))
    # The expense's own amount is what left the bank, as the year overview
    # counts it; lines that don't add up to it leave the rest uncategorised.
    rest = expense.amount_cents - sum(line.amount_cents for line in expense_lines)
    if rest:
        lines.append(Line(NO_CATEGORY, rest, _("Bedrag zonder uitgaveregel")))
    # Still to pay (#398): owed to the supplier until it is paid
    # (_expense_payment). Paid by a bank line of another day: on Crediteuren
    # until that day (_settlement). Else straight from the bank.
    on_creditors = expense.to_pay or _settled_on(expense, private) is not None
    paid_from = CREDITORS if on_creditors else _paid_through(expense, private)
    lines.append(Line(paid_from, -expense.amount_cents))
    return transaction


def _year_corrections(
    first_day: date, last_day: date, cost_account: dict, asset_kind: dict[int, str]
) -> list[Transaction]:
    """The correction for the year of the VAT on costs for both kinds of
    work (#282, expenses.deduction), on 31 December of each year in the
    range: from or to the costs of each category, or the cost of an
    investment (so it is what line_cost_cents says), against input VAT."""
    found = []
    # From the first expense: a range from the very beginning has 2000 years
    # with nothing in them.
    first = Expense.objects.order_by("date").values_list("date", flat=True).first()
    if first is None:
        return []
    for year in range(max(first_day.year, first.year), last_day.year + 1):
        day = date(year, 12, 31)
        if not first_day <= day <= last_day:
            continue
        per_account: dict[str, int] = defaultdict(int)
        for line, cents in year_corrections(year):
            if line.asset_id is not None:
                account = ASSET_ACCOUNTS[asset_kind[line.asset_id]].cost
            else:
                account = cost_account.get(line.category_id, NO_CATEGORY)
            per_account[account] += cents
        # No VatInfo on these lines: the auditfile asks a percentage, and a
        # correction has none. The year overview finds them by year_correction.
        lines = [Line(account, -cents) for account, cents in sorted(per_account.items()) if cents]
        if not lines:
            continue
        lines.append(Line(INPUT_VAT, sum(per_account.values())))
        found.append(
            Transaction(
                PURCHASES,
                day,
                _("Correctie btw op gedeelde kosten %(year)s") % {"year": year},
                f"{YEAR_CORRECTION}{year}",
                lines=lines,
                year_correction=True,
            )
        )
    return found


def _settled_on(expense: Expense, private: set[str]) -> date | None:
    """The day the bank line of an expense paid at once took its money, when
    that isn't the day of the receipt (#110): a card payment of 31 December
    leaves the account in January. None when the days are the same, without
    a line, or for a line of a private account, which isn't in the books."""
    line = expense.bank_line
    if expense.to_pay or line is None or line.account_iban in private:
        return None
    return line.booked_on if line.booked_on != expense.date else None


def _settlements(first_day: date, last_day: date, private: set[str]) -> list[Transaction]:
    """What _purchase put on Crediteuren for a bank line of another day,
    taken off on the day of that line, which books the bank itself
    (_bank_line)."""
    expenses = (
        Expense.objects.filter(to_pay=False, bank_lines__booked_on__range=(first_day, last_day))
        .prefetch_related("bank_lines")
        .distinct()
    )
    found = []
    for expense in expenses:
        day = _settled_on(expense, private)
        if day is not None and first_day <= day <= last_day:
            found.append(_paid_off(expense, day, expense.amount_cents, BANK_SUSPENSE))
    return sorted(found, key=lambda transaction: transaction.day)


def _paid_off(expense: Expense, day: date, cents: int, through: str) -> Transaction:
    """An amount off Crediteuren, paid through the account `through`."""
    return Transaction(
        BANK_JOURNAL,
        day,
        _("Betaling %(name)s") % {"name": expense.supplier or _("uitgave")},
        f"uitgave-{expense.pk}",
        lines=[Line(CREDITORS, cents), Line(through, -cents)],
    )


def _expense_payment(paid: ExpensePayment, private: set[str]) -> Transaction:
    """A payment of an expense still to pay (#398): Crediteuren against
    the bank line's suspense account (or the private account, for a line of
    one), the private account when paid privately by hand, or else the
    bank, on the day it was paid."""
    line = paid.bank_line
    if line is not None:
        through = PRIVATE_DEPOSITS if line.account_iban in private else BANK_SUSPENSE
    elif paid.privately:
        through = PRIVATE_DEPOSITS
    else:
        through = BANK
    return _paid_off(paid.expense, paid.paid_on, paid.amount_cents, through)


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
    """The balance sheet begins (#110): the bank and the VAT to pay become
    what the user filled in, whatever the ledger had there, and equity takes
    the difference. What customers owed, what was still to pay to suppliers,
    investments and the bank lines still to process stay as they are."""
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


def issued():
    """The invoices and credit notes that are in the books."""
    return Document.objects.filter(kind__in=("invoice", "credit_note"), status="issued")


def _sales(first_day: date, last_day: date) -> list[Transaction]:
    """The invoices and credit notes of a period, by date and number."""
    documents = (
        issued()
        .filter(issue_date__range=(first_day, last_day))
        .prefetch_related("vat_rows")
        .order_by("issue_date", "number", "pk")
    )
    return [_sale(document) for document in documents]


def _purchases(first_day: date, last_day: date) -> list[Transaction]:
    """The expenses of a period by date, then the corrections for the year
    of the VAT on shared costs."""
    expenses = (
        Expense.objects.filter(date__range=(first_day, last_day))
        .prefetch_related("lines", "bank_lines")
        .order_by("date", "pk")
    )
    cost_account = {c.pk: category_account(c) for c in ExpenseCategory.objects.all()}
    asset_kind = dict(Asset.objects.values_list("pk", "kind"))
    no_vat = Settings.load().no_vat
    private, shares = private_ibans(), Shares()
    transactions = [
        _purchase(expense, cost_account, no_vat, private, asset_kind, shares)
        for expense in expenses
    ]
    if not no_vat:
        transactions += _year_corrections(first_day, last_day, cost_account, asset_kind)
    return transactions


# A payment of VAT filled in by hand, and a bank line with the same amount
# this many days from it: the same payment, read from a statement later.
SAME_PAYMENT_DAYS = 7


def _vat_by_hand(lines: list[BankTransaction]) -> list[VatPayment]:
    """The VAT payments filled in with the return (#110), without the ones
    that are on a statement by now: that line (one of `lines`) counts then,
    so the money leaves the bank once."""
    return [
        paid
        for paid in VatPayment.objects.all()
        if paid.privately
        or not any(
            -line.amount_cents == paid.amount_cents
            and abs((line.booked_on - paid.paid_on).days) <= SAME_PAYMENT_DAYS
            for line in lines
        )
    ]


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
    for transaction in _sales(since, last_day) + _purchases(since, last_day):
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
    by_key: dict[int, BankTransaction | VatPayment] = {
        **{line.pk: line for line in lines if line.booked_on <= last_day},
        **{_hand_key(p): p for p in _vat_by_hand(lines) if p.paid_on <= last_day},
    }
    found = _returns_paid([_paid(key, by_key[key]) for key in by_key], last_day)
    return [(paid, by_key[key]) for key, paid in found.items()]


def _paid(key: int, payment: BankTransaction | VatPayment) -> Paid:
    if isinstance(payment, BankTransaction):
        return Paid(key, payment.booked_on, -payment.amount_cents)
    period = (payment.first_day, payment.last_day)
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
    booked = {line.pk: line for line in lines}
    found = _returns_paid([_paid(pk, line) for pk, line in booked.items()], last_day)
    payments = [
        # Its return is taken, whatever waits.
        replace(_paid(pk, line), period=(found[pk].first, found[pk].last))
        for pk, line in booked.items()
        if pk in found
    ]
    payments += [_paid(_hand_key(p), p) for p in _vat_by_hand([*lines, *waiting])]
    payments += [_paid(line.pk, line) for line in waiting]
    proposed = _returns_paid(payments, last_day)
    return {line.pk: proposed[line.pk] for line in waiting if line.pk in proposed}


def _vat_payment(paid: VatPayment, rounding: int) -> Transaction:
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
    transactions += _sales(first_day, last_day)
    transactions += [_payment(payment, private) for payment in payments]
    transactions += _purchases(first_day, last_day)
    # Only what was in use by the end of the period can have a month in it.
    for asset in Asset.objects.filter(in_use_from__lte=last_day).prefetch_related("lines"):
        transactions += _depreciation(asset, asset_plan(asset, no_vat), first_day, last_day)
    transactions += [_expense_payment(paid, private) for paid in expense_payments]
    transactions += _settlements(first_day, last_day, private)
    bank_account = {iban: account.number for iban, account in bank_accounts().items()}
    transactions += [
        _first_balance(balance, bank_account[balance.account_iban], opening)
        for balance in first_balances(first_day, last_day)
        if balance.account_iban not in private
    ]
    # Per VAT payment, by the bank line's or the payment's own key.
    vat_paid = vat_returns_paid(last_day)
    rounding = {
        payment.pk: paid.rounding_cents
        for paid, payment in vat_paid
        if isinstance(payment, BankTransaction)
    }
    transactions += [
        _vat_payment(payment, paid.rounding_cents)
        for paid, payment in vat_paid
        if isinstance(payment, VatPayment) and first_day <= payment.paid_on
    ]
    transactions += [
        _bank_line(line, bank_account, rounding)
        for line in BankTransaction.objects.filter(booked_on__range=(first_day, last_day)).exclude(
            account_iban__in=private
        )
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
        owed[document.contact_id] += _sign(document) * document.total_cents
    payments = Payment.objects.filter(paid_on__lt=first_day, document__in=issued()).select_related(
        "document"
    )
    for payment in payments:
        owed[payment.document.contact_id] -= _sign(payment.document) * payment.amount_cents
    return {contact: cents for contact, cents in owed.items() if cents}
