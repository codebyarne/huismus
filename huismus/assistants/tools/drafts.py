# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools that make or change a draft invoice, quote or credit note."""

from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.core import form_messages
from huismus.core.templatetags.money import euros
from huismus.documents.drafts import (
    create_credit_note,
    document_form,
    line_formset,
    save_draft,
)
from huismus.documents.models import Document
from huismus.documents.vat import default_rate, editor_value
from huismus.expenses.adding import PROJECT_UNKNOWN
from huismus.expenses.models import Project
from huismus.overview.profile import QUOTES, profile

from .base import ToolError, document_detail, document_from, plain_decimal

DOCUMENT_FIELDS = (
    "reference",
    "issue_date",
    "due_date",
    "expiry_date",
    "language",
    "intro_text",
    "footer_text",
    "notes",
)


# The line formset's POST data is built here, not saved directly, so the
# lines get the editor's own validation (DocumentLineForm: the KOR's 0 %,
# the amount notation) and its saving (documents.drafts). The field
# unit_price_cents takes euros as typed, "85,00": EuroCentsField makes cents.


def _line_data(lines, existing) -> dict:
    """The line formset's POST data: the new lines as extra forms, and
    every existing line marked for deletion, as the editor would post
    after the user replaced them all."""
    data = {
        "lines-TOTAL_FORMS": str(len(existing) + len(lines)),
        "lines-INITIAL_FORMS": str(len(existing)),
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
    }
    for index, line in enumerate(existing):
        data[f"lines-{index}-id"] = str(line.pk)
        data[f"lines-{index}-description"] = line.description
        data[f"lines-{index}-unit_price_cents"] = euros(line.unit_price_cents)
        data[f"lines-{index}-tax_rate_bp"] = editor_value(line)
        data[f"lines-{index}-DELETE"] = "on"
    new_line_rate = default_rate(Settings.load())
    for index, line in enumerate(lines, start=len(existing)):
        if not isinstance(line, dict):
            raise ToolError(_("Elke regel heeft een omschrijving en een prijs."))
        quantity = line.get("quantity")
        data[f"lines-{index}-description"] = str(line.get("description") or "")
        data[f"lines-{index}-quantity"] = "" if quantity is None else str(quantity)
        data[f"lines-{index}-unit"] = str(line.get("unit") or "")
        data[f"lines-{index}-unit_price_cents"] = str(line.get("unit_price", ""))
        # Left out: the editor's default for a new line. Whether the rate
        # is allowed (under the KOR only 0%) the editor's form checks below,
        # with documents.vat.allowed_rates.
        vat_percent = line.get("vat_percent")
        if vat_percent is None:
            rate_bp = new_line_rate
        elif vat_percent in (0, 9, 21):
            rate_bp = vat_percent * 100
        else:
            raise ToolError(_("Het btw-tarief is 0, 9 of 21 procent."))
        data[f"lines-{index}-tax_rate_bp"] = str(rate_bp)
        # The project by name (#550): an active one, never made here.
        name = str(line.get("project") or "")
        project = Project.named(name, archived_too=False)
        if name and project is None:
            raise ToolError(str(PROJECT_UNKNOWN))
        data[f"lines-{index}-project"] = str(project.pk) if project else ""
    return data


def _keep_lines_data(existing) -> dict:
    """The formset's data with the saved lines as they are."""
    data = {
        "lines-TOTAL_FORMS": str(len(existing)),
        "lines-INITIAL_FORMS": str(len(existing)),
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
    }
    for index, line in enumerate(existing):
        data[f"lines-{index}-id"] = str(line.pk)
        data[f"lines-{index}-description"] = line.description
        data[f"lines-{index}-quantity"] = (
            "" if line.quantity is None else plain_decimal(line.quantity)
        )
        data[f"lines-{index}-unit"] = line.unit
        data[f"lines-{index}-unit_price_cents"] = euros(line.unit_price_cents)
        data[f"lines-{index}-tax_rate_bp"] = editor_value(line)
    return data


