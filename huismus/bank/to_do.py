# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What waits on the bank page and what is booked: Te doen (lines that fit
an invoice or an expense), Niet herkend, Geboekt, and the count for the
overview (overview.todo). The page (bank.views) and the AI connection
(assistants.tools) both read these; no request, no messages."""

from dataclasses import dataclass, field
from datetime import date

from django.utils.text import get_text_list
from django.utils.translation import gettext as _

from huismus.ledger.vat_bookings import proposed_returns
from huismus.ledger.vat_payments import ReturnPaid
from huismus.reports.periods import Period, period_name

from . import expense_matching, reading
from .expense_matching import OpenExpense
from .matching import LIKELY, SURE, OpenInvoice, knows_payer, match
from .models import BankTransaction
from .private_accounts import private_ibans

State = BankTransaction.State


def and_list(items) -> str:
    """ "a, b en c" in the language of the request."""
    return get_text_list([str(item) for item in items], _("en"))


@dataclass
class Waiting:
    """A line that waits for the user, with what the page shows of it."""

    line: BankTransaction
    # What to choose from: open invoices (money in) or expenses without a
    # bank line (money out), the ones that fit first.
    choices: list
    several_numbers: bool = False
    # For Klopt dit?: the proposed invoice or expense, and (an invoice) how
    # much the payment is more (positive) or less (negative) than what is
    # open on it.
    proposal: OpenInvoice | OpenExpense | None = None
    difference_cents: int = 0
    # One transfer for several invoices (#255): the invoices Huismus
    # proposes together, oldest first (then `proposal` is None), and for
    # Meer facturen tegelijk every open invoice with whether it is ticked.
    several: tuple[OpenInvoice, ...] = ()
    ticks: list[tuple[OpenInvoice, bool]] = field(default_factory=list)
    # Money out only: an expense without a bank line has exactly this
    # amount, in the window of expense_matching, and is chosen first in the
    # list: "Er is al een uitgave met dit bedrag."
    same_amount: bool = False
    # The VAT return this line pays, or the refund of one (#110; the owner,
    # 2026-12-31). Bevestigen books it as Btw does.
    vat_return: ReturnPaid | None = None
    # From a private account (#160, part 3): no Privé, it is all private.
    private_account: bool = False

    @property
    def is_proposal(self) -> bool:
        """Huismus proposes something: Bevestigen, with the rest under Meer."""
        return bool(self.proposal or self.several or self.vat_return)

    @property
    def vat_return_name(self) -> str:
        """ "3e kwartaal 2026", or "" for the VAT of the opening balance."""
        paid = self.vat_return
        if paid is None or paid.first == date.min:
            return ""
        return period_name(Period.of_days(paid.first, paid.last))

    @property
    def vat_owed_cents(self) -> int:
        """What the return came to, to pay or to get back."""
        return abs(self.vat_return.owed_cents) if self.vat_return else 0

    @property
    def vat_rounding_cents(self) -> int:
        return abs(self.vat_return.difference_cents) if self.vat_return else 0

    @property
    def offers_to_pay(self) -> bool:
        """Money out, with an expense still to pay to choose: a line lower
        than what is open on it pays a part (#398, part 2)."""
        return any(getattr(choice, "still_to_pay", False) for choice in self.choices)

    @property
    def short_cents(self) -> int:
        return -self.difference_cents

    @property
    def several_numbers_text(self) -> str:
        """ "2026-015 en 2026-016": the numbers of a proposal for several."""
        return and_list(invoice.number for invoice in self.several)

    @property
    def several_open_cents(self) -> int:
        return sum(invoice.outstanding_cents for invoice in self.several)

    @property
    def several_customer(self) -> str:
        return self.several[0].customer if self.several else ""


def _ticks(line, found, open_invoices) -> list[tuple[OpenInvoice, bool]]:
    """Meer facturen tegelijk (#255; product-owner agent 2026-12-01): every
    open invoice, the ones the text names first and ticked, then the
    payer's (by name or IBAN), then the rest."""
    named = list(found.several or (found.candidates if found.several_numbers else ()))
    as_line = reading.as_statement_line(line)
    payers = [i for i in open_invoices if i not in named and knows_payer(i, as_line)]
    rest = [i for i in open_invoices if i not in named and i not in payers]
    return [(i, True) for i in named] + [(i, False) for i in payers + rest]


# How many expenses with another amount the list adds: the closest in
# date. Years of expenses in one list helps nobody.
OTHER_EXPENSE_CHOICES = 50


def _expense_choices(line, first, open_expenses) -> list[OpenExpense]:
    """`first`, then every expense with the line's amount, also from
    outside the window (one that is old must be choosable, product-owner
    agent 2026-11-21 point 1), then 50 others closest in date."""
    gross = -line.amount_cents
    choices = list(first)
    by_date = sorted(open_expenses, key=lambda e: abs((line.booked_on - e.date).days))
    choices += [e for e in by_date if gross in e.amounts and e not in choices]
    others = [e for e in by_date if e not in choices]
    return choices + others[:OTHER_EXPENSE_CHOICES]


def _waiting_incoming(line, open_invoices, by_pk) -> tuple[str, Waiting]:
    found = match(reading.as_statement_line(line), open_invoices)
    stored = by_pk.get(line.proposed_document_id)
    first = [stored] if stored else []
    first += [found.invoice] if found.invoice else []
    choices = []
    for invoice in first + list(found.candidates) + open_invoices:
        if invoice not in choices:
            choices.append(invoice)
    item = Waiting(line, choices, several_numbers=found.several_numbers)
    item.ticks = _ticks(line, found, open_invoices)
    # A proposal for several wins over a stored one: what is open now
    # decides, and a stored one can only be one of them.
    if found.several and found.kind in (SURE, LIKELY):
        # One transfer for several, exactly what is open on them together:
        # proposed (a short number), or booked by Huismus and undone, or
        # sure only now (#255). Matching runs again, so nothing is stored.
        item.several = found.several
        return "proposed", item
    if line.state == State.PROPOSED and stored is not None:
        item.proposal = stored
        item.difference_cents = line.amount_cents - stored.outstanding_cents
        return "proposed", item
    if first or found.candidates or found.several_numbers:
        # A proposal whose invoice was paid meanwhile is a line to choose for.
        return "choose", item
    # Nothing fits: often private money. It waits without asking.
    return "unknown", item


def _waiting_outgoing(line, open_expenses, by_pk, others) -> tuple[str, Waiting]:
    """The list to choose from: the stored proposal (or the expense undone
    from), then what matching found, then the rest (_expense_choices)."""
    as_line = reading.as_statement_line(line)
    found = expense_matching.match(as_line, open_expenses, others)
    stored = by_pk.get(line.proposed_expense_id)
    # Whatever matching found has the line's amount: sure, likely or choose.
    with_amount = [e for e in [found.expense, *found.candidates] if e is not None]
    first = ([stored] if stored else []) + [e for e in with_amount if e != stored]
    choices = _expense_choices(line, first, open_expenses)
    item = Waiting(line, choices, same_amount=bool(with_amount))
    if line.state == State.PROPOSED and stored is not None:
        item.proposal = stored
        return "proposed", item
    if first:
        # Undone, or an expense with the amount: the user chooses.
        return "choose", item
    return "unknown", item


def _waiting(open_invoices, open_expenses):
    """The lines that wait: (proposals, lines to choose for, not recognised),
    the first two under Te doen. The proposal is the stored one; matching runs
    again to order the choices and to see whether anything fits at all,
    since what is open changed since the statement was read."""
    invoices = {invoice.pk: invoice for invoice in open_invoices}
    expenses = {expense.pk: expense for expense in open_expenses}
    lines = list(BankTransaction.objects.waiting())
    going_out = {line.pk: reading.as_statement_line(line) for line in lines if line.is_outgoing}
    found = {"proposed": [], "choose": [], "unknown": []}
    private = private_ibans()
    for line in lines:
        if line.is_outgoing:
            others = [other for pk, other in going_out.items() if pk != line.pk]
            kind, item = _waiting_outgoing(line, open_expenses, expenses, others)
        else:
            kind, item = _waiting_incoming(line, open_invoices, invoices)
        item.private_account = line.account_iban in private
        if item.private_account and kind == "unknown":
            # A private account shows only what fits (#160, part 3).
            continue
        found[kind].append(item)
    _propose_vat(found)
    return found["proposed"], found["choose"], found["unknown"]


def _propose_vat(found: dict[str, list[Waiting]]) -> None:
    """A payment to the Belastingdienst that fits a VAT return becomes a
    proposal, unless an invoice or expense is proposed for it already.
    Worked out each time, as what a return comes to can still change."""
    items = [i for i in found["choose"] + found["unknown"] if not i.private_account]
    returns = proposed_returns([item.line for item in items])
    for item in items:
        item.vat_return = returns.get(item.line.pk)
    for kind in ("choose", "unknown"):
        found["proposed"] += [item for item in found[kind] if item.vat_return]
        found[kind] = [item for item in found[kind] if not item.vat_return]


def to_do_and_unknown() -> tuple[list[Waiting], list[Waiting]]:
    """Te doen, on date with money in and out together as on the statement,
    and Niet herkend. The page and the AI connection (#273) read this."""
    proposed, to_choose, unknown = _waiting(reading.open_invoices(), reading.open_expenses())
    to_do = sorted(proposed + to_choose, key=lambda item: (item.line.booked_on, item.line.pk))
    return to_do, unknown


def proposed_vat(line: BankTransaction) -> Waiting | None:
    """The line as it waits, when Huismus proposes a VAT return for it."""
    to_do, _unknown = to_do_and_unknown()
    return next((item for item in to_do if item.line.pk == line.pk and item.vat_return), None)


# Lines with a place in the books: an invoice, an expense, private (#160),
# VAT or a loan (#110).
MARKED = (State.PRIVATE, State.VAT, State.LOAN)
HANDLED = (State.BOOKED, State.CONFIRMED, State.ALREADY_BOOKED, *MARKED)


def booked_lines(statement) -> list[BankTransaction]:
    """Geboekt: a statement's lines that are booked, by Huismus, by the
    user, or before the statement came in."""
    if statement is None:
        return []
    lines = statement.transactions.select_related("payment__document", "expense", "loan")
    private = private_ibans()
    return [
        t
        for t in lines
        if t.state in HANDLED and not (t.state in MARKED and t.account_iban in private)
    ]


def to_do_count() -> int:
    """The lines under Te doen, for the overview (overview.todo): a line that
    fits nothing doesn't ask for anything."""
    proposed, to_choose, _unknown = _waiting(reading.open_invoices(), reading.open_expenses())
    return len(proposed) + len(to_choose)


def hidden_lines(statement, to_do_pks) -> list[BankTransaction]:
    """A statement's lines of a private account that Huismus doesn't show:
    not under Te doen, not booked (#160, part 3). The page names them in
    one sentence only."""
    private = private_ibans()
    booked = (State.BOOKED, State.CONFIRMED, State.ALREADY_BOOKED)
    return [
        t
        for t in statement.transactions.filter(account_iban__in=private)
        if t.state not in booked and t.pk not in to_do_pks
    ]
