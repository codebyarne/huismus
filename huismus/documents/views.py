# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import uuid
from urllib.parse import urlencode

from django.conf import settings as django_settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Case, Q, When
from django.http import FileResponse, Http404, HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import resolve, reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from huismus.business import smtp
from huismus.business.kor_limit import kor_limit_crossed_by
from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.core import abilities
from huismus.core.query_params import LIST_PAGE_SIZE, int_param, shown_rows
from huismus.core.sorting import chosen_sort, sort_headers, sorted_rows
from huismus.core.templatetags.money import euros
from huismus.devices import copy_pdfs, outbox, road_documents
from huismus.devices import identity as device_identity
from huismus.devices.series import ALL_SERIES, other_devices_sentence, series_filter
from huismus.reports import filing
from huismus.reports.closing import closed_year_of

from . import quote_acceptance, ubl
from .articles import add_article_line, line_values
from .deleting import DeleteError, can_delete_issued, delete_issued
from .detail import contact_changed_since_issue, timeline_events
from .drafts import (
    copy_document,
    create_credit_note,
    deletable_drafts,
    delete_draft,
    document_form,
    line_formset,
    moved_line,
    peek_number_for,
    save_draft,
)
from .editing import lines_in_order, preview_totals, shown_tax_rows
from .forms import (
    RECEIVED_PRIVATELY,
    MailForm,
    PaymentForm,
    attention_options,
    default_attention,
)
from .issuing import IssueError, issue
from .listing import (
    INVOICE_SORT_KEYS,
    INVOICE_TABS,
    QUOTE_SORT_KEYS,
    QUOTE_TABS,
    expiry_hint,
    grouped,
    in_quote_tab,
    in_tab,
    matches_search,
)
from .mailing import (
    MAILABLE_STATUSES,
    attachment,
    default_message,
    default_recipients,
    e_invoice_attachment,
    offered_terms,
    send_document,
)
from .mailing import offers_e_invoice as offers_e_invoice_for
from .models import Article, Document, RecurringInvoice
from .payment_link import payment_link_for
from .payments import record_payment
from .pdf import render_pdf
from .preview import render_preview_html, render_preview_pdf
from .quoting import (
    QuoteError,
    accept_quote,
    convert_to_invoice,
    decline_quote,
    expire_quote,
    send_quote,
)
from .recurring import planned_on, series_of
from .recurring_views import detail_context as recurring_detail_context
from .recurring_views import make_drafts_and_say_so
from .reminders import sent_reminders
from .reopening import ReopenError, reopen, undo_reopen
from .totals import EXEMPT_ROW, tax_rows


@login_required
def document_list(request):
    """Invoices and credit notes, with tabs, search and a year filter.

    Query parameters (all optional): tab (a slug from INVOICE_TABS), q
    (search), jaar (a year; default and "alle": every year, so an imported
    history is all there), reeks (a device's letter, once there is another
    device: devices.series; default "alle") and toon (how many rows to
    show). Drafts have no issue date yet and show in every year.
    """
    make_drafts_and_say_so(request)
    this_year = timezone.localdate().year
    year_param = request.GET.get("jaar", "alle")
    year = None if year_param == "alle" else int_param(request.GET, "jaar", this_year)
    tab_slugs = [slug for slug, _label in INVOICE_TABS]
    tab = request.GET.get("tab") if request.GET.get("tab") in tab_slugs else tab_slugs[0]
    query = request.GET.get("q", "").strip()
    shown = shown_rows(request.GET, LIST_PAGE_SIZE)

    invoices = Document.objects.filter(kind__in=["invoice", "credit_note"])
    years_with_invoices = {d.year for d in invoices.dates("issue_date", "year")}
    years = sorted(years_with_invoices | {this_year}, reverse=True)
    if year is not None:
        invoices = invoices.filter(Q(issue_date__year=year) | Q(issue_date__isnull=True))
    invoices = (
        invoices.with_payment_totals()
        .select_related("contact")
        # Drafts first, then newest first.
        .order_by(Case(When(status="draft", then=0), default=1), "-issue_date", "-number")
    )

    series = series_filter(request.GET.get("reeks"))
    found = [d for d in invoices if matches_search(d, query) and series.keeps(d)]
    rows = grouped([d for d in found if in_tab(d, tab)])
    sort = chosen_sort(request, INVOICE_SORT_KEYS)
    rows = sorted_rows(rows, sort, INVOICE_SORT_KEYS)

    def list_url(**changes):
        params = {
            "tab": tab,
            "q": query,
            "jaar": year or "alle",
            "reeks": series.chosen,
            "sorteer": sort,
            **changes,
        }
        return "?" + urlencode({k: v for k, v in params.items() if v})

    tabs = [
        {
            "slug": slug,
            "label": label,
            "count": sum(1 for d in found if in_tab(d, slug)),
            "url": list_url(tab=slug),
        }
        for slug, label in INVOICE_TABS
    ]
    return render(
        request,
        "documents/list.html",
        {
            "documents": rows[:shown],
            "total": len(rows),
            "more_url": list_url(toon=shown + LIST_PAGE_SIZE) if len(rows) > shown else None,
            "tabs": tabs,
            "tab": tab,
            "query": query,
            "year": year,
            "years": years,
            "number_series": series,
            "all_series": ALL_SERIES,
            "other_devices_sentence": other_devices_sentence() if series.choices else "",
            "has_any": Document.objects.filter(kind__in=["invoice", "credit_note"]).exists(),
            "has_recurring": RecurringInvoice.objects.exists(),
            "has_articles": Article.objects.exists(),
            "sort": sort_headers(
                sort, INVOICE_SORT_KEYS, lambda value: list_url(sorteer=value), own_order="status"
            ),
            "sorted_by": sort,
        },
    )


