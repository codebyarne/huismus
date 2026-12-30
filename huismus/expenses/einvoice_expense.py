# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An expense to check, made from a supplier's e-invoice (issue #378;
SPEC.md M43; product-owner 2026-12-01). The reading is
huismus/expenses/einvoice.py; this is what Huismus does with it, the way
expenses.reading does with what an AI service read, without any service.

The e-invoice comes in as a receipt in the tray (an .xml Attachment): from
the receipts folder, or chosen on Nieuwe uitgave. fill() then

- makes the expense, marked "Nakijken", with one line per VAT rate, gross
  with its VAT (invariant 7), in exact cents from the file. Through
  lines.create_expense(), not the expense form: a reverse-charge line has
  its rate but no VAT yet, which the form only takes from the user. "Klopt"
  and "Opslaan" then ask for it, as for any line;
- puts its PDFs on it (add_pdfs), or leaves the .xml in the tray with the
  reason on its line: not an e-invoice Huismus can read to the cent, or an
  expense with the same date and amount already there (as
  expenses.reading). Every .xml counts as read at once
  (Attachment.read_at), so an AI service is never sent one.

The .xml is the original (docs/invoice-requirements.md: keep an invoice in
the form you received it in) and is never changed. Wherever it goes onto
an expense, its PDFs go along (add_pdfs): the one inside it, or, with none
or more than one, a readable view Huismus renders, which is then the
receipt (any PDFs inside go along as files). Each such PDF has source
"e-factuur:<pk of the .xml>", so it leaves with its .xml (remove_pdfs).
"""

import logging
from dataclasses import dataclass
from pathlib import PurePosixPath

from django.core.files.base import ContentFile
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone, translation

from huismus.business.models import Settings
from huismus.core.models import Attachment

from . import reading, stack
from .einvoice import REVERSE_CHARGE, NotFilled, SupplierInvoice, read
from .lines import ExpenseLineInput, create_expense
from .models import Expense, VatRate
from .receipts import sha256_of

# Expense.source of an expense made from an e-invoice: reading counts it
# among "n nieuwe uitgaven om na te kijken".
SOURCE = reading.EINVOICE_SOURCE
# Attachment.read_reason when Huismus can't fill an expense from it; reading
# has its sentence.
NOT_FILLED = reading.NOT_EINVOICE

logger = logging.getLogger("huismus.receipts")


@dataclass(frozen=True)
class Outcome:
    expense: Expense | None = None
    reason: str = ""  # why it stayed in the tray
    similar: Expense | None = None
    # The .xml no longer waited in the tray when the expense was to take it:
    # another tab made something of it meanwhile. Nothing was saved.
    taken: bool = False


def _read(attachment: Attachment) -> SupplierInvoice:
    with attachment.file.open("rb") as file:
        return read(file.read())


def pdf_source(xml: Attachment) -> str:
    return f"{SOURCE}:{xml.pk}"


def _lines(invoice: SupplierInvoice) -> list[ExpenseLineInput]:
    return [
        ExpenseLineInput(
            description=group.description,
            amount_cents=group.amount_cents,
            # Reverse charge: the VAT you declare yourself, filled in by you.
            vat_info_cents=None if group.rate in REVERSE_CHARGE else group.vat_cents,
            category=None,
            vat_rate=group.rate,
        )
        for group in invoice.groups
    ]


def _rate_label(rate: str) -> str:
    """As in the Btw column of the view: "verlegd" for reverse charge."""
    if rate in REVERSE_CHARGE:
        return translation.gettext("verlegd")
    return str(VatRate(rate).label)


def readable_pdf(invoice: SupplierInvoice) -> bytes:
    """A PDF that shows the e-invoice: the supplier, number, date, lines,
    VAT per rate and total, as in the file, under a line saying that
    Huismus made it."""
    # In the language of the screen at this moment (product-owner).
    html = render_to_string(
        "expenses/einvoice_pdf.html",
        {
            "invoice": invoice,
            # Each with the rate as the expense page names it.
            "lines": [(item, _rate_label(item.rate)) for item in invoice.lines],
            "groups": [(group, _rate_label(group.rate)) for group in invoice.groups],
        },
    )
    # Imported here: the app for iPhone and iPad has no WeasyPrint (core/abilities.py).
    from weasyprint import HTML

    return HTML(string=html).write_pdf()


def _pdf_files(invoice: SupplierInvoice, xml_name: str) -> list[ContentFile]:
    """The PDFs to go with the .xml, the receipt first. Named after the
    .xml, never after a name inside it."""
    stem = PurePosixPath(xml_name).stem or "e-factuur"
    if len(invoice.pdfs) == 1:
        return [ContentFile(invoice.pdfs[0], name=f"{stem}.pdf")]
    view = ContentFile(readable_pdf(invoice), name=f"{stem}.pdf")
    inside = [
        ContentFile(data, name=f"{stem}-{number}.pdf")
        for number, data in enumerate(invoice.pdfs, start=1)
    ]
    return [view, *inside]


def add_pdfs(expense: Expense, xml: Attachment, invoice: SupplierInvoice | None = None) -> None:
    """The PDFs of an .xml that is on this expense now, from `invoice` when
    it was read already. Nothing for any other file, or an .xml Huismus
    can't read: that stays on its own, as the original."""
    if not xml.is_xml:
        return
    if invoice is None:
        try:
            invoice = _read(xml)
        except NotFilled:
            return
    for pdf in _pdf_files(invoice, xml.filename):
        Attachment.objects.create(
            expense=expense, file=pdf, kind="receipt", sha256=sha256_of(pdf), source=pdf_source(xml)
        )


