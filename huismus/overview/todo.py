# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The list "Te doen" on the Overzicht page (#189): what waits for the
user, the most urgent first. Bank lines, recorded VAT returns that changed,
overdue invoices, quotes without an answer, draft invoices, then receipts
and expenses to check.

Nothing is stored: current_todo() gathers what the overview already has
(overview.dashboard.outstanding_invoices, the sent quotes, the drafts,
expenses.stack.counts) and what reports.filing.changed_filings counts
(#406). Here they only become rows with a text and a place to go. The
Overzicht and the AI connection's get_overview (#273) both read
current_todo(), so they say the same."""

from dataclasses import dataclass

from django.urls import reverse
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from huismus.bank.to_do import to_do_count as bank_to_do_count
from huismus.core.templatetags.money import money
from huismus.documents.listing import contact_name, expiry_hint
from huismus.documents.models import Document
from huismus.documents.recurring import planned_on
from huismus.documents.reminders import sent_reminders
from huismus.expenses import payment, stack
from huismus.reports import filing

# Rows per kind. What doesn't fit becomes one closing row ("Nog 4 facturen
# te laat") that goes to the list (huismus-intern/besluiten.md, 2026-11-18).
MAX_PER_KIND = 3
# From this many days a row names the date instead of counting days, like
# the "Te laat" pill in the lists (huismus-intern/besluiten.md, 2026-11-15).
DAYS_BECOME_A_DATE = 100

BANK, FILING, OVERDUE, TO_PAY, QUOTE, DRAFT, RECEIPTS, TO_CHECK, MORE = (
    "bank",
    "aangifte",
    "te-laat",
    "betalen",
    "offerte",
    "concept",
    "bonnetjes",
    "nakijken",
    "meer",
)


@dataclass(frozen=True)
class TodoItem:
    kind: str
    title: str
    detail: str
    # The button: what it says and where it goes.
    action: str
    action_url: str
    icon: str
    # Where the title goes, when that is another place than the button.
    url: str = ""
    # An overdue invoice for which a (next) reminder makes sense (#376): its
    # button is the wide raspberry one. Just after a reminder it isn't.
    # _overdue_item sets action and action_url from the same answer.
    wants_reminder: bool = False
    # Expenses to pay of which one is past its due date (#398).
    late: bool = False

    @property
    def is_late(self) -> bool:
        """The only rows in raspberry: an invoice past its due date, and
        the expenses to pay when one of them is (#398)."""
        return self.kind == OVERDUE or self.late


@dataclass(frozen=True)
class Todo:
    items: list[TodoItem]
    # Everything that waits, also what has no row of its own.
    count: int


def _short_date(date) -> str:
    return date_format(date, "SHORT_DATE_FORMAT")


def _more(title: str, detail: str, url: str, icon: str) -> TodoItem:
    """The closing row of a kind with more than MAX_PER_KIND."""
    return TodoItem(MORE, title, detail, _("Bekijken"), url, icon)


def _overdue_item(invoice, today) -> TodoItem:
    days = invoice.days_overdue
    values = {"number": invoice.number, "days": days}
    if days >= DAYS_BECOME_A_DATE:
        title = _("Factuur %(number)s is te laat sinds %(date)s") % {
            **values,
            "date": _short_date(invoice.due_date),
        }
    else:
        title = (
            ngettext(
                "Factuur %(number)s is %(days)s dag te laat",
                "Factuur %(number)s is %(days)s dagen te laat",
                days,
            )
            % values
        )
    parts = [contact_name(invoice), money(invoice.outstanding_cents)]
    # The reminders that went out (#376): none, one just sent, or time for
    # another. Huismus sends nothing itself; the row only says so.
    reminders = sent_reminders(invoice)
    wants_reminder = reminders.wants_another(today)
    if reminders.last_on:
        # A date doesn't break over two lines (product-owner agent 2026-12-01).
        date = _short_date(reminders.last_on).replace(" ", "\xa0")
        if wants_reminder:
            parts.append(
                _("laatste herinnering op %(date)s: tijd voor een volgende?") % {"date": date}
            )
        else:
            parts.append(_("herinnering gestuurd op %(date)s") % {"date": date})
    invoice_url = reverse("documents:edit", args=[invoice.pk])
    return TodoItem(
        kind=OVERDUE,
        title=title,
        detail=" · ".join(parts),
        # Just after a reminder the row goes to the invoice: no wide button
        # that asks for another one already.
        action=_("Herinnering sturen") if wants_reminder else _("Bekijken"),
        action_url=reverse("documents:reminder", args=[invoice.pk])
        if wants_reminder
        else invoice_url,
        icon="clock",
        url=invoice_url,
        wants_reminder=wants_reminder,
    )


def _quote_item(quote, hint, today) -> TodoItem:
    values = {"number": quote.number}
    days = (today - quote.issue_date).days if quote.issue_date else 0
    if days >= DAYS_BECOME_A_DATE:
        title = _("Offerte %(number)s wacht sinds %(date)s op antwoord") % {
            **values,
            "date": _short_date(quote.issue_date),
        }
    elif days > 0:
        title = ngettext(
            "Offerte %(number)s wacht %(days)s dag op antwoord",
            "Offerte %(number)s wacht %(days)s dagen op antwoord",
            days,
        ) % {**values, "days": days}
    else:
        # Sent today, or dated ahead.
        title = _("Offerte %(number)s wacht op antwoord") % values
    parts = [contact_name(quote), money(quote.total_cents)]
    # hint: documents.listing.expiry_hint, ("soon", days left) or None.
    if hint:
        _soon, days_left = hint
        if days_left == 0:
            parts.append(_("verloopt vandaag"))
        else:
            parts.append(
                ngettext("verloopt over %(days)s dag", "verloopt over %(days)s dagen", days_left)
                % {"days": days_left}
            )
    return TodoItem(
        kind=QUOTE,
        title=title,
        detail=" · ".join(parts),
        action=_("Bekijken"),
        action_url=reverse("quotes:edit", args=[quote.pk]),
        icon="tag",
    )


def _draft_item(draft) -> TodoItem:
    customer = contact_name(draft)
    # Made by a recurring series (#82): the row says which period it is for.
    planned = planned_on(draft)
    if planned:
        title = _("Je periodieke factuur voor %(customer)s staat klaar") % {"customer": customer}
        state = _("gepland op %(date)s") % {"date": date_format(planned, "j F")}
    else:
        if customer:
            title = _("Je concept voor %(customer)s staat klaar") % {"customer": customer}
        else:
            title = _("Je concept heeft nog geen klant")
        # Back in draft through "Toch bewerken", it kept its number
        # (documents.reopening): it was sent before, so the row names it.
        state = draft.number or _("nog niet verstuurd")
    return TodoItem(
        kind=DRAFT,
        title=title,
        detail=f"{money(draft.total_cents)} · {state}",
        action=_("Afmaken"),
        action_url=reverse("documents:edit", args=[draft.pk]),
        icon="file",
    )


def _to_pay_item(summary: payment.ToPaySummary) -> TodoItem:
    """One row for the expenses still to pay (#398; product-owner agent
    2026-12-18, point 3): late, due within a week, or without a due date.
    The amount is what is still open (part 2), gross as stored; no term is
    named."""
    detail = _("nog %(amount)s open") % {"amount": money(summary.cents)}
    if summary.late:
        detail += " · " + ngettext("%(late)s te laat", "%(late)s te laat", summary.late) % {
            "late": summary.late
        }
    return TodoItem(
        kind=TO_PAY,
        title=ngettext("%(count)s uitgave betalen", "%(count)s uitgaven betalen", summary.count)
        % {"count": summary.count},
        detail=detail,
        action=_("Bekijken"),
        action_url=reverse("expenses:list") + "?betaling=open",
        icon="euro",
        late=bool(summary.late),
    )


def _bank_item(count) -> TodoItem:
    return TodoItem(
        kind=BANK,
        title=ngettext(
            "%(count)s betaling uit je bankafschrift wacht op je",
            "%(count)s betalingen uit je bankafschrift wachten op je",
            count,
        )
        % {"count": count},
        detail=_("Bevestig of kies de factuur of uitgave."),
        action=_("Bekijken"),
        action_url=reverse("bank:statement"),
        icon="wallet",
    )


def _filing_item(period: str, name: str) -> TodoItem:
    return TodoItem(
        kind=FILING,
        title=_("Veranderd sinds je aangifte: %(name)s") % {"name": name},
        detail=_("De bedragen zijn anders dan toen je je aangifte vastlegde."),
        action=_("Bekijken"),
        action_url=reverse("reports:vat_return") + f"?periode={period}",
        icon="alert",
    )


def build_todo(
    *,
    overdue,
    waiting_quotes,
    drafts,
    tray_count,
    to_check_count,
    today,
    bank_count=0,
    changed_returns=(),
    to_pay_summary=None,
) -> Todo:
    """`overdue`: overdue invoices, the one that fell due last first: the
    order of overview.dashboard.outstanding_invoices, so years-old open
    invoices don't hide last week's (huismus-intern/besluiten.md, 2026-11-18).
    `waiting_quotes`: (quote, expiry hint) pairs. `drafts`: draft invoices.
    `bank_count`: bank lines to confirm or choose for (#77), first of all:
    who handles them sends no reminder for an invoice that was paid
    (product-owner agent 2026-11-20). `changed_returns`: (period, name)
    of each recorded VAT return that differs from what Huismus counts now
    (#406), oldest first, right after the bank: that return no longer
    matches (product-owner agent 2026-11-29). `to_pay_summary`: the expenses still
    to pay (expenses.payment.to_do), one row after the overdue invoices
    (#398)."""
    overdue, waiting_quotes, drafts = list(overdue), list(waiting_quotes), list(drafts)
    changed_returns = list(changed_returns)
    items = [_bank_item(bank_count)] if bank_count else []
    items += [_filing_item(*changed) for changed in changed_returns[:MAX_PER_KIND]]
    rest = len(changed_returns) - MAX_PER_KIND
    if rest > 0:
        items.append(
            _more(
                ngettext(
                    "Nog %(count)s aangifte veranderd", "Nog %(count)s aangiftes veranderd", rest
                )
                % {"count": rest},
                _("Ze staan bij Rapporten onder Btw-aangifte."),
                reverse("reports:vat_return"),
                "alert",
            )
        )
    items += [_overdue_item(invoice, today) for invoice in overdue[:MAX_PER_KIND]]
    rest = len(overdue) - MAX_PER_KIND
    if rest > 0:
        items.append(
            _more(
                ngettext("Nog %(count)s factuur te laat", "Nog %(count)s facturen te laat", rest)
                % {"count": rest},
                _("Ze staan bij Facturen onder Openstaand."),
                reverse("documents:list") + "?tab=openstaand&jaar=alle",
                "clock",
            )
        )
    if to_pay_summary is not None:
        items.append(_to_pay_item(to_pay_summary))

    items += [_quote_item(quote, hint, today) for quote, hint in waiting_quotes[:MAX_PER_KIND]]
    rest = len(waiting_quotes) - MAX_PER_KIND
    if rest > 0:
        items.append(
            _more(
                ngettext(
                    "Nog %(count)s offerte wacht op antwoord",
                    "Nog %(count)s offertes wachten op antwoord",
                    rest,
                )
                % {"count": rest},
                _("Ze staan bij Offertes."),
                reverse("quotes:list"),
                "tag",
            )
        )

    items += [_draft_item(draft) for draft in drafts[:MAX_PER_KIND]]
    rest = len(drafts) - MAX_PER_KIND
    if rest > 0:
        items.append(
            _more(
                ngettext("Nog %(count)s concept", "Nog %(count)s concepten", rest)
                % {"count": rest},
                _("Ze staan bij Facturen onder Concepten."),
                reverse("documents:list") + "?tab=concepten",
                "file",
            )
        )

    if tray_count:
        items.append(
            TodoItem(
                kind=RECEIPTS,
                title=ngettext(
                    "%(count)s bonnetje zonder uitgave",
                    "%(count)s bonnetjes zonder uitgave",
                    tray_count,
                )
                % {"count": tray_count},
                detail=_("Maak er een uitgave van."),
                action=_("Verwerken"),
                action_url=reverse("expenses:tray"),
                icon="receipt",
            )
        )
    if to_check_count:
        items.append(
            TodoItem(
                kind=TO_CHECK,
                title=ngettext(
                    "%(count)s uitgave om na te kijken",
                    "%(count)s uitgaven om na te kijken",
                    to_check_count,
                )
                % {"count": to_check_count},
                detail=_("Kijk of het bedrag en de datum kloppen."),
                action=_("Nakijken"),
                action_url=reverse("expenses:list") + "?nakijken=1",
                icon="receipt",
            )
        )

    return Todo(
        items=items,
        count=len(overdue)
        + len(waiting_quotes)
        + len(drafts)
        + tray_count
        + to_check_count
        + bank_count
        + len(changed_returns)
        + (to_pay_summary.count if to_pay_summary is not None else 0),
    )


def current_todo(today, outstanding) -> Todo:
    """Te doen as it stands: `outstanding` is overview.dashboard.outstanding_invoices(),
    which the overview needs for its cards too."""
    to_check_count, tray_count = stack.counts()
    sent_quotes = Document.objects.filter(kind="quote", status="sent").select_related("contact")
    waiting_quotes = [
        (quote, expiry_hint(quote, today=today))
        for quote in sent_quotes.order_by("expiry_date", "pk")
        # Past its date a quote reads as expired and is under Offertes.
        if quote.shown_status == "sent"
    ]
    drafts = Document.objects.filter(kind="invoice", status="draft").select_related("contact")
    return build_todo(
        overdue=outstanding["overdue"],
        waiting_quotes=waiting_quotes,
        drafts=drafts,
        tray_count=tray_count,
        to_check_count=to_check_count,
        today=today,
        bank_count=bank_to_do_count(),
        # Empty under the KOR or without VAT (reports.filing).
        changed_returns=[
            (changed.period, filing.filing_name(changed, today=today))
            for changed in filing.changed_filings(today=today)
        ],
        to_pay_summary=payment.to_do(today),
    )
