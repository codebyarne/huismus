# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.core.sorting import chosen_sort, sort_headers, sorted_rows
from huismus.devices import identity as device_identity
from huismus.devices import outbox
from huismus.documents.models import Document

from .forms import ContactForm, ContactPersonFormSet
from .models import Contact

# What a column of the customer list sorts on. The name as the list shows it
# (the company, else the person), so people and companies sort together. A
# customer number sorts as text: "K10" before "K9".
CONTACT_SORT_KEYS = {
    "naam": lambda c: c.display_name.casefold(),
    "klantnummer": lambda c: c.customer_number.casefold(),
    "plaats": lambda c: c.city.casefold(),
}


@login_required
def contact_list(request):
    """Active or archived contacts, with search.

    Always the full page, also for HTMX requests: with hx-boost every link
    click is one. The live search takes just #contacten-tabel from it with
    hx-select.
    """
    show_archived = request.GET.get("archived") == "1"
    query = request.GET.get("q", "").strip()
    contacts = Contact.objects.filter(archived=show_archived)
    if query:
        contacts = contacts.filter(
            Q(company_name__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(customer_number__icontains=query)
            | Q(email__icontains=query)
            | Q(city__icontains=query)
        )
    sort = chosen_sort(request, CONTACT_SORT_KEYS)
    contacts = sorted_rows(list(contacts), sort, CONTACT_SORT_KEYS)

    def list_url(value):
        params = {"archived": "1" if show_archived else "", "q": query, "sorteer": value}
        return "?" + urlencode({k: v for k, v in params.items() if v})

    return render(
        request,
        "contacts/list.html",
        {
            "sort": sort_headers(sort, CONTACT_SORT_KEYS, list_url),
            "sorted_by": sort,
            "contacts": contacts,
            "query": query,
            "show_archived": show_archived,
            "active_count": Contact.objects.filter(archived=False).count(),
            "archived_count": Contact.objects.filter(archived=True).count(),
            "has_any": Contact.objects.exists(),
        },
    )


def _back_to_invoice(back_to, contact):
    """Where "Nieuw contact" from the invoice or quote editor returns to, with
    the new contact chosen: ?terug=factuur / ?terug=offerte is a new document,
    ?terug=<pk> an existing draft invoice or quote. None when the contact
    wasn't made from the editor."""
    if back_to == "factuur":
        return f"{reverse('documents:create')}?contact={contact.pk}"
    if back_to == "offerte":
        return f"{reverse('quotes:create')}?contact={contact.pk}"
    if back_to.isdigit():
        documents = Document.objects.filter(pk=int(back_to)).filter(
            Q(kind="invoice", status="draft") | Q(kind="quote")
        )
        if device_identity.is_viewer():
            # Only a draft this viewer made (issue #74, step 5c).
            from huismus.devices.road_documents import own_drafts

            documents = documents.filter(pk__in=own_drafts().values("pk"))
        document = documents.first()
        if document is not None:
            document.contact = contact
            document.save(update_fields=["contact", "updated_at"])
            if document.kind == "quote":
                return reverse("quotes:edit", args=[document.pk])
            return reverse("documents:edit", args=[document.pk])
    return None


@login_required
def contact_create(request):
    back_to = request.GET.get("terug", "")
    on_road = device_identity.is_viewer()
    if request.method == "POST":
        form = ContactForm(request.POST, hand_out_number=not on_road)
        if form.is_valid() and on_road:
            # Issue #74, step 5b: an item for the main device, which gives
            # the customer number.
            contact = form.save()
            if outbox.add_and_send(contact, outbox.add_contact):
                messages.success(request, _("Klant bewaard. Hij gaat mee zodra je online bent."))
            else:
                messages.success(request, _("Klant toegevoegd."))
            # Back to the invoice or quote it was made from (step 5c).
            return redirect(_back_to_invoice(back_to, contact) or reverse("contacts:list"))
        if form.is_valid():
            contact = form.save()
            messages.success(request, _("Klant toegevoegd."))
            return redirect(
                _back_to_invoice(back_to, contact) or reverse("contacts:edit", args=[contact.pk])
            )
    else:
        form = ContactForm(hand_out_number=not on_road)
    return render(
        request,
        "contacts/form.html",
        {
            "form": form,
            "formset": None,
            "contact": None,
            "back_to": back_to,
            "default_terms": Settings.load().default_payment_terms_days,
        },
    )


@login_required
def contact_edit(request, pk):
    contact = get_object_or_404(Contact, pk=pk)
    # On a phone that began, a customer you added there (issue #515).
    own_here = (
        outbox.changing_here(contact) if request.method == "POST" else outbox.only_here(contact)
    )
    if request.method == "POST":
        form = ContactForm(request.POST, instance=contact)
        formset = ContactPersonFormSet(request.POST, instance=contact, prefix="persons")
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                form.save()
                formset.save()
                if own_here:
                    outbox.rewrite(contact)
            messages.success(request, _("Klant opgeslagen."))
            return redirect("contacts:edit", pk=contact.pk)
    else:
        form = ContactForm(instance=contact)
        formset = ContactPersonFormSet(instance=contact, prefix="persons")

    # Side panel: this contact's invoices, credit notes and quotes, newest
    # first, and the net amount invoiced — issued invoices minus issued
    # credit notes, from their stored totals.
    documents = list(
        Document.objects.filter(contact=contact)
        .with_payment_totals()
        .order_by("-issue_date", "-created_at")
    )
    issued = [d for d in documents if d.status == "issued"]
    invoiced_cents = sum(d.total_cents for d in issued if d.kind == "invoice") - sum(
        d.total_cents for d in issued if d.kind == "credit_note"
    )
    return render(
        request,
        "contacts/form.html",
        {
            "form": form,
            "formset": formset,
            "contact": contact,
            "read_only": device_identity.is_viewer() and not own_here,
            "own_here": own_here,
            "in_use": own_here and _in_use(contact),
            "documents": documents,
            "invoiced_cents": invoiced_cents,
            "default_terms": Settings.load().default_payment_terms_days,
        },
    )


@login_required
def contact_archive_toggle(request, pk):
    contact = get_object_or_404(Contact, pk=pk)
    if request.method == "POST":
        contact.archived = not contact.archived
        contact.save()
        messages.success(
            request,
            _("Klant gearchiveerd.") if contact.archived else _("Klant gedearchiveerd."),
        )
    return redirect("contacts:list")


def _in_use(contact) -> bool:
    """Hours or a document name this customer (both PROTECT)."""
    return contact.time_entries.exists() or contact.documents.exists()


@login_required
def contact_delete(request, pk):
    """Only on a phone that began, for a customer added there that nothing
    uses (issue #515; product-owner agent 2026-12-17). At home a customer
    is archived, never deleted: there it is not found."""
    contact = get_object_or_404(Contact, pk=pk)
    if not outbox.only_here(contact):
        raise Http404
    if request.method != "POST":
        # As Verwijderen of an expense: the dialog asks, without JS too
        # (the HTML dialog with command=, no script).
        return redirect("contacts:edit", pk=contact.pk)
    if _in_use(contact):
        messages.error(request, _("Deze klant staat op uren of een concept. Verwijder die eerst."))
        return redirect("contacts:edit", pk=contact.pk)
    with transaction.atomic():
        contact.delete()
        outbox.withdraw(contact)
    messages.success(request, _("Klant verwijderd."))
    return redirect("contacts:list")
