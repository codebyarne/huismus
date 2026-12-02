# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Lower
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from huismus.bank import reading as bank_reading
from huismus.bank.models import BankTransaction
from huismus.bank.private_accounts import private_ibans
from huismus.core import ordering
from huismus.core.models import Attachment
from huismus.core.sorting import chosen_sort, sort_headers
from huismus.devices import identity as device_identity
from huismus.reports import filing

from . import adding, batch, einvoice, einvoice_expense, inbox, reading
from .forms import (
    ExpenseCategoryForm,
    ExpenseForm,
    ExpenseLineFormSet,
    ExpenseLineFormSetWithEmptyLine,
    NewExpenseReceiptForm,
    ReceiptUploadForm,
)
from .lines import save_lines
from .models import Expense, ExpenseCategory, ExpenseLine
from .receipts import sha256_of

# How many expenses the list shows at first, and how many more each "Meer
# laden" adds.
LIST_PAGE_SIZE = 50


def _int_param(request, name, default=None):
    try:
        return int(request.GET[name])
    except (KeyError, ValueError):
        return default


@login_required
def expense_list(request):
    """Expenses with a year filter (default this year, or "alle"), a
    category filter, search on supplier or description, "Meer laden", and
    the total of everything that matches (not just the rows shown).
    ?nakijken=1 shows only what an AI assistant filled in, of every year."""
    this_year = timezone.localdate().year
    to_check = request.GET.get("nakijken") == "1"
    if request.GET.get("jaar") == "alle" or (to_check and "jaar" not in request.GET):
        year = None
    else:
        year = _int_param(request, "jaar", this_year)
    category_pk = _int_param(request, "categorie")
    query = request.GET.get("q", "").strip()
    shown = max(_int_param(request, "toon", LIST_PAGE_SIZE), LIST_PAGE_SIZE)

    years_with_expenses = {d.year for d in Expense.objects.dates("date", "year")}
    years = sorted(years_with_expenses | {this_year}, reverse=True)

    expenses = Expense.objects.all()
    if to_check:
        expenses = expenses.filter(needs_review=True)
        # What the overview called new to check is seen now.
        reading.seen()
    if year is not None:
        expenses = expenses.filter(date__year=year)
    if category_pk is not None:
        # An expense with a line in this category (huismus-intern/besluiten.md,
        # 2026-11-02). By pk, not a join: a join repeats an expense per
        # matching line, and the sum below would count it twice.
        expenses = expenses.filter(
            pk__in=ExpenseLine.objects.filter(category_id=category_pk).values("expense_id")
        )
    if query:
        in_lines = ExpenseLine.objects.filter(description__icontains=query).values("expense_id")
        expenses = expenses.filter(
            Q(supplier__icontains=query) | Q(description__icontains=query) | Q(pk__in=in_lines)
        )
    total = expenses.count()
    if category_pk is None:
        total_cents = expenses.aggregate(total=Sum("amount_cents"))["total"] or 0
    else:
        # Only the lines in this category, as the year overview counts.
        total_cents = (
            ExpenseLine.objects.filter(category_id=category_pk, expense__in=expenses).aggregate(
                total=Sum("amount_cents")
            )["total"]
            or 0
        )

    sort = chosen_sort(request, EXPENSE_SORT_FIELDS)
    rows = (
        expenses.prefetch_related("lines__category")
        .annotate(has_receipt=Exists(Attachment.objects.filter(expense=OuterRef("pk"))))
        .annotate(shown_cents=_shown_cents(category_pk))
        # Paid from a private account counts as paid privately (#160, part 3).
        .annotate(bank_iban=F("bank_transaction__account_iban"))
        .order_by(*_expense_order(sort))[:shown]
    )
    params = {
        "q": query,
        "jaar": year or "alle",
        "categorie": category_pk or "",
        "nakijken": "1" if to_check else "",
        "sorteer": sort,
    }

    def sort_url(value):
        return "?" + urlencode({k: v for k, v in {**params, "sorteer": value}.items() if v})

    more_url = None
    if total > shown:
        more_url = "?" + urlencode(
            {k: v for k, v in {**params, "toon": shown + LIST_PAGE_SIZE}.items() if v}
        )
    return render(
        request,
        "expenses/list.html",
        {
            "expenses": rows,
            "private_ibans": private_ibans(),
            "total": total,
            "total_cents": total_cents,
            "more_url": more_url,
            "sort": sort_headers(sort, EXPENSE_SORT_FIELDS, sort_url),
            "sorted_by": sort,
            "query": query,
            "year": year,
            "years": years,
            "category_pk": category_pk,
            "categories": ExpenseCategory.objects.all(),
            "has_any": Expense.objects.exists(),
            # "Bonnetjes (3)" once the receipts folder is on or the tray
            # holds something (huismus-intern/besluiten.md, 2026-11-05).
            "tray_count": Attachment.objects.in_tray().count(),
            "receipts_folder_on": inbox.is_on(),
            "to_check": to_check,
            # "Verwerken (24)": the whole stack, whatever the filters
            # (huismus/expenses/batch.py).
            "process_count": batch.count(),
        },
    )