@login_required
def document_delete(request, pk, kind="invoice"):
    """Deletes a draft (documents.drafts.deletable_drafts); anything else
    is a 404."""
    kinds = ["quote"] if kind == "quote" else ["invoice", "credit_note"]
    document = get_object_or_404(deletable_drafts(), pk=pk, kind__in=kinds)
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    credited_invoice = delete_draft(document)
    messages.success(request, _("Concept verwijderd."))
    if credited_invoice is not None:
        return redirect("documents:edit", pk=credited_invoice.pk)
    return redirect("quotes:list" if kind == "quote" else "documents:list")


@login_required
def document_delete_issued(request, pk):
    """ "Verwijderen" on the last issued invoice (documents.deleting). Only
    by POST, from the confirmation dialog on its page."""
    document = get_object_or_404(Document, pk=pk, kind="invoice", status="issued")
    if request.method != "POST":
        return redirect("documents:edit", pk=document.pk)
    number = document.number
    try:
        delete_issued(document)
    except DeleteError as error:
        messages.error(request, str(error))
        return redirect("documents:edit", pk=document.pk)
    messages.success(
        request,
        _("Factuur verwijderd. Nummer %(number)s is weer vrij.") % {"number": number},
    )
    return redirect("documents:list")


def _chosen_prices_include_vat(form, document) -> bool:
    """ "Prijzen inclusief btw" as the editor shows it now (#362): as ticked
    in a posted form, as the form starts otherwise (the document's, or the
    setting for a new one), and the document's own when the form doesn't
    offer the choice (documents.forms.DocumentForm)."""
    if "prices_include_vat" not in form.fields:
        return document.prices_include_vat
    if form.is_bound:
        form.is_valid()
        return bool(form.cleaned_data.get("prices_include_vat"))
    return bool(form["prices_include_vat"].value())


def _editor_context(document, form, formset):
    """Everything the draft editor shows besides the form itself: the live
    totals (documents.editing.preview_totals), the customer's address, and
    the issue dialog's summary with the number the document would get."""
    settings = Settings.load()
    contact, issue_date = _chosen_contact_and_date(document, form)
    prices_include_vat = _chosen_prices_include_vat(form, document)
    totals, line_totals = preview_totals(formset, prices_include_vat=prices_include_vat)
    tax_per_rate = shown_tax_rows(formset, totals)
    customer = _customer_shown(document, contact)
    issue_date = issue_date or timezone.localdate()
    year = issue_date.year if settings.number_reset_yearly else None
    counted_lines = sum(1 for cents in line_totals.values() if cents is not None)
    credited_invoice, credit_remaining, credit_over = _credit_room(document, totals)
    is_quote = document.kind == "quote"
    series = _running_series(document)
    return {
        "document": document,
        "series": series,
        "series_planned_on": planned_on(document) if series else None,
        "is_quote": is_quote,
        **_editor_urls(document),
        # A quote that was converted: the invoice made from it.
        "converted_invoice": Document.objects.filter(kind="invoice", related_document=document)
        .order_by("pk")
        .first()
        if is_quote and document.pk
        else None,
        "form": form,
        "formset": formset,
        "line_forms": lines_in_order(formset),
        "totals": totals,
        "tax_per_rate": tax_per_rate,
        "has_exempt_line": any(rate == EXEMPT_ROW for rate, _cents in tax_per_rate),
        "line_totals": line_totals,
        "prices_include_vat": prices_include_vat,
        # Only for who charges VAT, or a document that has it on (forms.py).
        "show_prices_include_vat": "prices_include_vat" in form.fields,
        "contact": customer,
        "attention": _attention_context(document, form, contact),
        "settings": settings,
        "has_contacts": Contact.objects.filter(archived=False).exists(),
        "can_issue": customer is not None and counted_lines > 0 and not credit_over,
        "credited_invoice": credited_invoice,
        "credit_remaining_cents": credit_remaining,
        "credit_over": credit_over,
        "next_number": peek_number_for(document, settings, year),
        # Whether issuing this invoice, on the issue date shown, takes that
        # year's revenue past the KOR warning or the limit
        # (business.kor_limit). Informs, never blocks.
        "kor_crossed": kor_limit_crossed_by(issue_date.year, totals.subtotal_cents)
        if document.kind == "invoice"
        else None,
        # A sent quote's history, mails included (SPEC.md M10).
        "timeline": timeline_events(document) if is_quote and document.number else None,
        "articles": _article_choices(document, settings),
        # A date in a period whose VAT return the user recorded (#377).
        "closed_year": _closed_year(document, issue_date),
        "filed_in": _filed_in(
            document,
            issue_date=issue_date,
            delivery_date=form.cleaned_data.get("delivery_date") if form.is_bound else None,
        ),
        # On a viewer (issue #74, step 5c): read-only, or made here.
        **road_documents.editor_context(document, contact),
    }


def _chosen_contact_and_date(document, form):
    """The customer and issue date as typed, as saved, or as the new
    document starts with."""
    if form.is_bound:
        # cleaned_data also holds the valid fields of a form with errors
        # elsewhere, so the address stays right while one field is wrong.
        form.is_valid()
        return form.cleaned_data.get("contact"), form.cleaned_data.get("issue_date")
    contact = document.contact if document.pk else form.initial.get("contact")
    return contact, document.issue_date or form.initial.get("issue_date")


