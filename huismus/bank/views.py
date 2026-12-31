# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bank → Bankafschrift inlezen (#77). Its own menu item since the owner's
decision of 2026-11-21 (first a button on Facturen); texts and choices by
the product-owner agent 2026-11-20, huismus-intern/besluiten.md.

One page (direction D, owner 2026-11-21): what the latest statement held,
then three sections that fold: Te doen (lines that fit an invoice or an
expense), Geboekt, and Niet herkend (lines that fit nothing, folded: often
private money, nothing to do). Money going out (#257) sits in the same
sections as money coming in, on date; Niet herkend has tabs Alles · Bij · Af
and shows 20 lines at a time (product-owner agent 2026-11-21). Every
action is a plain POST that comes back to the page, on the same tab.
"""

from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.formats import date_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext
from django.views.decorators.http import require_POST

from huismus.business.models import Loan, Settings
from huismus.core.query_params import int_param, shown_rows
from huismus.core.templatetags.money import money
from huismus.documents.models import Document
from huismus.expenses.models import Expense
from huismus.ledger import reconciliation

from . import balances, ing_csv, reading
from .lines import StatementReadError, clean_iban
from .loan_form import LoanLineForm
from .matching import match
from .models import BankBalance, BankStatement, BankTransaction, PrivateAccount
from .private_accounts import business_iban, private_ibans
from .to_do import (
    HANDLED,
    and_list,
    booked_lines,
    hidden_lines,
    to_do_and_unknown,
)

State = BankTransaction.State
# What a line can be booked from by hand.
WAITING = (State.PROPOSED, State.OPEN, State.SKIPPED)

MAX_UPLOAD_BYTES = 50 * 1024 * 1024

# Lazy: translated in the language of the request, not when Python loads this.
NOT_A_STATEMENT = gettext_lazy(
    "Huismus herkent dit bestand niet als bankafschrift. "
    "Download het bij je bank als CAMT.053 of MT940, of bij ING als CSV."
)
TOO_BIG = gettext_lazy("Dit bestand is groter dan 50 MB. Kies bij je bank een kortere periode.")


def _shows_vat() -> bool:
    """The Btw button (#110): for who charges VAT, and for who did, such as
    the last return after switching to the KOR."""
    return (
        not Settings.load().no_vat
        or Document.objects.filter(status="issued", tax_cents__gt=0).exists()
    )


def summary_text(summary: dict, waiting: int = 0) -> str:
    """'15 betalingen gelezen van rekening NL91 …: 6 erbij, 9 eraf. Huismus
    boekte er 4 en 1 stond al geboekt. 9 wachten hieronder op je.' Only the
    parts that aren't 0 (product-owner agent 2026-11-21, ronde 9 point 6).
    `waiting`: this statement's lines under Te doen now; a line under Niet
    herkend doesn't wait for anything."""
    read = summary.get("read", 0)
    accounts = summary.get("accounts", [])
    if len(accounts) == 1:
        first = ngettext(
            "%(count)s betaling gelezen van rekening %(iban)s",
            "%(count)s betalingen gelezen van rekening %(iban)s",
            read,
        ) % {"count": read, "iban": _grouped(accounts[0])}
    else:
        first = ngettext("%(count)s betaling gelezen", "%(count)s betalingen gelezen", read) % {
            "count": read
        }
    sides = []
    if summary.get("incoming"):
        sides.append(_("%(count)s erbij") % {"count": summary["incoming"]})
    if summary.get("outgoing"):
        sides.append(_("%(count)s eraf") % {"count": summary["outgoing"]})
    sentences = [first + (": " + ", ".join(sides) if sides else "") + "."]
    booked, already = summary.get("booked", 0), summary.get("already_booked", 0)
    if booked and already:
        sentences.append(
            ngettext(
                "Huismus boekte er %(booked)s en %(count)s stond al geboekt.",
                "Huismus boekte er %(booked)s en %(count)s stonden al geboekt.",
                already,
            )
            % {"booked": booked, "count": already}
        )
    elif booked:
        sentences.append(_("Huismus boekte er %(booked)s.") % {"booked": booked})
    elif already:
        sentences.append(
            ngettext("%(count)s stond al geboekt.", "%(count)s stonden al geboekt.", already)
            % {"count": already}
        )
    if waiting:
        sentences.append(
            ngettext(
                "%(count)s wacht hieronder op je.", "%(count)s wachten hieronder op je.", waiting
            )
            % {"count": waiting}
        )
    seen = summary.get("seen_before", 0)
    if seen:
        sentences.append(
            ngettext("%(count)s was al ingelezen.", "%(count)s waren al ingelezen.", seen)
            % {"count": seen}
        )
    return " ".join(sentences)


def _grouped(iban: str) -> str:
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))


