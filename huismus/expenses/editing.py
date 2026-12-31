# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The expense form and the one way to save it, shared by every page that
makes or changes an expense: the expense page (views), Verwerken
(process_views) and a photo first (photo_views)."""

from django.db import transaction
from django.utils import timezone

from huismus.bank.models import BankTransaction
from huismus.core.models import Attachment
from huismus.devices import identity as device_identity
from huismus.reports import filing
from huismus.reports.closing import closed_year_of

from . import einvoice_expense, payment
from .forms import (
    ExpenseForm,
    ExpenseLineFormSet,
    ExpenseLineFormSetWithEmptyLine,
    NewExpenseReceiptForm,
)
from .lines import save_lines
from .models import Expense
from .receipts import sha256_of


class TrayReceiptGone(Exception):
    """The receipt from the tray no longer waits for an expense: made into
    an expense or removed meanwhile, in another tab."""


def bind_forms(request, instance, *, upload: bool, bank_line=None):
    """The expense form, its lines and (for a new expense without a receipt
    from the tray) the upload field, bound to the POST or fresh. Shared by
    the expense page and Verwerken (process_views). `bank_line`: Uitgave
    maken from a line going out (#257): date, supplier, description and
    gross amount from the bank; category and VAT left empty, the bank
    doesn't know them (product-owner agent 2026-11-21, ronde 9 point 7)."""
    # Privé betaald, but not for an expense on a bank line or made from one
    # (#160): that money came from the business account.
    on_bank_line = bank_line is not None or (
        instance.pk is not None and BankTransaction.objects.filter(expense=instance).exists()
    )
    show_private = not on_bank_line
    # Nog te betalen (#398): not on a bank line, and not on a viewer, where
    # an expense added on the road is paid (product-owner agent 2026-12-18).
    shown = {
        "show_private": show_private,
        "on_bank_line": on_bank_line,
        "show_to_pay": show_private and not device_identity.is_viewer(),
    }
    if request.method == "POST":
        form = ExpenseForm(request.POST, instance=instance, **shown)
        formset = ExpenseLineFormSet(request.POST, instance=instance, prefix="lines")
        receipt_form = NewExpenseReceiptForm(request.POST, request.FILES) if upload else None
    elif bank_line is not None:
        form = ExpenseForm(
            instance=instance,
            **shown,
            initial={
                "date": bank_line.booked_on,
                "supplier": bank_line.counterparty_name[
                    : Expense._meta.get_field("supplier").max_length
                ],
                "description": bank_line.description,
            },
        )
        formset = ExpenseLineFormSet(
            instance=instance, prefix="lines", initial=[{"amount_cents": bank_line.gross_cents}]
        )
        receipt_form = NewExpenseReceiptForm() if upload else None
    else:
        form = ExpenseForm(instance=instance, **shown)
        formset_class = (
            ExpenseLineFormSetWithEmptyLine if request.GET.get("regel") else ExpenseLineFormSet
        )
        # The empty line starts with the category of the last line.
        last = instance.lines.last() if instance.pk else None
        formset = formset_class(
            instance=instance, prefix="lines", initial=[{"category": last and last.category_id}]
        )
        receipt_form = NewExpenseReceiptForm() if upload else None
    return form, formset, receipt_form


def all_valid(*forms) -> bool:
    """Every form checked, so each shows its own errors."""
    return all([form.is_valid() for form in forms if form is not None])


def save_expense(form, formset, *, receipt_form=None, tray_receipt=None) -> Expense:
    """Saves a valid expense form with its lines, through save_lines(), the
    one place that sets the expense's amount, and with its receipt: an
    uploaded one, or one from the tray. Saving is checking it: "Nakijken"
    goes. TrayReceiptGone, and nothing saved, when the receipt from the
    tray no longer waits."""
    # Not a form field: form.save() saves this same instance.
    form.instance.needs_review = False
    with transaction.atomic():
        saved = form.save()
        # Not a form field: still the amount as stored, until save_lines.
        old_amount_cents = saved.amount_cents
        save_lines(saved, formset.line_inputs())
        if saved.to_pay:
            # The payments stay; a typo fixed keeps it paid (#398, part 2;
            # the formset refused an amount below what was paid).
            payment.follow_amount(saved, old_amount_cents)
        else:
            # Al betaald: paid on its own date, no payments of its own.
            saved.payments.all().delete()
        uploaded = receipt_form and receipt_form.cleaned_data["file"]
        if uploaded:
            Attachment.objects.create(
                expense=saved, file=uploaded, kind="receipt", sha256=sha256_of(uploaded)
            )
        if tray_receipt is not None:
            # Out of the tray, onto the expense. Only if it still waits:
            # two tabs never put it on two expenses. If not, the exception
            # undoes the new expense too.
            taken = Attachment.objects.in_tray().filter(pk=tray_receipt.pk)
            if not taken.update(expense=saved):
                raise TrayReceiptGone()
            # An e-invoice takes its PDFs along (#378).
            einvoice_expense.add_pdfs(saved, tray_receipt)
    return saved


def filing_notice(closed: filing.Stop | None, expense, before) -> dict:
    """What expenses/_filing_notice.html shows: "Toch opslaan" when a save
    stopped for a recorded return or a closed year (`closed`), else a quiet
    notice on an expense in a recorded period. By before[0], the date as saved:
    validating may have put the new date on the expense by now."""
    in_filing = closed.filing if closed else expense and filing.filing_covering(before[0])
    return {
        "filing_warning": bool(closed),
        "closed_year": closed.closed_year if closed else closed_year_of(before[0]),
        "filing_name": (
            filing.filing_name(in_filing, today=timezone.localdate()) if in_filing else ""
        ),
    }
