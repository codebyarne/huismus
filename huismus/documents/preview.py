# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A PDF of the draft as typed in the editor, before it is issued.

Nothing is saved and no number is taken: the document and its lines exist
only in memory, built from the posted form. Totals come from
compute_totals() like everywhere else (the one totals function).

This is the one place a PDF is made from live Settings and Contact data
(the snapshot rule is about issued documents): a draft has no snapshots yet. The
result says so on every page ("VOORBEELD"), and what issue() later freezes
is taken from the same sources at that moment.
"""

from types import SimpleNamespace

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings

from .editing import counted_forms
from .issuing import default_due_date, exempt_text_for, no_vat_text_for, reverse_charge_text_for
from .pdf import render_html, render_pdf
from .snapshots import business_snapshot, contact_snapshot_for
from .totals import compute_totals


def render_preview_pdf(form, formset) -> bytes:
    """The PDF of the form's document and the formset's lines, as typed."""
    document, typed = _typed_document(form, formset)
    return render_pdf(document, lines=typed, preview=True)


def render_preview_html(form, formset) -> str:
    """The same, as the page the PDF is made of: for the app for iPhone and
    iPad, which makes no PDF (issue #74, step 6b, design P09)."""
    document, typed = _typed_document(form, formset)
    return render_html(document, lines=typed, preview=True)


def _typed_document(form, formset):
    """The document and lines as typed, with what the PDF reads filled in.

    form.is_valid() is called on purpose for its side effect: it copies the
    posted values onto form.instance, in memory. That instance is what is
    rendered; it is never saved here."""
    form.is_valid()
    document = form.instance
    formset.is_valid()  # counted_forms() reads cleaned_data
    settings = Settings.load()

    # The attributes render_pdf()'s template reads from a line, as on a
    # DocumentLine; fill_in() adds line_total_cents.
    typed = [
        SimpleNamespace(
            description=data["description"],
            quantity=data["quantity"],
            unit=data.get("unit") or "",
            unit_price_cents=data["unit_price_cents"],
            tax_rate_bp=data["tax_rate_bp"],
            reverse_charge=data.get("reverse_charge", False),
            vat_exempt=data.get("vat_exempt", False),
        )
        for _form, data in counted_forms(formset)
    ]
    fill_in(document, typed, settings)
    return document, typed


def fill_in(document, lines, settings) -> None:
    """What the PDF reads and a document that isn't saved lacks, on the
    document and its lines, in memory. Also for the made-up invoice of
    Instellingen › Huisstijl (documents.sample)."""
    totals = compute_totals(lines, prices_include_vat=document.prices_include_vat)
    for line, cents in zip(lines, totals.line_totals_cents, strict=True):
        line.line_total_cents = cents

    # No number yet, and none is taken. Shown where the number goes, also in
    # the payment line ("onder vermelding van ...").
    document.number = str(_("[nummer volgt]"))
    document.issue_date = document.issue_date or timezone.localdate()
    if document.kind == "invoice" and not document.due_date:
        document.due_date = default_due_date(document, settings, document.issue_date)
    issued_with = document.business_snapshot
    document.business_snapshot = business_snapshot(settings)
    if issued_with is not None:
        # "Toch bewerken": it keeps the letterhead it had, or stays without (M56).
        sha256 = issued_with.get("letterhead_sha256", "")
        document.business_snapshot["letterhead_sha256"] = sha256
        # And the layout without VAT it was issued with (#595).
        short = issued_with.get("short_without_vat", False)
        document.business_snapshot["short_without_vat"] = short
    document.contact_snapshot = contact_snapshot_for(document) if document.contact else None
    document.kor_text_snapshot = no_vat_text_for(document, settings)
    document.reverse_charge_text_snapshot = reverse_charge_text_for(document, lines, settings)
    document.exempt_text_snapshot = exempt_text_for(document, lines, settings)
    document.subtotal_cents = totals.subtotal_cents
    document.tax_cents = totals.tax_cents
    document.total_cents = totals.total_cents