@dataclass
class Report:
    """The tiles at the top: what the statement held."""

    total: int  # every line read from the file
    fitting: int  # lines that fit an invoice or expense: booked, already there, or in Te doen
    incoming_cents: int
    incoming: int
    outgoing_cents: int  # without sign: what went out
    outgoing: int
    first_day: object
    last_day: object

    @property
    def fitting_percent(self) -> int:
        return round(100 * self.fitting / self.total) if self.total else 0


def _report(statement, to_do_pks) -> Report | None:
    if statement is None:
        return None
    hidden = {t.pk for t in hidden_lines(statement, to_do_pks)}
    lines = [t for t in statement.transactions.all() if t.pk not in hidden]
    coming_in = [t for t in lines if not t.is_outgoing]
    going_out = [t for t in lines if t.is_outgoing]
    fitting = sum(1 for t in lines if t.state in HANDLED or t.pk in to_do_pks)
    days = [t.booked_on for t in lines]
    return Report(
        total=len(lines),
        fitting=fitting,
        incoming_cents=sum(t.amount_cents for t in coming_in),
        incoming=len(coming_in),
        outgoing_cents=sum(t.gross_cents for t in going_out),
        outgoing=len(going_out),
        first_day=min(days) if days else None,
        last_day=max(days) if days else None,
    )


def gap_notices() -> list[str]:
    """One warning per account where a statement is missing (#159;
    product-owner agent 2026-11-27, point 3): the first gap, and how many
    there are when more."""
    notices = []
    per_account: dict[str, list[balances.Gap]] = {}
    for gap in balances.gaps():
        per_account.setdefault(gap.account_iban, []).append(gap)
    for account, found in per_account.items():
        first = found[0]
        values = {
            "iban": _grouped(account),
            "end": date_format(first.closed_on, "SHORT_DATE_FORMAT"),
            "start": date_format(first.opened_on, "SHORT_DATE_FORMAT"),
            "closing": money(first.closing_cents),
            "opening": money(first.opening_cents),
            "count": len(found),
        }
        if len(found) == 1:
            text = _(
                "Er mist een afschrift van %(iban)s tussen %(end)s en %(start)s. Het saldo "
                "was %(closing)s en begint daarna op %(opening)s. Lees dat afschrift ook in."
            )
        else:
            text = _(
                "Er missen afschriften van %(iban)s: het saldo sluit %(count)s keer niet aan. "
                "De eerste keer is tussen %(end)s en %(start)s. Lees de afschriften van die "
                "periodes in."
            )
        notices.append(text % values)
    return notices


def ledger_notices() -> list[dict]:
    """One warning per account where the ledger's bank and the statement
    differ (#397, part 3; product-owner agent 2026-11-29, point 8), with a
    link to the statement where it starts. Not for an account with a
    missing statement: gap_notices says that already."""
    notices = []
    for difference in reconciliation.differences():
        text = _(
            "Je boekhouding en je afschrift van %(iban)s verschillen %(difference)s. Het "
            "begint bij het afschrift van %(start)s t/m %(end)s: de regels daarin tellen niet "
            "op tot het saldo. Een betaling in een andere munt of een terugboeking leest "
            "Huismus niet als regel."
        ) % {
            "iban": _grouped(difference.account_iban),
            "difference": money(abs(difference.cents)),
            "start": date_format(difference.opening_on, "SHORT_DATE_FORMAT"),
            "end": date_format(difference.closing_on, "SHORT_DATE_FORMAT"),
        }
        url = (
            f"{reverse('bank:statement')}?afschrift={difference.statement_id}"
            if difference.statement_id
            else ""
        )
        notices.append({"text": text, "url": url})
    return notices