def _attention_context(document, form, contact) -> dict:
    """The T.a.v. line: as typed, as saved, or the new customer's own, and
    the names to choose from."""
    if form.is_bound:
        attention = form.cleaned_data.get("attention", "")
    elif document.pk:
        attention = document.attention
    else:
        attention = default_attention(contact)
    options = attention_options(contact)
    if attention and attention not in options:
        options.insert(0, attention)
    return {"attention": attention, "options": options, "contact": contact}


def _customer_shown(document, contact):
    """The customer the editor shows: the chosen Contact, or for a reopened
    document the snapshot dict it was issued with (documents.issuing), not
    the contact as it is now."""
    if document.reopened_at is not None and document.contact_snapshot:
        return document.contact_snapshot
    return contact


def _credit_room(document, totals):
    """(credited invoice, cents left to credit, over it) for a credit note.
    A credit note may take the invoice down to zero, not below (SPEC.md
    invariant 5; issue() enforces it): the editor shows the room left and
    offers no "Uitgeven" above it."""
    if document.kind != "credit_note" or not document.related_document_id:
        return None, None, False
    invoice = Document.objects.with_payment_totals().get(pk=document.related_document_id)
    remaining = invoice.total_cents - invoice.credited_cents
    return invoice, remaining, totals.total_cents > remaining


def _editor_urls(document) -> dict:
    prefix = "quotes" if document.kind == "quote" else "documents"
    if document.pk:
        urls = {
            "form_action": _edit_url(document),
            "preview_url": reverse(f"{prefix}:preview", args=[document.pk]),
            "pdf_preview_url": reverse(f"{prefix}:pdf_preview", args=[document.pk]),
        }
    else:
        urls = {
            "form_action": reverse(f"{prefix}:create"),
            "preview_url": reverse(f"{prefix}:preview_new"),
            "pdf_preview_url": reverse(f"{prefix}:pdf_preview_new"),
        }
    return {**urls, "list_url": reverse(f"{prefix}:list")}


def _running_series(document):
    """The recurring series that made this draft (#82), while it goes on."""
    if not document.pk or document.kind != "invoice":
        return None
    series = series_of(document)
    return series if series is not None and series.stopped_on is None else None


def _closed_year(document, issue_date) -> int | None:
    """The year the user closed (#407) that this invoice or credit note is in."""
    return None if document.kind == "quote" else closed_year_of(issue_date)


def _filed_in(document, **dates) -> str:
    """The period of the recorded VAT return the document falls in, as
    the editor and "Toch bewerken" name it, or ""."""
    found = filing.document_filing(document, **dates)
    return filing.filing_name(found, today=timezone.localdate()) if found else ""


def _article_choices(document, settings):
    """The articles the editor offers (#167), each with the line it makes
    in this document (documents.articles), for the editor's JS to copy:
    with prices without VAT and including VAT (#362), as the checkbox may
    change before the pick. A credit note corrects an invoice: no articles
    there."""
    if document.kind == "credit_note":
        return []
    return [
        {
            "article": article,
            "line": json.dumps(line_values(article, document, settings)),
            "line_incl": json.dumps(
                line_values(article, document, settings, prices_include_vat=True)
            ),
        }
        for article in Article.objects.select_related("project")
    ]


def _with_article(request, document):
    """ "Artikel toevoegen" without JS: the editor again, unsaved, with one
    more line made from the chosen article. None when no article was chosen,
    so the button then saves like the others."""
    if request.POST.get("actie") != "artikel" or document.kind == "credit_note":
        return None
    chosen = request.POST.get("artikel", "")
    article = Article.objects.filter(pk=chosen).first() if chosen.isdigit() else None
    if article is None:
        return None
    prices_include_vat = _chosen_prices_include_vat(document_form(document, request.POST), document)
    data = add_article_line(
        request.POST, article, document, Settings.load(), prices_include_vat=prices_include_vat
    )
    form = document_form(document, data)
    formset = line_formset(document, data)
    return render(request, "documents/edit.html", _editor_context(document, form, formset))


def _with_moved_line(request, document):
    """An arrow next to a line without JS (issue #428): the editor again,
    unsaved, with that line a place up or down. An arrow that names no line
    (a tampered form) shows the editor again unchanged: nothing is lost.
    None when no arrow was pressed, so saving goes on as usual."""
    if "verplaats" not in request.POST:
        return None
    data = moved_line(request.POST, request.POST["verplaats"]) or request.POST
    form = document_form(document, data)
    formset = line_formset(document, data)
    return render(request, "documents/edit.html", _editor_context(document, form, formset))


def _edit_url(document):
    name = "quotes:edit" if document.kind == "quote" else "documents:edit"
    return reverse(name, args=[document.pk])


def _after_save(request, document):
    """The editor's submit buttons: save, or — from the dialog — save first
    and then issue (invoice, credit note) or send (quote). The dialog never
    throws away what was typed."""
    action = request.POST.get("actie")
    if action == "uitgeven":
        _issue_with_messages(request, document)
    elif action == "verzenden":
        _send_with_messages(request, document)
    elif document.kind == "quote":
        messages.success(request, _("Offerte opgeslagen."))
    else:
        messages.success(request, _("Concept opgeslagen."))
    return redirect(_edit_url(document))


