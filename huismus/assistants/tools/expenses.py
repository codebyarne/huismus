# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools for expenses, their categories and receipts without an expense."""

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.assistants import receipts
from huismus.business.models import Settings
from huismus.core import form_messages
from huismus.core.models import Attachment
from huismus.expenses import adding
from huismus.expenses.forms import ExpenseCategoryForm
from huismus.expenses.models import Expense, ExpenseCategory
from huismus.overview.profile import EXPENSES
from huismus.reports import filing
from huismus.reports.closing import closed_year_of

from .base import ToolError, WithContent, euros_text, iso_date
from .drafts import part_shown

RECEIPT_GONE = adding.RECEIPT_GONE


def _tray_receipts():
    """The receipts that wait for an expense, without an e-invoice (.xml):
    Huismus reads that itself, and never hands one to an AI (#378)."""
    return Attachment.objects.in_tray().without_xml()


def _tray_receipt(pk) -> Attachment:
    """Only a receipt that waits for an expense: every other attachment
    stays closed to the assistant (SPEC.md M16)."""
    try:
        return _tray_receipts().get(pk=int(pk))
    except (TypeError, ValueError, Attachment.DoesNotExist) as error:
        raise ToolError(str(RECEIPT_GONE)) from error


def list_receipts(arguments):
    return {
        # The same rule as the expense form (decision of the owner, 2026-11-05).
        "vat_required": not Settings.load().no_vat,
        "receipts": [
            {
                "id": receipt.pk,
                "name": receipt.filename,
                "received": iso_date(timezone.localdate(receipt.created_at)),
                "type": "pdf" if receipt.is_pdf else "image",
            }
            for receipt in _tray_receipts().order_by("created_at", "pk")
        ],
    }


def read_receipt(arguments):
    receipt = _tray_receipt(arguments.get("id"))
    try:
        reading = receipts.read(receipt)
    except receipts.Unreadable as error:
        raise ToolError(
            _("Huismus kan dit bonnetje niet lezen. Maak de uitgave in Huismus.")
        ) from error
    data = {"id": receipt.pk, "name": receipt.filename, "text": reading.text}
    if reading.pages is not None:
        data["pages"] = reading.pages
    return WithContent(data, reading.images)


def _expense_line(line: dict) -> adding.Line:
    """A line as the expense page takes it. The category by its name, in
    any case: a name that isn't there yet makes a new category when the
    expense is saved, as typing one on the expense page does."""
    return adding.Line(
        description=str(line.get("description") or ""),
        amount=str(line.get("amount", "")),
        vat_info=None if line.get("vat_info") is None else str(line["vat_info"]),
        category=None,
        vat_rate=None if line.get("vat_rate") is None else str(line["vat_rate"]),
        new_category=str(line.get("category") or ""),
        used_for=str(line.get("used_for") or ""),
        # Left out: a changed line keeps its project (#234).
        project=None if line.get("project") is None else str(line["project"]),
    )


def _expense_lines(arguments, *, required: bool) -> list[adding.Line] | None:
    lines = arguments.get("lines")
    if lines is None and not required:
        return None
    if not lines or not all(isinstance(line, dict) for line in lines):
        raise ToolError(_("Vul minstens één regel in met een bedrag."))
    return [_expense_line(line) for line in lines]


def _filed_return(before, after) -> dict:
    """A change to an expense in a period whose VAT return the user
    recorded (issue #377): the answer says so, as the expense page does
    before saving; so for a year they closed (#407). Not refused."""
    if before == after:
        return {}
    answer = {}
    if year := closed_year_of(before[0], after[0]):
        note = _("Je sloot %(year)s al af. Je balans en je winst van dat jaar veranderen hierdoor.")
        answer["closed_year"] = {"year": year, "note": note % {"year": year}}
    found = filing.expense_warning(before, after)
    if not found:
        return answer
    name = filing.filing_name(found, today=timezone.localdate())
    return answer | {
        "filed_return": {
            "period": found.period,
            "note": _(
                "Je deed al aangifte over %(period)s. Door deze wijziging klopt die aangifte "
                "niet meer."
            )
            % {"period": name},
        }
    }


def _expense_answer(expense: Expense, categories_before: set[int]) -> dict:
    lines = list(expense.lines.select_related("category", "project"))
    new = sorted(
        {line.category.name for line in lines if line.category_id not in (None, *categories_before)}
    )
    return {
        "id": expense.pk,
        "date": iso_date(expense.date),
        "supplier": expense.supplier,
        "description": expense.description,
        "lines": [
            {
                "description": line.description,
                "amount": euros_text(line.amount_cents),
                "vat_info": None
                if line.vat_info_cents is None
                else euros_text(line.vat_info_cents),
                "vat_rate": line.vat_rate or None,
                "category": line.category.name if line.category else None,
                "used_for": line.used_for,
                "project": line.project.name if line.project else None,
            }
            for line in lines
        ],
        "amount": euros_text(expense.amount_cents),
        # Made for this expense: the user may want to know.
        "new_categories": new,
        "to_check": expense.needs_review,
        # The page to change it or add the receipt, after Huismus's address.
        "path": reverse("expenses:edit", kwargs={"pk": expense.pk}),
    }