def remove_pdfs(xml: Attachment) -> None:
    """The PDFs that came with this .xml go, when it leaves its expense."""
    if not xml.is_xml:
        return
    for pdf in Attachment.objects.filter(source=pdf_source(xml)):
        pdf.file.delete(save=False)
        pdf.delete()


def _mark(receipt: Attachment, outcome: Outcome) -> None:
    """Read: on the expense just made, or in the tray with its reason."""
    Attachment.objects.filter(pk=receipt.pk).update(
        read_at=timezone.now(),
        read_reason="" if outcome.expense else outcome.reason,
        read_similar=outcome.similar,
    )


def invoice_description(invoice: SupplierInvoice) -> str:
    """ "Factuur F-2026-0815": the supplier's number, to find the payment
    at the bank. In the language of the screen at that moment."""
    return translation.gettext("Factuur %(number)s") % {"number": invoice.number}


def _make(invoice: SupplierInvoice, receipt: Attachment) -> Expense | None:
    """The expense with the .xml and its PDFs; None, and nothing saved,
    when the .xml no longer waits in the tray (another tab took it)."""
    with transaction.atomic():
        expense = create_expense(
            _lines(invoice),
            date=invoice.issue_date,
            supplier=invoice.supplier,
            description=invoice_description(invoice),
            source=SOURCE,
            needs_review=True,
            # No form here, so it follows the setting itself (M59).
            paid_privately=Settings.load().only_private_account,
        )
        if not Attachment.objects.in_tray().filter(pk=receipt.pk).update(expense=expense):
            transaction.set_rollback(True)
            return None
        add_pdfs(expense, receipt, invoice)
    return expense


def fill(receipt: Attachment) -> Outcome:
    """An expense to check from this .xml in the tray, or the reason it
    stays there."""
    try:
        invoice = _read(receipt)
    except NotFilled as error:
        logger.info("E-factuur %s niet ingevuld: %s", receipt.filename, error)
        outcome = Outcome(reason=NOT_FILLED)
    else:
        similar = (
            Expense.objects.filter(date=invoice.issue_date, amount_cents=invoice.total_cents)
            .order_by("pk")
            .first()
        )
        if similar is not None:
            outcome = Outcome(reason=reading.SIMILAR, similar=similar)
        else:
            expense = _make(invoice, receipt)
            if expense is None:
                return Outcome(taken=True)
            outcome = Outcome(expense=expense)
    _mark(receipt, outcome)
    return outcome


def fill_if_einvoice(receipt: Attachment) -> Outcome | None:
    """fill() for an .xml that the receipts folder just brought into the
    tray; None for any other file. In the administration's language: no
    screen is there to take it from."""
    if not receipt.is_xml:
        return None
    with translation.override(Settings.load().default_language):
        return fill(receipt)


def attach_to(expense: Expense, uploaded) -> None:
    """An .xml chosen on an expense there is: the .xml and its PDFs. The
    expense's fields stay as they are."""
    with transaction.atomic():
        xml = Attachment.objects.create(
            expense=expense, file=uploaded, kind="receipt", sha256=sha256_of(uploaded)
        )
        add_pdfs(expense, xml)


def take_in(uploaded, source: str) -> stack.Item | None:
    """An .xml chosen on Nieuwe uitgave or on the phone: into the tray and
    filled in. Where Verwerken opens: at the expense Huismus made, or at
    the .xml with its reason; None when another tab took it meanwhile."""
    receipt = Attachment.objects.create(
        file=uploaded, kind="receipt", sha256=sha256_of(uploaded), source=source
    )
    outcome = fill(receipt)
    if outcome.taken:
        return None
    if outcome.expense is not None:
        return stack.Item(stack.EXPENSE, outcome.expense.pk)
    return stack.Item(stack.RECEIPT, receipt.pk)


# -- On the page -----------------------------------------------------------------------

REVERSE_HINT_ID = "verlegd-hint"


def receipt_to_show(expense: Expense) -> Attachment | None:
    """The receipt Huismus shows large: the first that isn't an .xml, so the
    PDF of an e-invoice; an .xml only when there is nothing else."""
    receipts = list(expense.attachments.filter(kind="receipt").order_by("pk"))
    return next((r for r in receipts if not r.is_xml), receipts[0] if receipts else None)


def xml_of(expense: Expense) -> Attachment | None:
    """The e-invoice on this expense, for "E-factuur (xml)" below the receipt."""
    return next(
        (a for a in expense.attachments.filter(kind="receipt").order_by("pk") if a.is_xml), None
    )


def mark_reverse_charge_fields(expense: Expense, formset) -> str:
    """The id of the hint "Btw verlegd: …" when this expense came from an
    e-invoice and has a reverse-charge line, without the KOR; its empty VAT
    fields point at it (aria-describedby). "" otherwise."""
    if expense.source != SOURCE or Settings.load().no_vat:
        return ""
    found = False
    for form in formset.forms:
        if form.instance.pk and form.instance.vat_rate in REVERSE_CHARGE:
            form.fields["vat_info_cents"].widget.attrs["aria-describedby"] = REVERSE_HINT_ID
            found = True
    return REVERSE_HINT_ID if found else ""


def notice(expense: Expense) -> dict:
    """What the notice on an expense to check says of an e-invoice, on its
    page and in Verwerken (expenses/_read_notice.html): the supplier, its
    last full stop left to the sentence ("… van Hosting B.V. Kies …"), and
    whether a line still needs its category. Empty for other expenses."""
    if expense.source != SOURCE:
        return {}
    return {
        "einvoice_supplier": expense.supplier.rstrip("."),
        "needs_category": expense.lines.filter(category=None).exists(),
    }