def _new_document(request, kind):
    """A new invoice or quote. Nothing is stored until the user saves:
    opening "Nieuwe factuur" and walking away leaves no empty draft behind.
    On a viewer it is a draft of the road (issue #74, step 5c): its id is
    the id of the item it becomes once issued."""
    settings = Settings.load()
    document = Document(kind=kind, status="draft")
    if device_identity.is_viewer():
        document.onderweg_id = uuid.uuid4()
    if request.method == "POST":
        if (response := _with_article(request, document)) is not None:
            return response
        if (response := _with_moved_line(request, document)) is not None:
            return response
        form = document_form(document, request.POST)
        formset = line_formset(document, request.POST)
        if form.is_valid() and formset.is_valid():
            return _after_save(request, save_draft(document, form, formset))
    else:
        form = document_form(
            document,
            initial={
                "issue_date": timezone.localdate(),
                "language": settings.default_language,
                "footer_text": settings.default_footer_text,
                "prices_include_vat": settings.default_prices_include_vat,
                # ?contact=<pk>: back from "Nieuw contact" (contacts.views
                # ._back_to_invoice) with the new customer chosen.
                "contact": Contact.objects.filter(pk=int_param(request.GET, "contact")).first(),
            },
        )
        formset = line_formset(document)
    return render(request, "documents/edit.html", _editor_context(document, form, formset))


@login_required
def document_create(request):
    return _new_document(request, "invoice")


@login_required
def document_preview(request, pk=None, kind="invoice"):
    """The editor's live parts for the unsaved form: line totals, totals,
    address and issue summary, as out-of-band HTMX swaps. Saves nothing.
    Quotes stay editable after sending, so only issued documents are out."""
    if pk is None:
        document = Document(kind=kind, status="draft")
    elif kind == "quote":
        document = get_object_or_404(Document, pk=pk, kind="quote")
    else:
        document = get_object_or_404(
            Document, pk=pk, kind__in=["invoice", "credit_note"], status="draft"
        )
    form = document_form(document, request.POST)
    formset = line_formset(document, request.POST)
    return render(request, "documents/_editor_live.html", _editor_context(document, form, formset))


@login_required
def document_pdf_preview(request, pk=None, kind="invoice"):
    """The PDF of the draft as it is typed in the editor: in a new tab, or in
    the installed app in a dialog over the editor (app.js). The editor posts
    its whole, unsaved form here (documents.preview). Nothing is saved and
    no number is taken."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    if pk is None:
        document = Document(kind=kind, status="draft")
    elif kind == "quote":
        # Only a quote that was never sent: a sent one has snapshots of what
        # the customer received, and its own PDF (document_pdf).
        document = get_object_or_404(Document, pk=pk, kind="quote", status="draft")
    else:
        document = get_object_or_404(
            Document, pk=pk, kind__in=["invoice", "credit_note"], status="draft"
        )
    form = document_form(document, request.POST)
    formset = line_formset(document, request.POST)
    if not abilities.makes_pdf():
        # A viewer that makes no PDF (issue #74, step 6b,
        # design P09): the page it is made of, in a sandboxed frame.
        response = render(
            request, "documents/preview_page.html", {"html": render_preview_html(form, formset)}
        )
        response["X-Frame-Options"] = "SAMEORIGIN"
        return response
    response = HttpResponse(render_preview_pdf(form, formset), content_type="application/pdf")
    response["Content-Disposition"] = 'inline; filename="voorbeeld.pdf"'
    # In the installed app it opens in a frame over the editor (app.js),
    # only on Huismus's own pages.
    response["X-Frame-Options"] = "SAMEORIGIN"
    if django_settings.IOS:
        # In the app for iPhone and iPad: the viewer of iOS, full screen,
        # and the editor stays with what was typed (core.ios_downloads).
        response.ios_preview = True
    return response


@login_required
def document_edit(request, pk):
    document = get_object_or_404(Document, pk=pk, kind__in=["invoice", "credit_note"])

    if document.status == "issued":
        return render(request, "documents/detail.html", _detail_context(document))

    return _edit_document(request, document)


def _edit_document(request, document):
    if request.method == "POST":
        if (response := _with_article(request, document)) is not None:
            return response
        if (response := _with_moved_line(request, document)) is not None:
            return response
        form = document_form(document, request.POST)
        formset = line_formset(document, request.POST)
        if form.is_valid() and formset.is_valid():
            return _after_save(request, save_draft(document, form, formset))
    else:
        form = document_form(document)
        formset = line_formset(document)
    return render(request, "documents/edit.html", _editor_context(document, form, formset))


@login_required
def document_issue(request, pk):
    # kind__in, matching document_edit: without it, POSTing this URL for a
    # quote's pk 404s only one redirect later, at document_edit itself
    # (issue() rejects the kind internally and this view redirects there
    # regardless) — confusing over a direct 404 here, found by manually
    # exercising a URL no normal click-path in this UI ever produces.
    document = get_object_or_404(Document, pk=pk, kind__in=["invoice", "credit_note"])
    if request.method == "POST":
        _issue_with_messages(request, document)
    return redirect("documents:edit", pk=document.pk)


def _issue_with_messages(request, document):
    on_the_road = device_identity.is_viewer()
    try:
        if on_the_road:
            road_documents.issue_on_the_road(document)
        else:
            issue(document)
    except (IssueError, road_documents.RoadError) as exc:
        messages.error(request, str(exc))
        return
    issued = _("%(kind)s %(number)s is uitgegeven.") % {
        "kind": document.get_kind_display().capitalize(),
        "number": document.number,
    }
    if on_the_road and _sent_from_the_road():
        issued = f"{issued} {_('Je mailt hem zodra je internet hebt.')}"
    messages.success(request, issued)
    # A reopened invoice may come out lower than what was already paid.
    if document.kind == "invoice" and document.reopened_at is not None:
        paid = Document.objects.with_payment_totals().get(pk=document.pk).paid_cents
        if paid > document.total_cents:
            messages.warning(
                request,
                _(
                    "Er is al € %(paid)s betaald, meer dan het nieuwe totaal van € %(total)s. "
                    "Controleer de betalingen."
                )
                % {"paid": euros(paid), "total": euros(document.total_cents)},
            )


def _send_with_messages(request, document):
    """Verzenden of a quote, on a viewer in its own series (step 5c)."""
    on_the_road = device_identity.is_viewer()
    try:
        if on_the_road:
            road_documents.send_on_the_road(document)
        else:
            send_quote(document)
    except (QuoteError, road_documents.RoadError) as exc:
        messages.error(request, str(exc))
        return False
    sent = str(_("Offerte verzonden."))
    if on_the_road and _sent_from_the_road():
        sent = f"{sent} {_('Je mailt hem zodra je internet hebt.')}"
    messages.success(request, sent)
    return True


def _offline() -> bool:
    from huismus.devices.road_documents import is_offline

    return is_offline()


def _send_in_background() -> None:
    """What was just issued, sent or mailed on a viewer goes to the cloud at
    once, in the background (issue #74, step 5c)."""
    from huismus.devices import sync

    if not sync.busy():
        sync.run_in_background(sync.viewer_round)


def _sent_from_the_road() -> bool:
    """After issuing or sending on a viewer: send in the background, and
    say whether this device is offline (the message of design O03)."""
    _send_in_background()
    return _offline()


@login_required
def document_reopen(request, pk):
    """ "Toch bewerken" on an issued invoice or credit note (documents.
    reopening). Only by POST, from the confirmation dialog on its page."""
    document = get_object_or_404(
        Document, pk=pk, kind__in=["invoice", "credit_note"], status="issued"
    )
    if request.method == "POST":
        try:
            reopen(document)
        except ReopenError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                _(
                    "Hij is weer een concept, met hetzelfde nummer. "
                    "Pas aan wat nodig is en geef hem opnieuw uit."
                ),
            )
    return redirect("documents:edit", pk=document.pk)