def _category_ids() -> set[int]:
    return set(ExpenseCategory.objects.values_list("pk", flat=True))


def add_expense(arguments):
    """Validates and saves like "Opslaan" on the expense page, through
    expenses.adding, as Huismus does with a receipt it read itself."""
    part_shown(
        EXPENSES,
        _(
            "Uitgaven staat uit bij Instellingen › Menu. "
            "Zet het daar aan om een uitgave of categorie toe te voegen."
        ),
    )
    lines = _expense_lines(arguments, required=True)
    receipt = None
    if arguments.get("receipt_id") is not None:
        receipt = _tray_receipt(arguments["receipt_id"])
    before = _category_ids()
    try:
        saved = adding.add_expense(
            date=arguments.get("date") or timezone.localdate().isoformat(),
            supplier=arguments.get("supplier") or "",
            description=arguments.get("description") or "",
            lines=lines,
            receipt=receipt,
        )
    except adding.NotAdded as error:
        raise ToolError(str(error)) from error
    return {
        **_expense_answer(saved, before),
        **_filed_return(filing.NOTHING, filing.counted(saved)),
        "receipt": _("Het bonnetje zit eraan vast.")
        if receipt
        else _("Een bonnetje voeg je toe in Huismus, bij de uitgave."),
    }


def expense_from(arguments, name="id") -> Expense:
    expense_id = arguments.get(name)
    expense = Expense.objects.filter(pk=expense_id).first() if isinstance(expense_id, int) else None
    if expense is None:
        raise ToolError(_("Deze uitgave bestaat niet in Huismus."))
    return expense


def update_expense(arguments):
    expense = expense_from(arguments)
    lines = _expense_lines(arguments, required=False)
    before = _category_ids()
    counted_before = filing.counted(expense)
    try:
        saved = adding.change_expense(
            expense,
            date=arguments.get("date"),
            supplier=arguments.get("supplier"),
            description=arguments.get("description"),
            lines=lines,
        )
    except adding.NotAdded as error:
        raise ToolError(str(error)) from error
    return {
        **_expense_answer(saved, before),
        **_filed_return(counted_before, filing.counted(saved)),
    }


def attach_receipt(arguments):
    expense = expense_from(arguments, "expense_id")
    receipt = _tray_receipt(arguments.get("receipt_id"))
    try:
        adding.attach_receipt(expense, receipt)
    except adding.NotAdded as error:
        raise ToolError(str(error)) from error
    expense.refresh_from_db()
    # Attaching makes no category: every one of its lines was there before.
    answer = _expense_answer(expense, _category_ids())
    del answer["new_categories"]
    return {**answer, "receipt": receipt.filename}


def delete_expense_tool(arguments):
    expense = expense_from(arguments)
    # Read before deleting: afterwards the expense has no id.
    answer = {
        "id": expense.pk,
        "deleted": True,
        **_filed_return(filing.counted(expense), filing.NOTHING),
    }
    try:
        adding.delete_expense(expense)
    except adding.HasInvestment as error:
        raise ToolError(str(error.message)) from error
    return answer


def category_from(arguments) -> ExpenseCategory:
    category_id = arguments.get("id")
    category = (
        ExpenseCategory.objects.filter(pk=category_id).first()
        if isinstance(category_id, int)
        else None
    )
    if category is None:
        raise ToolError(_("Deze categorie bestaat niet in Huismus."))
    return category


def _save_category(form) -> dict:
    """As the row on Categorieën: ExpenseCategoryForm, a new one goes to
    the bottom."""
    if not form.is_valid():
        raise ToolError(form_messages.as_text(form))
    category = form.save()
    return {
        "id": category.pk,
        "name": category.name,
        "path": reverse("expenses:category_list"),
    }


def add_category(arguments):
    part_shown(
        EXPENSES,
        _(
            "Uitgaven staat uit bij Instellingen › Menu. "
            "Zet het daar aan om een uitgave of categorie toe te voegen."
        ),
    )
    return _save_category(ExpenseCategoryForm({"name": arguments.get("name") or ""}))


def rename_category(arguments):
    category = category_from(arguments)
    form = ExpenseCategoryForm({"name": arguments.get("name") or ""}, instance=category)
    return _save_category(form)


def delete_category_tool(arguments):
    category = category_from(arguments)
    answer = {"id": category.pk, "name": category.name, "deleted": True}
    try:
        adding.delete_category(category)
    except adding.CategoryInUse as refusal:
        raise ToolError(str(refusal)) from refusal
    return answer
