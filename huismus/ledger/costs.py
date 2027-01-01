# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bookings of expenses (issue #397): costs per category, input VAT,
investments and their depreciation (#124), and what is still to pay (#398)."""

import calendar
from collections import defaultdict
from datetime import date

from django.utils.translation import gettext as _

from huismus.bank.private_accounts import private_ibans
from huismus.business.models import Settings
from huismus.documents.models import Payment
from huismus.expenses.deduction import Share, Shares, input_vat_cents, year_corrections, year_share
from huismus.expenses.depreciation import Plan
from huismus.expenses.models import (
    INPUT_VAT_RATES,
    Asset,
    AssetKind,
    Expense,
    ExpenseCategory,
    ExpensePayment,
    UsedFor,
    VatRate,
)

from .accounts import (
    ASSET_ACCOUNTS,
    BANK,
    BANK_SUSPENSE,
    CREDITORS,
    INPUT_VAT,
    NO_CATEGORY,
    PRIVATE_DEPOSITS,
    PRIVATE_WITHDRAWALS,
    VAT_TO_PAY,
    category_account,
)
from .booking import BANK_JOURNAL, GENERAL, INPUT_VAT_CODE, PURCHASES, Line, Transaction, VatInfo
from .vat_boxes import PURCHASE_BOX_BY_RATE

# The reference of a correction for the year of the VAT on shared costs
# (#282), followed by the year.
YEAR_CORRECTION = "correctie-btw-"
# The percentage of an expense line's rate, as the auditfile writes it.
PERCENT_BY_RATE = {VatRate.HIGH: "21", VatRate.LOW: "9", VatRate.ZERO: "0"}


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


def depreciation_bookings(
    asset: Asset, plan: Plan, first_day: date, last_day: date
) -> list[Transaction]:
    """A booking per month of the plan in the period, on the month's last
    day: the depreciation as costs, against what is written off so far."""
    accounts = ASSET_ACCOUNTS[AssetKind(asset.kind)]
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


def paid_through(payment_or_expense, private: set[str]) -> str:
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
            # reaches costs month by month (depreciation_bookings).
            account = ASSET_ACCOUNTS[AssetKind(asset_kind[line.asset_id])].cost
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
    # (expense_payment_booking). Paid by a bank line of another day: on Crediteuren
    # until that day (_settlement). Else straight from the bank.
    on_creditors = expense.to_pay or _settled_on(expense, private) is not None
    paid_from = CREDITORS if on_creditors else paid_through(expense, private)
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
                account = ASSET_ACCOUNTS[AssetKind(asset_kind[line.asset_id])].cost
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


def settlement_bookings(first_day: date, last_day: date, private: set[str]) -> list[Transaction]:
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


def expense_payment_booking(paid: ExpensePayment, private: set[str]) -> Transaction:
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


def purchase_bookings(first_day: date, last_day: date) -> list[Transaction]:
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
