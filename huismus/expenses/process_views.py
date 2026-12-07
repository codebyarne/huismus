# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verwerken (`/uitgaven/verwerken/`; huismus-intern/besluiten.md, 2026-11-06,
"Verwerken: één stapel, het bonnetje groot naast de velden"): the stack of
huismus/expenses/stack.py one at a time, the receipt large beside the
expense's fields and "3 van 24" at the top.

An expense to check has its own fields and "Klopt"; a receipt from the tray
the empty fields of a new expense and "Opslaan", which puts the receipt on
it. Both save through the expense page's own forms (editing.save_expense) and
go on to the next one; "Overslaan" goes there without saving. Every form is
a plain POST: `klaar`, the number done in this round, is a hidden field."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from huismus.core import help
from huismus.core.models import Attachment
from huismus.reports import filing

from . import einvoice_expense, reading, stack
from .attach_views import attached_notice
from .editing import TrayReceiptGone, all_valid, bind_forms, filing_notice, save_expense
from .forms import ExpenseLineFormSet, ReceiptUploadForm
from .models import Expense


def _done(request) -> int:
    """`klaar` from the link or the form: how many were done in this round."""
    value = request.POST.get("klaar") if request.method == "POST" else request.GET.get("klaar")
    try:
        return max(int(value or 0), 0)
    except ValueError:
        return 0


def _start(done: int = 0) -> str:
    url = reverse("expenses:process")
    return f"{url}?klaar={done}" if done else url


@login_required
def process(request):
    """The top of the stack, or "Niets meer te verwerken." when it is empty."""
    waiting = stack.items()
    if waiting:
        return redirect(waiting[0].url(_done(request)))
    # Opening Verwerken makes the overview's "nieuwe uitgaven" seen.
    reading.mark_seen()
    return render(request, "expenses/process.html", {"empty": True, **attached_notice(request)})


def _one_more_line(request, instance):
    """ "Regel toevoegen" without JS: the same page with what was typed and
    one empty line more, saving nothing (app.js adds it on the spot)."""
    data = request.POST.copy()
    count = int(data.get("lines-TOTAL_FORMS") or 0)
    data["lines-TOTAL_FORMS"] = str(count + 1)
    # The new line starts with the category of the line above it.
    for field in ("category", "new_category"):
        data[f"lines-{count}-{field}"] = data.get(f"lines-{count - 1}-{field}", "")
    return ExpenseLineFormSet(data, instance=instance, prefix="lines")


def _einvoice_context(expense, tray_receipt) -> dict:
    """What Verwerken shows of an e-invoice (#378): the supplier for the
    notice, whether a line still needs its category, and the .xml to show
    below the receipt (of the expense, or the receipt from the tray itself)."""
    if expense is None:
        return {"einvoice_xml": tray_receipt if tray_receipt.is_xml else None}
    return {
        **einvoice_expense.notice(expense),
        "einvoice_xml": einvoice_expense.xml_of(expense),
    }


@login_required
def process_item(request, kind, pk):
    if kind not in (stack.EXPENSE, stack.RECEIPT):
        raise Http404
    reading.mark_seen()
    done = _done(request)
    waiting = stack.items()
    current = stack.Item(kind, pk)
    receipt_state = {}
    if kind == stack.EXPENSE:
        expense = Expense.objects.filter(pk=pk, needs_review=True).first()
        if expense is None:
            # Checked meanwhile, in another tab or on its own page.
            return redirect(_start(done))
        instance, tray_receipt = expense, None
        receipt = einvoice_expense.receipt_to_show(expense)
    else:
        expense = None
        tray_receipt = Attachment.objects.in_tray().filter(pk=pk).first()
        if tray_receipt is None:
            messages.error(
                request, _("Dit bonnetje staat niet meer bij de bonnetjes zonder uitgave.")
            )
            return redirect(_start(done))
        # A new expense's amount 0 lasts only until save_lines() sets it.
        instance, receipt = Expense(amount_cents=0), tray_receipt
        # The tray's own line: "Niet gelezen: …" or "Huismus leest dit bonnetje…".
        receipt_state = {
            "waiting": tray_receipt.read_at is None and reading.active(),
            "reason": reading.reason_sentence(tray_receipt),
        }

    form, formset, _upload = bind_forms(request, instance, upload=False)
    reverse_hint = einvoice_expense.mark_reverse_charge_fields(expense, formset) if expense else ""
    # As on the expense page: a change to what a recorded VAT return
    # counted needs "Toch opslaan" (issue #406). Read before all_valid().
    before = filing.counted(expense)
    closed = None
    if request.method == "POST":
        if "regel_toevoegen" in request.POST:
            formset = _one_more_line(request, instance)
        elif all_valid(form, formset):
            # The recorded return this save must stop for, or None: save.
            closed = filing.needs_confirmation(
                before,
                (form.cleaned_data["date"], formset.counted()),
                confirmed="toch_opslaan" in request.POST,
            )
            if closed is None:
                try:
                    save_expense(form, formset, tray_receipt=tray_receipt)
                except TrayReceiptGone:
                    messages.error(
                        request, _("Dit bonnetje staat niet meer bij de bonnetjes zonder uitgave.")
                    )
                    return redirect(_start(done))
                messages.success(
                    request, _("Uitgave nagekeken.") if expense else _("Uitgave opgeslagen.")
                )
                following = stack.next_item(current, waiting)
                # After the last one: "Niets meer te verwerken.".
                return redirect(
                    following.url(done + 1) if following else reverse("expenses:process")
                )
        # An error, or "Toch opslaan": the same item, the same count.

    position, total = stack.position(current, waiting, done)
    skip_to = stack.next_item(current, waiting)
    return render(
        request,
        "expenses/process.html",
        {
            **attached_notice(request),
            "kind": kind,
            "expense": expense,
            "tray_receipt": tray_receipt,
            "receipt": receipt,
            **receipt_state,
            "form": form,
            "formset": formset,
            **filing_notice(closed, expense, before),
            "done": done,
            "position": position,
            "total": total,
            # Overslaan: the next one, nothing saved, `klaar` the same.
            "skip_to": skip_to.url(done) if skip_to else None,
            "read_by": reading.read_by(expense) if expense else "",
            # An expense from an e-invoice (#378): its own notice, the .xml
            # below the receipt, and the hint at a reverse-charge line.
            **_einvoice_context(expense, tray_receipt),
            "reverse_hint": reverse_hint,
            "reverse_help_url": help.url(
                "uitgaven", "#reverse-charge" if get_language() == "en" else "#btw-verlegd"
            ),
            "new_categories": reading.new_categories(expense) if expense else [],
            # "Geen bonnetje bij deze uitgave.": the expense page's own upload.
            "receipt_form": ReceiptUploadForm() if expense and receipt is None else None,
        },
    )