@login_required
def document_reopen_undo(request, pk):
    """ "Annuleren" in the editor of a reopened invoice or credit note: back
    to exactly how it was issued (documents.reopening.undo_reopen)."""
    document = get_object_or_404(
        Document, pk=pk, kind__in=["invoice", "credit_note"], status="draft"
    )
    if request.method == "POST":
        try:
            undo_reopen(document)
        except ReopenError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(
                request,
                _("%(kind)s %(number)s staat weer zoals je hem uitgaf.")
                % {"kind": document.get_kind_display().capitalize(), "number": document.number},
            )
    return redirect("documents:edit", pk=document.pk)


def _detail_context(document):
    """The read-only page of an issued invoice or credit note."""
    # Only a mail that went out counts. A reminder counts too: it carries
    # the same PDF, so the customer has the invoice as it was then.
    last_mail = document.emails.filter(succeeded=True).order_by("-sent_at").first()
    context = {
        "document": document,
        # The VAT per rate, as on the PDF (documents.totals.tax_rows).
        "tax_per_rate": tax_rows(document, document.lines.all()),
        "contact_changed": contact_changed_since_issue(document),
        # SPEC.md section 7: "the UI shows [original_pdf] as the primary
        # document for imported invoices. A re-rendered PDF is offered
        # separately and labelled as such." None for a hand-created
        # invoice/credit note — huismus/imports/commit.py is the only thing that
        # ever creates one.
        "original_pdf": document.attachments.filter(kind="original_pdf").first(),
        # The file the PDF button downloads, the same one Mailen sends.
        "primary_pdf": document.primary_original_pdf(),
        # The e-invoice under the PDF (#169), or the sentence why there is none.
        "e_invoice_problem": ubl.problem(document),
        "payment_form": None,
        "is_credit": document.kind == "credit_note",
        # documents.reopening refuses an invoice with an issued credit note;
        # the dialog says so instead of offering a button that fails.
        "filed_in": _filed_in(document),
        "closed_year": _closed_year(document, document.issue_date),
        "can_reopen": not Document.objects.filter(
            kind="credit_note", status="issued", related_document=document
        ).exists(),
        # The "Toch bewerken" dialog says whether the customer already has it.
        "last_mail": last_mail,
        # Issued again after "Toch bewerken" (reopened_at stays set then, see
        # Document.reopened_at), but the customer's last mail is older: they
        # still have the version from before.
        "customer_has_old_version": bool(
            last_mail and document.reopened_at and last_mail.sent_at < document.reopened_at
        ),
        # Recurring (#82): its running series, or the form to start one.
        **recurring_detail_context(document),
    }
    if document.kind == "credit_note":
        invoice = document.related_document
        if invoice is not None:
            invoice = Document.objects.with_payment_totals().get(pk=invoice.pk)
        context["invoice"] = invoice
        context["timeline"] = timeline_events(document)
        return context

    invoice = Document.objects.with_payment_totals().get(pk=document.pk)
    outstanding = invoice.outstanding_cents
    only_private = Settings.load().only_private_account
    # Share of the invoice that is settled, for the progress bar.
    settled_cents = invoice.paid_cents + invoice.credited_cents
    if invoice.total_cents > 0:
        settled_percent = min(100, settled_cents * 100 // invoice.total_cents)
    else:
        settled_percent = 100
    context.update(
        {
            "document": invoice,
            # Only the last invoice, while nobody has it (documents.deleting).
            "can_delete": can_delete_issued(invoice),
            "paid_cents": invoice.paid_cents,
            "credited_cents": invoice.credited_cents,
            "outstanding_cents": outstanding,
            # Your own payment link, as on the PDF (#375).
            "payment_link": payment_link_for(invoice),
            "settled_percent": settled_percent,
            "payments": invoice.payments.select_related("bank_transaction", "bank_split__line"),
            # Only a private account (M59): "privé" at a payment says nothing.
            "only_private": only_private,
            "hidden_method": RECEIVED_PRIVATELY if only_private else None,
            "credit_notes": Document.objects.filter(
                kind="credit_note", related_document=invoice
            ).order_by("issue_date", "pk"),
            "timeline": timeline_events(invoice),
            # How many payment reminders went out and when the last (#114,
            # #376); a failed one doesn't count.
            "reminders": sent_reminders(invoice),
            "payment_form": PaymentForm(
                on_page=True,
                initial={
                    "paid_on": timezone.localdate(),
                    "amount_cents": max(outstanding, 0),
                },
            ),
        }
    )
    return context


@login_required
def document_credit_note_create(request, pk):
    """A draft credit note for an issued invoice (documents.drafts)."""
    invoice = get_object_or_404(
        Document.objects.with_payment_totals(), pk=pk, kind="invoice", status="issued"
    )
    if request.method == "POST":
        credit_note = create_credit_note(invoice)
        return redirect("documents:edit", pk=credit_note.pk)
    return redirect("documents:edit", pk=invoice.pk)


@login_required
def document_copy(request, pk, kind="invoice"):
    """A new draft with the customer, lines and texts of an invoice or
    quote (documents.drafts.copy_document)."""
    document = get_object_or_404(Document, pk=pk, kind=kind)
    if request.method != "POST":
        return redirect(_edit_url(document))
    copy = copy_document(document)
    messages.success(request, _("Kopie gemaakt. Dit is een nieuw concept."))
    return redirect(_edit_url(copy))


@login_required
def payment_create(request, pk):
    document = get_object_or_404(Document, pk=pk, kind="invoice", status="issued")
    if request.method == "POST":
        form = PaymentForm(request.POST, on_page=True)
        if form.is_valid():
            record_payment(document, form)
            messages.success(request, _("Betaling geregistreerd."))
        else:
            # The detail template always builds a fresh, unbound
            # PaymentForm() (see document_edit), so there's no bound form
            # to re-render with field errors after this redirect — a
            # message is the only way the user finds out anything failed,
            # rather than the page silently looking like nothing happened.
            messages.error(
                request, _("De betaling is niet opgeslagen. Kijk het bedrag en de datum na.")
            )
    return redirect("documents:edit", pk=document.pk)


# A PDF is rendered from the snapshots (invariant 5): issued invoices and
# credit notes, and quotes once sent (send_quote() takes the snapshots).
PDF_STATUSES = ["issued", "sent", "accepted", "declined", "expired"]


# The two PDFs the PDF page (document_pdf_page) can show: ?versie=…
ORIGINAL, REGENERATED = "origineel", "opnieuw"


@login_required
def document_pdf_page(request, pk, kind="invoice"):
    """The page the PDF button opens: the PDF in a frame, Download (and
    Share, app.js), and a link back to the document. The bare PDF never
    fills the window on its own: in the installed app on an iPhone there
    was no way back from it (huismus-intern/besluiten.md, 2026-11-01). For an
    imported invoice it switches between the Moneybird original and the
    PDF Huismus makes from the snapshots. A quote's page sits under
    offertes/, so the menu marks Offertes, as on the quote itself."""
    kinds = ["quote"] if kind == "quote" else ["invoice", "credit_note"]
    document = get_object_or_404(Document, pk=pk, kind__in=kinds, status__in=PDF_STATUSES)
    has_original = document.attachments.filter(kind="original_pdf").exists()
    # Three cases: no original (only the PDF from the snapshots); an original
    # and a choice in the address; or an original and no choice, then the
    # one the PDF button used to download: the original, unless the invoice
    # was edited after the import ("Toch bewerken").
    version = request.GET.get("versie")
    if not abilities.makes_pdf():
        # A viewer that makes no PDF (issue #74, step 6b): the original, or
        # the PDF from the copy; nothing to choose between.
        if not has_original and copy_pdfs.find(document) is None:
            raise Http404
        version = ORIGINAL if has_original else REGENERATED
        # No tabs to switch between: the page shows the one PDF there is.
        has_original = False
    elif not has_original:
        version = REGENERATED
    elif version not in (ORIGINAL, REGENERATED):
        version = ORIGINAL if document.primary_original_pdf() else REGENERATED
    url_name = "original_pdf" if version == ORIGINAL else "pdf"
    if django_settings.IOS:
        # In the app for iPhone and iPad the framed PDF is a small first page
        # you can't zoom: the viewer of iOS shows it instead, full screen,
        # and the page with the document stays (core.ios_downloads).
        embed = resolve(reverse(f"documents:{url_name}_embed", args=[document.pk]))
        response = embed.func(request, *embed.args, **embed.kwargs)
        response.ios_preview = True
        return response
    return render(
        request,
        "documents/pdf_page.html",
        {
            "document": document,
            "back_url": _edit_url(document),
            "has_original": has_original,
            "version": version,
            "download_url": reverse(f"documents:{url_name}", args=[document.pk]),
            "embed_url": reverse(f"documents:{url_name}_embed", args=[document.pk]),
            "filename": f"{document.number}.pdf",
        },
    )


def _pdf_response(response, document, embed):
    """A download named after the number, ready to attach to an e-mail; or,
    for the frame on the PDF page, shown in the browser. Only that one may
    sit in a frame, and only on Huismus's own pages (XFrameOptionsMiddleware
    leaves a header that is already there alone)."""
    kind = "inline" if embed else "attachment"
    response["Content-Disposition"] = f'{kind}; filename="{document.number}.pdf"'
    if embed:
        response["X-Frame-Options"] = "SAMEORIGIN"
    return response


@login_required
def document_pdf(request, pk, embed=False):
    document = get_object_or_404(Document, pk=pk, status__in=PDF_STATUSES)
    if not abilities.makes_pdf():
        # A viewer that makes no PDF: the PDF its main device put in the
        # copy (issue #74, step 6b), never one made here.
        made = copy_pdfs.find(document)
        if made is None:
            raise Http404
        response = FileResponse(made.open("rb"), content_type="application/pdf")
        return _pdf_response(response, document, embed)
    response = HttpResponse(render_pdf(document), content_type="application/pdf")
    return _pdf_response(response, document, embed)


@login_required
def document_mail(request, pk, kind="invoice"):
    """The mail form for an issued invoice or credit note, or a sent quote
    (SPEC.md M10). Sending logs an EmailLog and leaves the document alone."""
    kinds = ["quote"] if kind == "quote" else ["invoice", "credit_note"]
    document = get_object_or_404(Document, pk=pk, kind__in=kinds)
    if document.status not in MAILABLE_STATUSES[document.kind]:
        raise Http404
    return _mail_page(request, document, reminder=False)


@login_required
def document_reminder(request, pk):
    """The same mail form, as a payment reminder for an overdue invoice
    (#114): another text, logged as a reminder. Only an issued invoice has
    one; one that isn't (or no longer is) overdue, say just paid, goes back
    to its page instead of an error."""
    document = get_object_or_404(Document, pk=pk, kind="invoice", status="issued")
    if document.days_overdue is None:
        messages.info(
            request,
            _("Factuur %(number)s is niet te laat. Er is geen herinnering gestuurd.")
            % {"number": document.number},
        )
        return redirect(_edit_url(document))
    return _mail_page(request, document, reminder=True)


def _mail_page(request, document, *, reminder):
    business = Settings.load()
    # The e-invoice (#169): a tick when there is one, else the sentence why
    # (not for a reminder or a quote: documents.mailing.offers_e_invoice).
    offers_e_invoice = offers_e_invoice_for(document, reminder=reminder)
    e_invoice_name = ubl.filename(document) if offers_e_invoice else ""
    e_invoice_problem = ubl.problem(document) if not reminder and ubl.applies(document) else None
    terms = offered_terms(document, reminder=reminder)
    terms_name = terms.name if terms else ""
    # Only while this quote can be accepted, asked again when it is sent (#559).
    accept_link_help = (
        quote_acceptance.help_text(document)
        if quote_acceptance.offers_accept_link(document, reminder=reminder)
        else ""
    )
    configured = smtp.is_configured(business)
    # Set up, but no password here: a backup restored on another computer
    # (#250). That one says what is missing, not "not set up".
    password_missing = smtp.password_is_missing(business)
    on_the_road = device_identity.is_viewer()
    failed = None
    if request.method == "POST":
        form = MailForm(
            request.POST,
            e_invoice_name=e_invoice_name,
            terms_name=terms_name,
            accept_link_help=accept_link_help,
        )
        chosen_terms = terms if form.is_valid() and form.cleaned_data.get("terms") else None
        if password_missing:
            messages.error(
                request, _("Je mailwachtwoord ontbreekt. Vul het in bij Instellingen → Mailen.")
            )
        elif not configured:
            messages.error(request, _("Mailen is nog niet ingesteld."))
        elif on_the_road and not abilities.makes_pdf() and form.is_valid():
            # A viewer that makes no PDF (step 6b): its main device
            # mails it, also when this device is offline now (issue #74,
            # step 6b; design P03, P04).
            if not outbox.mail_asked(document):
                # Versturen twice (a double tap, Back): still one mail.
                outbox.add_mail_request(document, form.cleaned_data, terms=chosen_terms)
            _send_in_background()
            messages.success(
                request, _("Je hoofdapparaat mailt hem zodra hij de pdf heeft gemaakt.")
            )
            return redirect(_edit_url(document))
        elif on_the_road and _offline():
            messages.error(request, _("Je mailt hem zodra je internet hebt."))
        elif form.is_valid():

            def send(onderweg_id=None):
                return send_document(
                    document,
                    to=form.cleaned_data["to"],
                    subject=form.cleaned_data["subject"],
                    body=form.cleaned_data["body"],
                    bcc_self=form.cleaned_data["bcc_self"],
                    reminder=reminder,
                    e_invoice=form.cleaned_data.get("e_invoice", False),
                    terms=chosen_terms,
                    accept_link=form.cleaned_data.get("accept_link", False),
                    onderweg_id=onderweg_id,
                )

            # On a viewer the mail becomes an item for the main device's
            # administration, sent or not (issue #74, step 5c).
            log = road_documents.mail_on_the_road(send) if on_the_road else send()
            if on_the_road:
                _send_in_background()
            if log.succeeded:
                if reminder:
                    sent = _("Herinnering gestuurd naar %(to)s.")
                else:
                    sent = _("Gemaild naar %(to)s.")
                messages.success(request, sent % {"to": log.to})
                return redirect(_edit_url(document))
            failed = log
    else:
        subject, body = default_message(document, reminder=reminder)
        form = MailForm(
            initial={
                "to": default_recipients(document),
                "subject": subject,
                "body": body,
                "e_invoice": True,
                "terms": True,
                "accept_link": True,
            },
            e_invoice_name=e_invoice_name,
            terms_name=terms_name,
            accept_link_help=accept_link_help,
        )
    return render(
        request,
        "documents/mail.html",
        {
            "document": document,
            "reminder": reminder,
            # Which reminder this is: 1 for the first, then 2, 3… (#376).
            "reminder_number": sent_reminders(document).next_number if reminder else None,
            "form": form,
            "mail_configured": configured,
            "mail_password_missing": password_missing,
            "failed": failed,
            "back_url": _edit_url(document),
            "attachment_name": f"{document.number}.pdf",
            "e_invoice_problem": e_invoice_problem,
        },
    )


@login_required
def document_e_invoice(request, pk):
    """The e-invoice of an issued invoice or credit note (#169), with the
    PDF that Mailen sends inside, as a download: the phone and the desktop
    apps save it instead of showing XML."""
    document = get_object_or_404(Document, pk=pk, kind__in=["invoice", "credit_note"])
    if not offers_e_invoice_for(document):
        raise Http404
    name, content = e_invoice_attachment(document, attachment(document))
    response = HttpResponse(content, content_type="application/xml")
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


@login_required
def document_original_pdf(request, pk, embed=False):
    """The original PDF of an imported invoice, named after its number. Not
    a plain link into data/: there the file keeps the name it was stored
    under ("430033_kfWEXfH.pdf" when the name was taken), and the browser
    takes that name over the link's own."""
    document = get_object_or_404(Document, pk=pk)
    original = get_object_or_404(document.attachments, kind="original_pdf")
    response = FileResponse(original.file.open("rb"), content_type="application/pdf")
    return _pdf_response(response, document, embed)


@login_required
def quote_list(request):
    """Quotes with tabs and search, newest first; drafts first."""
    tab_slugs = [slug for slug, _label in QUOTE_TABS]
    tab = request.GET.get("tab") if request.GET.get("tab") in tab_slugs else tab_slugs[0]
    query = request.GET.get("q", "").strip()
    series = series_filter(request.GET.get("reeks"))
    quotes = Document.objects.filter(kind="quote").select_related("contact")
    quotes = quotes.order_by(Case(When(status="draft", then=0), default=1), "-issue_date", "-pk")
    found = [q for q in quotes if matches_search(q, query) and series.keeps(q)]
    today = timezone.localdate()
    sort = chosen_sort(request, QUOTE_SORT_KEYS)
    shown = sorted_rows([q for q in found if in_quote_tab(q, tab)], sort, QUOTE_SORT_KEYS)
    rows = [(q, expiry_hint(q, today=today)) for q in shown]

    def list_url(**changes):
        params = {"tab": tab, "q": query, "reeks": series.chosen, "sorteer": sort, **changes}
        return "?" + urlencode({k: v for k, v in params.items() if v})

    tabs = [
        {
            "slug": slug,
            "label": label,
            "count": sum(1 for q in found if in_quote_tab(q, slug)),
            "url": list_url(tab=slug),
        }
        for slug, label in QUOTE_TABS
    ]
    return render(
        request,
        "documents/quote_list.html",
        {
            "quotes": rows,
            "tabs": tabs,
            "tab": tab,
            "query": query,
            "number_series": series,
            "all_series": ALL_SERIES,
            "other_devices_sentence": other_devices_sentence() if series.choices else "",
            "has_any": Document.objects.filter(kind="quote").exists(),
            "has_articles": Article.objects.exists(),
            "sort": sort_headers(sort, QUOTE_SORT_KEYS, lambda value: list_url(sorteer=value)),
            "sorted_by": sort,
        },
    )


@login_required
def quote_create(request):
    return _new_document(request, "quote")


@login_required
def quote_edit(request, pk):
    # A sent quote stays editable (see huismus/documents/quoting.py's module
    # docstring), so every status uses the editor.
    return _edit_document(request, get_object_or_404(Document, pk=pk, kind="quote"))


def _quote_action(request, pk, action, success_message):
    quote = get_object_or_404(Document, pk=pk, kind="quote")
    if request.method == "POST":
        try:
            action(quote)
            messages.success(request, success_message)
        except QuoteError as exc:
            messages.error(request, str(exc))
    return redirect("quotes:edit", pk=quote.pk)


@login_required
def quote_send(request, pk):
    quote = get_object_or_404(Document, pk=pk, kind="quote")
    if request.method == "POST":
        _send_with_messages(request, quote)
    return redirect("quotes:edit", pk=quote.pk)


@login_required
def quote_accept(request, pk):
    return _quote_action(request, pk, accept_quote, _("Offerte geaccepteerd."))


@login_required
def quote_decline(request, pk):
    return _quote_action(request, pk, decline_quote, _("Offerte afgewezen."))


@login_required
def quote_expire(request, pk):
    return _quote_action(request, pk, expire_quote, _("Offerte gemarkeerd als verlopen."))


@login_required
def quote_convert(request, pk):
    quote = get_object_or_404(Document, pk=pk, kind="quote")
    if request.method == "POST":
        try:
            invoice = convert_to_invoice(quote)
            messages.success(request, _("Conceptfactuur gemaakt van de offerte."))
            return redirect("documents:edit", pk=invoice.pk)
        except QuoteError as exc:
            messages.error(request, str(exc))
    return redirect("quotes:edit", pk=quote.pk)