# Niet herkend: which side (?kant=), and how many lines (?toon=), 20 more
# per "Toon meer" (product-owner agent 2026-11-21, point 3).
SHOW_STEP = 20


def _unknown_url(request, side, show=None) -> str:
    """This page with another tab or more lines in Niet herkend; the
    statement shown stays."""
    query = request.GET.copy()
    query["kant"] = side
    query.pop("toon", None)
    if show:
        query["toon"] = show
    return f"?{query.urlencode()}#niet-herkend"


def _unknown_view(request, unknown):
    incoming = [item for item in unknown if not item.line.is_outgoing]
    outgoing = [item for item in unknown if item.line.is_outgoing]
    # The tabs only when both sides have lines; else the one side is all.
    tabs = bool(incoming and outgoing)
    side = request.GET.get("kant", "") if tabs else ""
    shown = {"bij": incoming, "af": outgoing}.get(side, unknown)
    limit = shown_rows(request.GET, SHOW_STEP)
    return {
        "unknown": shown[:limit],
        "unknown_total": len(unknown),
        "unknown_tabs": tabs,
        "unknown_side": side,
        "unknown_incoming": len(incoming),
        "unknown_outgoing": len(outgoing),
        "unknown_more": len(shown) - limit if len(shown) > limit else 0,
        "unknown_more_url": _unknown_url(request, side, limit + SHOW_STEP),
        "unknown_all_url": _unknown_url(request, ""),
        "unknown_in_url": _unknown_url(request, "bij"),
        "unknown_out_url": _unknown_url(request, "af"),
        # Opened by a tab or Toon meer, or coming back from an action there.
        "unknown_open": "kant" in request.GET or "toon" in request.GET,
    }


def _tell_unknown_columns(request, names: list[str]):
    """A CSV column Huismus doesn't know is read past, and named (CLAUDE.md
    rule 6; product-owner agent 2026-12-01)."""
    if not names:
        return
    if len(names) == 1:
        text = _('Huismus kent de kolom "%(name)s" niet en las hem niet.') % {"name": names[0]}
    else:
        quoted = ", ".join(f'"{name}"' for name in names)
        text = _("Huismus kent de kolommen %(names)s niet en las ze niet.") % {"names": quoted}
    messages.warning(request, text)