def _contact(contact_id) -> Contact:
    contact = (
        Contact.objects.filter(pk=contact_id, archived=False).first()
        if isinstance(contact_id, int)
        else None
    )
    if contact is None:
        raise ToolError(
            _(
                "Deze klant staat niet in Huismus. Maak de klant eerst aan in Huismus, "
                "onder Klanten."
            )
        )
    return contact


def _save(document, data: dict):
    """Validates and saves like the editor's "Opslaan" (documents.views)."""
    form = document_form(document, data)
    formset = line_formset(document, data)
    if not (form.is_valid() and formset.is_valid()):
        raise ToolError(
            form_messages.as_text(form, *formset.forms) or str(formset.non_form_errors())
        )
    saved = save_draft(document, form, formset)
    return document_detail(Document.objects.with_payment_totals().get(pk=saved.pk))


def part_shown(part, refusal):
    """What "Nieuw" doesn't offer, an assistant doesn't make either: a part
    out of the menu (#260, Instellingen › Menu; huismus-intern/besluiten.md,
    2026-11-22, #273 Q7). A part with something in it is shown."""
    if part not in profile().parts_shown:
        raise ToolError(refusal)


def create_draft(arguments):
    settings = Settings.load()
    if arguments.get("kind") == "quote":
        part_shown(
            QUOTES,
            _(
                "Offertes staat uit bij Instellingen › Menu. "
                "Zet het daar aan om een offerte te maken."
            ),
        )
    contact = _contact(arguments.get("contact_id"))
    if not arguments.get("lines"):
        raise ToolError(_("Een concept heeft minstens één regel nodig."))
    if arguments.get("kind") not in ("invoice", "quote"):
        raise ToolError(_("Een nieuw concept is een factuur of een offerte."))
    document = Document(kind=arguments["kind"], status="draft")
    # What a new document in the editor starts with (documents.views).
    data = {
        "contact": str(contact.pk),
        "issue_date": timezone.localdate().isoformat(),
        "language": settings.default_language,
        "currency": settings.currency,
        "footer_text": settings.default_footer_text,
    }
    if settings.default_prices_include_vat:
        data["prices_include_vat"] = "on"
    data.update({name: arguments[name] for name in DOCUMENT_FIELDS if name in arguments})
    data.update(_line_data(arguments["lines"], []))
    return _save(document, data)


def update_draft(arguments):
    document = document_from(arguments, status="draft")
    # A draft with a number was issued before (reopened by the user) or
    # imported: only the user changes it, in the app.
    if document.number:
        raise ToolError(_("Dit concept heeft al een nummer. Wijzig het in Huismus zelf."))
    # The form as the editor shows it, posted back with the changes: what
    # the assistant leaves out stays as it is.
    form = document_form(document)
    data = {name: form[name].value() for name in form.fields}
    data = {name: "" if value is None else value for name, value in data.items()}
    # The T.a.v. line belongs to this customer: DocumentForm.clean() keeps
    # it, and only picks the default for another customer.
    data["attention_contact"] = str(document.contact_id or "")
    if "contact_id" in arguments:
        data["contact"] = str(_contact(arguments["contact_id"]).pk)
    data.update({name: arguments[name] for name in DOCUMENT_FIELDS if name in arguments})
    existing = list(document.lines.all())
    if "lines" in arguments:
        if not arguments["lines"]:
            raise ToolError(_("Een concept heeft minstens één regel nodig."))
        data.update(_line_data(arguments["lines"], existing))
    else:
        data.update(_keep_lines_data(existing))
    return _save(document, data)


def create_credit_note_draft(arguments):
    invoice = document_from(arguments, kind="invoice", status="issued")
    credit_note = create_credit_note(invoice)
    return document_detail(Document.objects.with_payment_totals().get(pk=credit_note.pk))