# Attachment.source of an e-invoice chosen on Nieuwe uitgave.
EINVOICE_UPLOAD = "e-factuur-gekozen"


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
    if request.method == "POST":
        form = ExpenseForm(request.POST, instance=instance, show_private=show_private)
        formset = ExpenseLineFormSet(request.POST, instance=instance, prefix="lines")
        receipt_form = NewExpenseReceiptForm(request.POST, request.FILES) if upload else None
    elif bank_line is not None:
        form = ExpenseForm(
            instance=instance,
            show_private=show_private,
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
        form = ExpenseForm(instance=instance, show_private=show_private)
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
        save_lines(saved, formset.line_inputs())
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


def _chose_einvoice(receipt_form) -> bool:
    """An .xml in the receipt field: an e-invoice, whatever else was typed
    (#378; product-owner 2026-12-01)."""
    if not receipt_form.is_bound or not receipt_form.is_valid():
        return False
    uploaded = receipt_form.cleaned_data["file"]
    return bool(uploaded) and einvoice.is_xml(uploaded.name)


def _typed(form, formset) -> bool:
    """Whether the user filled in anything besides the receipt: a field
    that differs from how the page came (the date aside, which the user
    fills in for the browser without JS)."""
    return any(name != "date" for name in form.changed_data) or formset.has_changed()


def _from_einvoice(request, form, formset, uploaded):
    """The e-invoice into the tray and read: on to Verwerken at the expense
    Huismus made, or at the .xml with the reason it couldn't. The fields
    typed on the page are not saved: the e-invoice wins."""
    item = einvoice_expense.take_in(uploaded, source=EINVOICE_UPLOAD)
    if item is None:
        messages.error(request, str(adding.RECEIPT_GONE))
        return redirect("expenses:list")
    if _typed(form, formset):
        messages.info(request, _("Wat je zelf invulde, is niet bewaard."))
    return redirect(item.url())


class BankLineGone(Exception):
    """The bank line no longer waits: linked or skipped meanwhile (another tab)."""


def _bank_line(request):
    """Uitgave maken from Bank (#257): ?afschrijving=<pk>, a line going out
    that still waits. None without the parameter; BankLineGone when it no
    longer waits."""
    pk = request.GET.get("afschrijving", "")
    if not pk:
        return None
    waiting = BankTransaction.objects.waiting().filter(amount_cents__lt=0)
    line = waiting.filter(pk=pk).first() if pk.isdigit() else None
    if line is None:
        raise BankLineGone()
    return line


def _bank_url(request) -> str:
    """Where Uitgave maken came from on Bank (the same tab), or Bank."""
    target = request.GET.get("terug", "")
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return reverse("bank:statement")


def _back_to_bank(request):
    return redirect(_bank_url(request))


def _expense_form(request, expense):
    """The new and edit page: the expense and its lines."""
    # "Uitgave maken" from the tray used to open this page with
    # ?bonnetje=<pk>; it is Verwerken now (huismus/expenses/process_views.py).
    if expense is None and request.GET.get("bonnetje", "").isdigit():
        return redirect(batch.Item(batch.RECEIPT, int(request.GET["bonnetje"])).url())
    try:
        bank_line = _bank_line(request) if expense is None else None
    except BankLineGone:
        messages.error(request, _("Deze afschrijving is al geboekt."))
        return _back_to_bank(request)
    # A new expense's amount 0 lasts only until save_lines(), in the same
    # transaction, sets the sum of its lines.
    instance = expense or Expense(amount_cents=0)
    # The stack as it was, before saving takes this one out of it.
    stack = batch.items()
    current = batch.Item(batch.EXPENSE, expense.pk) if expense else None
    # A new expense takes its receipt along in the same form. An existing
    # one has the Bonnetjes section with its own upload (receipt_upload).
    form, formset, new_receipt_form = bind_forms(
        request, instance, upload=expense is None, bank_line=bank_line
    )
    on_road = expense is None and device_identity.is_viewer()
    if new_receipt_form and bank_line is None and _chose_einvoice(new_receipt_form):
        if on_road:
            # An e-invoice goes to Verwerken, which is the main device's.
            new_receipt_form.add_error("file", _("Een e-factuur lees je in op je hoofdapparaat."))
        else:
            return _from_einvoice(request, form, formset, new_receipt_form.cleaned_data["file"])
    # Before saving: a change to what a recorded VAT return counted needs
    # "Toch opslaan" (issue #377). Read before all_valid(): validating puts
    # the new date on the expense.
    before = filing.counted(expense)
    valid = request.method == "POST" and all_valid(form, formset, new_receipt_form)
    closed = valid and filing.needs_confirmation(
        before,
        (form.cleaned_data["date"], formset.counted()),
        confirmed="toch_opslaan" in request.POST,
    )
    valid = valid and not closed
    if valid and bank_line:
        # Saved and linked in one transaction: never an expense the line
        # then misses, nor a second expense for one line.
        try:
            with transaction.atomic():
                saved = save_expense(form, formset, receipt_form=new_receipt_form)
                bank_reading.link_expense(bank_line, saved)
        except ValueError:
            messages.error(request, _("Deze afschrijving is al geboekt."))
            return _back_to_bank(request)
        messages.success(request, _("Uitgave bewaard. De afschrijving staat nu bij Geboekt."))
        return _back_to_bank(request)
    if valid and on_road and "regel_toevoegen" in request.POST:
        # Without JS "Regel toevoegen" saves and reopens the expense with an
        # empty line (?regel=1). On a viewer saving makes the item, which
        # never changes and opens read-only (step 5): it would go with the
        # lines so far. So here the page comes back with an empty line
        # added, and nothing is saved yet.
        form, formset, new_receipt_form = _with_empty_line(request, instance)
        valid = False
    if valid and on_road:
        return _saved_on_the_road(
            request, save_expense(form, formset, receipt_form=new_receipt_form)
        )
    if valid:
        saved = save_expense(form, formset, receipt_form=new_receipt_form)
        if "klopt" in request.POST and current is not None:
            # "Klopt" in the notice saves the form too, so nothing the user
            # just changed is lost; then on to the next one in Verwerken.
            messages.success(request, _("Uitgave nagekeken."))
            return redirect(_next_in_stack(current, stack))
        messages.success(request, _("Uitgave opgeslagen."))
        url = reverse("expenses:edit", kwargs={"pk": saved.pk})
        # "Regel toevoegen" (form.html) is a submit button named
        # regel_toevoegen. With JS, app.js adds the line on the spot and
        # nothing is sent; without JS it saves, and ?regel=1 brings the page
        # back with an empty line (ExpenseLineFormSetWithEmptyLine).
        if "regel_toevoegen" in request.POST:
            url += "?regel=1"
        return redirect(url)
    # Not saved: the change touches a recorded return ("Toch opslaan").
    # Else, on an expense in a recorded period, a quiet notice at the top
    # (by before[0]: expense.date may hold the new date by now).
    in_filing = closed or (expense and filing.filing_covering(before[0]))
    context = {
        "form": form,
        "formset": formset,
        "expense": expense,
        "filing_warning": bool(closed),
        "filing_name": (
            filing.filing_name(in_filing, today=timezone.localdate()) if in_filing else ""
        ),
        "bank_line": bank_line,
        "bank_back_url": _bank_url(request) if bank_line else "",
        # The bank line this expense was paid with, for "Afgeschreven op".
        "paid_with": getattr(expense, "bank_transaction", None),
        "new_receipt_form": new_receipt_form,
        # A browser doesn't keep a chosen file when the page comes back
        # with an error, so a valid receipt has to be chosen again.
        "choose_receipt_again": bool(
            new_receipt_form
            and new_receipt_form.is_bound
            and not new_receipt_form.errors
            and request.FILES.get("receipt-file")
        ),
    }
    if expense:
        context["receipt_form"] = ReceiptUploadForm()
        # "Huismus las dit bonnetje met Mistral." (SPEC.md M20, part 3): the
        # service it was read with then, not the one in the settings now.
        context["read_by"] = reading.read_by(expense)
        context["new_categories"] = reading.new_categories(expense)
        context.update(einvoice_expense.notice(expense))
        # The receipts, an e-invoice's .xml after its PDF (#378).
        context["attachments"] = sorted(expense.attachments.all(), key=lambda a: a.is_xml)
    # "Hierna nog 2." and "Overslaan": the next in Verwerken, without saving.
    if expense and expense.needs_review:
        skip_to = batch.next_item(current, stack)
        context["skip_to"] = skip_to.url() if skip_to else None
        context["left_after"] = len(stack) - 1
    return render(request, "expenses/form.html", context)


def _with_empty_line(request, instance):
    data = request.POST.copy()
    data["lines-TOTAL_FORMS"] = str(int(data.get("lines-TOTAL_FORMS") or 0) + 1)
    form = ExpenseForm(data, instance=instance, show_private=True)
    formset = ExpenseLineFormSet(data, instance=instance, prefix="lines")
    return form, formset, NewExpenseReceiptForm(data, request.FILES)


def _saved_on_the_road(request, saved):
    """A new expense on a viewer (issue #74, step 5; design O01, O01b):
    an item for the main device, sent at once in the background."""
    from huismus.devices import outbox, sync
    from huismus.devices import state as device_state

    outbox.add_expense(saved)
    if not sync.busy():
        sync.run_in_background(sync.viewer_round)
    if device_state.load().offline:
        messages.success(request, _("Uitgave bewaard. Hij gaat mee zodra je online bent."))
    else:
        messages.success(request, _("Uitgave opgeslagen."))
    return redirect("expenses:list")


def _next_in_stack(current, stack, done: int = 1) -> str:
    """Where "Klopt" goes: the next one in Verwerken, or after the last one
    Verwerken's "Niets meer te verwerken."."""
    following = batch.next_item(current, stack)
    return following.url(done) if following else reverse("expenses:process")


# What a column of the expense list sorts on. Not the category: an expense
# can have lines in several.
EXPENSE_SORT_FIELDS = {
    "datum": F("date"),
    "leverancier": Lower("supplier"),
    "bedrag": F("shown_cents"),
}


def _expense_order(sort):
    """The list's own order (newest first), or the chosen column first with
    the newest first among equals."""
    if not sort:
        return ["-date", "-pk"]
    field = EXPENSE_SORT_FIELDS[sort.removeprefix("-")]
    chosen = field.desc() if sort.startswith("-") else field.asc()
    return [chosen, "-pk"] if sort.removeprefix("-") == "datum" else [chosen, "-date", "-pk"]


def _shown_cents(category_pk):
    """The amount a row of the list shows: the whole expense, or with a
    category filter only its lines in that category, so the rows add up to
    the total below them (huismus-intern/besluiten.md, 2026-11-02)."""
    if category_pk is None:
        return F("amount_cents")
    in_category = (
        ExpenseLine.objects.filter(expense=OuterRef("pk"), category_id=category_pk)
        .values("expense")
        .annotate(total=Sum("amount_cents"))
        .values("total")
    )
    return Subquery(in_category)


@login_required
def expense_create(request):
    return _expense_form(request, None)


@login_required
def expense_edit(request, pk):
    return _expense_form(request, get_object_or_404(Expense, pk=pk))


@login_required
def expense_delete(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == "POST":
        adding.delete_expense(expense)
        messages.success(request, _("Uitgave verwijderd."))
    return redirect("expenses:list")


@login_required
def receipt_upload(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == "POST":
        form = ReceiptUploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded = form.cleaned_data["file"]
            if einvoice.is_xml(uploaded.name):
                # The .xml and its PDFs; the fields stay as they are (#378).
                einvoice_expense.attach_to(expense, uploaded)
            else:
                Attachment.objects.create(
                    expense=expense, file=uploaded, kind="receipt", sha256=sha256_of(uploaded)
                )
            messages.success(request, _("Bonnetje toegevoegd."))
        else:
            # The form's own reason: "Dit bonnetje is groter dan 10 MB. …"
            messages.error(request, form.errors["file"][0])
    if request.POST.get("verwerken") and expense.needs_review:
        # From Verwerken ("Geen bonnetje bij deze uitgave."): back there.
        done = _int_param_post(request, "klaar")
        return redirect(batch.Item(batch.EXPENSE, expense.pk).url(done))
    return redirect("expenses:edit", pk=expense.pk)


def _int_param_post(request, name) -> int:
    try:
        return max(int(request.POST.get(name, 0)), 0)
    except ValueError:
        return 0


@login_required
def receipt_delete(request, pk, attachment_pk):
    expense = get_object_or_404(Expense, pk=pk)
    attachment = get_object_or_404(Attachment, pk=attachment_pk, expense=expense)
    if request.method == "POST":
        # Storage delete first: if it fails, the row (and the file) stay
        # around to try again, rather than losing track of an orphaned
        # file with no Attachment row left pointing at it.
        with transaction.atomic():
            # An e-invoice's PDFs go with it (#378): first, while it has its pk.
            einvoice_expense.remove_pdfs(attachment)
            attachment.file.delete(save=False)
            attachment.delete()
        messages.success(request, _("Bonnetje verwijderd."))
    return redirect("expenses:edit", pk=expense.pk)


def _render_categories(request, *, new_form=None, editing=None, edit_form=None):
    """The categories page. `editing` is the category shown as an inline form
    (from ?bewerk=<pk>, or after a failed save with its errors)."""
    # order_by() by hand: Django drops Meta.ordering from a query with a
    # GROUP BY (the count), and the list then followed the ids, not the
    # order you set (found with issue #427).
    categories = ExpenseCategory.objects.annotate(
        expense_count=Count("lines__expense", distinct=True)
    ).order_by("sort_order", "name")
    if editing is not None and edit_form is None:
        edit_form = ExpenseCategoryForm(instance=editing)
    return render(
        request,
        "expenses/category_list.html",
        {
            "categories": categories,
            "form": new_form or ExpenseCategoryForm(),
            "editing_pk": editing.pk if editing else None,
            "edit_form": edit_form,
        },
    )


@login_required
def category_list(request):
    if request.method == "POST":
        form = ExpenseCategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _("Categorie aangemaakt."))
            return redirect("expenses:category_list")
        return _render_categories(request, new_form=form)
    editing = None
    if "bewerk" in request.GET:
        editing = ExpenseCategory.objects.filter(pk=_int_param(request, "bewerk")).first()
    return _render_categories(request, editing=editing)


@login_required
def category_edit(request, pk):
    """Saves the inline edit row. A GET (an old link, or no JS) opens the
    list with this category's row in edit mode."""
    category = get_object_or_404(ExpenseCategory, pk=pk)
    if request.method != "POST":
        return redirect(reverse("expenses:category_list") + f"?bewerk={category.pk}")
    form = ExpenseCategoryForm(request.POST, instance=category)
    if form.is_valid():
        form.save()
        messages.success(request, _("Categorie opgeslagen."))
        return redirect("expenses:category_list")
    return _render_categories(request, editing=category, edit_form=form)


@login_required
@require_POST
def category_move(request, pk):
    """An arrow next to the grip, without JS: one place up or down. Back on
    the list at that category, so the next press is right there."""
    category = get_object_or_404(ExpenseCategory, pk=pk)
    step = ordering.STEPS.get(request.POST.get("richting", ""))
    if step is not None:
        adding.move_category(category, step)
    return redirect(reverse("expenses:category_list") + f"#categorie-{category.pk}")


@login_required
@require_POST
def category_order(request):
    """The new order after a drag or an arrow with JS (core/sortable.js).
    409 when it isn't a new order of exactly the categories there are
    (another tab added or deleted one); sortable.js then puts the rows back
    in the stored order and says the order wasn't saved."""
    given = request.POST.getlist("volgorde")
    existing = [str(pk) for pk in ExpenseCategory.objects.values_list("pk", flat=True)]
    if not ordering.same_items(given, existing):
        return HttpResponse(status=409)
    adding.put_categories_in_order([int(pk) for pk in given])
    return HttpResponse(status=204)


@login_required
def category_delete(request, pk):
    category = get_object_or_404(ExpenseCategory, pk=pk)
    if request.method == "POST":
        try:
            adding.delete_category(category)
            messages.success(request, _("Categorie verwijderd."))
        except adding.CategoryInUse as refusal:
            messages.error(request, str(refusal))
    return redirect("expenses:category_list")