@login_required
def statement_page(request):
    error = None
    if request.method == "POST":
        upload = request.FILES.get("bestand")
        if upload is None:
            error = NOT_A_STATEMENT
        elif upload.size > MAX_UPLOAD_BYTES:
            error = TOO_BIG
        else:
            try:
                result = reading.read_statement(upload.name, upload.read())
            except reading.UnzippedTooBigError:
                error = _(
                    "Deze zip is uitgepakt groter dan %(max_mb)s MB, te groot om in te "
                    "lezen. Kies bij je bank een kortere periode."
                ) % {"max_mb": reading.MAX_UNZIPPED_BYTES // 1024**2}
            except ing_csv.MissingColumnError as exc:
                error = _(
                    'In dit CSV-bestand van ING mist de kolom "%(column)s". Download het '
                    "opnieuw in Mijn ING als kommagescheiden CSV."
                ) % {"column": exc.column}
            except ing_csv.RowError as exc:
                error = _(
                    "Regel %(n)s van dit CSV-bestand kan Huismus niet lezen: de datum, het "
                    "bedrag of Af Bij staat er anders in dan ING het geeft. Download het "
                    "opnieuw in Mijn ING en lees het in zonder het eerst te openen."
                ) % {"n": exc.line}
            except StatementReadError:
                error = NOT_A_STATEMENT
            else:
                _tell_unknown_columns(request, result.unknown_columns)
                if result.statement is None:
                    if result.balances_added:
                        nothing_new = _(
                            "Niets nieuws: alle betalingen in dit bestand waren al ingelezen. "
                            "Het saldo is bijgewerkt."
                        )
                    else:
                        nothing_new = _(
                            "Niets nieuws: alle betalingen in dit bestand waren al ingelezen."
                        )
                    messages.info(request, nothing_new)
                    return redirect("bank:statement")
                return redirect(f"{reverse('bank:statement')}?afschrift={result.statement.pk}")

    # ?afschrift= is where reading a file redirects to: then the page opens
    # with its summary. Without it, the latest statement's bookings show,
    # without a summary.
    statement = None
    requested = request.GET.get("afschrift", "")
    if requested.isdigit():
        statement = BankStatement.objects.filter(pk=requested).first()
    if statement is None:
        statement = BankStatement.objects.first()

    to_do, unknown = to_do_and_unknown()
    booked = booked_lines(statement)
    to_do_pks = {item.line.pk for item in to_do}
    waiting_here = sum(1 for item in to_do if statement and item.line.statement_id == statement.pk)
    summary = summary_text(statement.summary, waiting_here) if statement and requested else ""
    if summary:
        left_out = len(hidden_lines(statement, to_do_pks))
        if left_out:
            summary += " " + ngettext(
                "De andere regel van je privérekening laat Huismus buiten je boekhouding.",
                "De andere %(count)s regels van je privérekening laat Huismus buiten je "
                "boekhouding.",
                left_out,
            ) % {"count": left_out}
    private = private_ibans()
    return render(
        request,
        "bank/statement.html",
        {
            "nav_section": "bank",
            "shows_vat": _shows_vat(),
            "error": error,
            "statement": statement,
            "summary": summary,
            "report": _report(statement, to_do_pks),
            # The latest balance per account, whatever statement is shown
            # (product-owner agent 2026-11-27, point 1).
            "balances": [
                {
                    "balance": b,
                    "iban": _grouped(b.account_iban),
                    "raw_iban": b.account_iban,
                }
                for b in balances.latest()
            ],
            "private_accounts": [
                {"iban": _grouped(iban), "raw_iban": iban} for iban in sorted(private)
            ],
            "gap_notices": gap_notices(),
            "ledger_notices": ledger_notices(),
            "booked": booked,
            "to_do": to_do,
            "skipped_count": BankTransaction.objects.filter(state=State.SKIPPED)
            .exclude(account_iban__in=private)
            .count(),
            "here": request.get_full_path(),
            **_unknown_view(request, unknown),
        },
    )


@login_required
def skipped_page(request):
    return render(
        request,
        "bank/skipped.html",
        {
            "nav_section": "bank",
            "shows_vat": _shows_vat(),
            "lines": BankTransaction.objects.filter(state=State.SKIPPED)
            .exclude(account_iban__in=private_ibans())
            .order_by("-booked_on"),
            "here": request.get_full_path(),
        },
    )


def _back(request):
    target = request.POST.get("terug", "")
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect("bank:statement")


def _back_to_statement_of(request, line):
    """Back where the user was, but on the statement the line is on: Geboekt
    and the tiles show one statement, and a line from Niet herkend can be
    on an older one. Otherwise a line just booked seems to vanish (#160)."""
    target = request.POST.get("terug", "")
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        target = reverse("bank:statement")
    parts = urlsplit(target)
    shown = dict(parse_qsl(parts.query)).get("afschrift")
    latest = BankStatement.objects.values_list("pk", flat=True).first()
    if parts.path != reverse("bank:statement") or str(line.statement_id) == (shown or str(latest)):
        return redirect(target)
    query = [(k, v) for k, v in parse_qsl(parts.query) if k != "afschrift"]
    query.append(("afschrift", str(line.statement_id)))
    return redirect(urlunsplit(parts._replace(query=urlencode(query))))


def _line(pk):
    return get_object_or_404(BankTransaction, pk=pk)


@login_required
@require_POST
def confirm(request, pk):
    line = _line(pk)
    if line.state == State.PROPOSED and line.proposed_expense_id:
        _link(request, line, line.proposed_expense)
    elif line.state == State.PROPOSED and line.proposed_document_id:
        _book(request, line, line.proposed_document)
    elif line.state in (State.PROPOSED, State.OPEN) and not line.is_outgoing:
        # A proposal for several stores no invoice (#255): ask matching
        # again. The page's Bevestigen posts them to `book`; this is for an
        # old form or another tab.
        found = match(reading.as_statement_line(line), reading.open_invoices())
        if found.several:
            _book_several(
                request, line, Document.objects.filter(pk__in=[i.pk for i in found.several])
            )
        else:
            messages.error(request, _("Kies een factuur."))
    return _back_to_statement_of(request, line)


@login_required
@require_POST
def book(request, pk):
    line = _line(pk)
    if line.is_outgoing:
        expense_pk = request.POST.get("uitgave", "")
        expense = Expense.objects.filter(pk=expense_pk if expense_pk.isdigit() else None).first()
        if expense is None:
            messages.error(request, _("Kies een uitgave."))
        else:
            _link(request, line, expense)
        return _back_to_statement_of(request, line)
    # One from the list, or several ticked under Meer facturen tegelijk (#255).
    given = request.POST.getlist("factuur")
    pks = {pk for pk in given if pk.isdigit()}
    invoices = list(Document.objects.filter(pk__in=pks, kind="invoice", status="issued"))
    if not invoices or len(invoices) != len(set(given)):
        messages.error(request, _("Kies een factuur."))
    elif len(invoices) == 1:
        _book(request, line, invoices[0])
    else:
        _book_several(request, line, invoices)
    return _back_to_statement_of(request, line)


def _book_several(request, line, invoices):
    try:
        booked = reading.book_several(line, invoices)
    except reading.BookingRefused:
        # Booked meanwhile, or one of them has nothing open any more.
        messages.error(
            request, _("Dit kan niet meer: de bijschrijving of een van de facturen is al geboekt.")
        )
        return
    count = len(booked.parts)
    said = [
        ngettext("Geboekt op %(count)s factuur.", "Geboekt op %(count)s facturen.", count)
        % {"count": count}
    ]
    if booked.difference_cents > 0:
        said.append(
            _("%(amount)s meer dan er samen open staat.")
            % {"amount": money(booked.difference_cents)}
        )
    elif booked.difference_cents < 0:
        said.append(
            _(
                "%(amount)s minder dan er samen open staat. "
                "De rest blijft open op factuur %(number)s."
            )
            % {"amount": money(-booked.difference_cents), "number": booked.parts[-1][0].number}
        )
    if booked.not_reached:
        said.append(
            _("Het bedrag was op voor factuur %(numbers)s; die blijft open.")
            % {"numbers": and_list(i.number for i in booked.not_reached)}
        )
    messages.success(request, " ".join(said))


def _book(request, line, invoice):
    try:
        reading.book(line, invoice)
    except reading.BookingRefused:
        # Booked meanwhile (another tab, a double click).
        messages.error(request, _("Deze bijschrijving is al geboekt."))
        return
    messages.success(
        request, _("Betaling geboekt op factuur %(number)s.") % {"number": invoice.number}
    )


def _link(request, line, expense):
    try:
        reading.link_expense(line, expense)
    except reading.BookingRefused:
        # Linked meanwhile (another tab, a double click), the expense has
        # its bank line already, or nothing is open on it any more (#398).
        messages.error(request, _("Deze afschrijving of uitgave is al geboekt."))
        return
    messages.success(request, _("Afschrijving geboekt bij de uitgave."))


@login_required
@require_POST
def undo(request, pk):
    line = _line(pk)
    # Read before undo: afterwards the line waits again.
    without_link = line.is_marked
    several = [p.document for p in line.invoice_payments]
    try:
        reading.undo(line)
    except reading.BookingRefused:
        messages.error(request, _("Deze betaling was al teruggedraaid."))
        return _back(request)
    if without_link:
        messages.success(request, _("Teruggedraaid. De betaling wacht weer op je."))
    elif line.is_outgoing:
        messages.success(
            request,
            _(
                "Koppeling teruggedraaid. De uitgave blijft staan en de afschrijving "
                "staat weer bij Te doen."
            ),
        )
    elif len(several) > 1:
        # One transfer for several invoices (#255): from an invoice's page,
        # the others; from Bank, all of them.
        here = request.POST.get("vanaf_factuur", "")
        others = [d.number for d in several if str(d.pk) != here]
        messages.success(
            request,
            _(
                "Betalingen teruggedraaid, ook op factuur %(numbers)s. "
                "De bijschrijving staat weer bij Te doen."
            )
            % {"numbers": and_list(others)},
        )
    else:
        messages.success(request, _("Betaling teruggedraaid. Hij staat weer bij Te doen."))
    return _back(request)


@login_required
@require_POST
def skip(request, pk):
    try:
        reading.skip(_line(pk))
    except reading.BookingRefused:
        pass  # already skipped or booked: nothing left to skip

    return _back(request)


@login_required
@require_POST
def private(request, pk):
    line = _line(pk)
    try:
        reading.mark_private(line)
    except reading.BookingRefused:
        # Booked or made private meanwhile (another tab, a double click).
        messages.error(request, _("Deze regel was al verwerkt."))
        return _back(request)
    if line.is_outgoing:
        messages.success(request, _("Afschrijving geboekt als privé-opname."))
    else:
        messages.success(request, _("Bijschrijving geboekt als privéstorting."))
    return _back_to_statement_of(request, line)


@login_required
@require_POST
def vat(request, pk):
    """VAT paid to or received from the Belastingdienst (#110)."""
    line = _line(pk)
    try:
        reading.mark_vat(line)
    except reading.BookingRefused:
        messages.error(request, _("Deze regel was al verwerkt."))
        return _back(request)
    if line.is_outgoing:
        messages.success(
            request,
            _("Geboekt als betaalde btw. Het bedrag gaat af van Btw te betalen op je balans."),
        )
    else:
        messages.success(
            request,
            _("Geboekt als btw die je terugkreeg. Je ziet het bij Btw te betalen op je balans."),
        )
    return _back_to_statement_of(request, line)


@login_required
def loan(request, pk):
    """Lening (#110, design ronde-110-aanvullen): money borrowed, or paid
    back with interest. `reken` only counts again (HTMX). Without a loan
    yet: add it first, and come back here."""
    line = _line(pk)
    if not Loan.objects.exists():
        return redirect(f"{reverse('reports:loan_add')}?regel={line.pk}")
    if line.state not in WAITING or line.account_iban in private_ibans():
        messages.error(request, _("Deze regel was al verwerkt."))
        return redirect("bank:statement")
    # Just added for this line: that one is chosen.
    added = Loan.objects.filter(pk=int_param(request.GET, "lening") or 0).first()
    form = LoanLineForm(request.POST or None, line=line, chosen=added)
    if request.method == "POST" and "reken" not in request.POST and form.is_valid():
        chosen = form.cleaned_data["loan"]
        try:
            reading.mark_loan(line, chosen, form.interest)
        except reading.BookingRefused:
            messages.error(request, _("Deze regel was al verwerkt."))
        else:
            messages.success(request, _("Geboekt op %(loan)s.") % {"loan": chosen.name})
        return _back_to_statement_of(request, line)
    return render(request, "bank/loan.html", {"nav_section": "bank", "line": line, "form": form})


@login_required
@require_POST
def restore(request, pk):
    try:
        reading.unskip(_line(pk))
    except reading.BookingRefused:
        pass  # already back: nothing to restore
    return _back(request)


@login_required
def account(request, iban):
    """Rekening <IBAN>: is it a private account (#160, part 3)? One tick, a
    plain POST. Also the account on the invoices can be (the owner,
    2026-12-01): the page then says what that means for customers' payments."""
    iban = clean_iban(iban)
    known = (
        BankTransaction.objects.filter(account_iban=iban).exists()
        or BankBalance.objects.filter(account_iban=iban).exists()
        or PrivateAccount.objects.filter(iban=iban).exists()
    )
    if not known:
        raise Http404
    private = PrivateAccount.objects.filter(iban=iban).exists()
    if request.method == "POST":
        wanted = request.POST.get("privaat") == "on"
        if wanted and not private:
            PrivateAccount.objects.get_or_create(iban=iban)
            messages.success(
                request,
                _(
                    "%(iban)s is nu je privérekening, geen rekening van je zaak. Huismus toont "
                    "er alleen wat bij je facturen of uitgaven past."
                )
                % {"iban": _grouped(iban)},
            )
        elif not wanted and private:
            PrivateAccount.objects.filter(iban=iban).delete()
            messages.success(
                request,
                _("%(iban)s is weer een rekening van je zaak. Alle regels staan weer op Bank.")
                % {"iban": _grouped(iban)},
            )
        return redirect("bank:statement")
    return render(
        request,
        "bank/account.html",
        {
            "nav_section": "bank",
            "iban": _grouped(iban),
            "private": private,
            "on_invoices": iban == business_iban(),
        },
    )
