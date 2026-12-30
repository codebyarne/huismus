# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tools for contacts."""

from django.urls import reverse
from django.utils.translation import gettext as _

from huismus.contacts.forms import ContactForm
from huismus.contacts.models import Contact
from huismus.core import form_messages

from .base import ToolError

CONTACT_FIELDS = tuple(ContactForm._meta.fields)

# The same fields as the catalog describes them to the assistant.
CONTACT_PROPERTIES: dict[str, dict] = {
    **{name: {"type": "string"} for name in CONTACT_FIELDS},
    "payment_terms_days": {"type": "integer"},
    "delivery_method": {
        "type": "string",
        "enum": [value for value, _label in Contact._meta.get_field("delivery_method").choices]
        + [""],
    },
    "country": {
        "type": "string",
        "description": (
            "Two-letter ISO 3166 code, for example NL, BE or DE. A new customer gets NL "
            "when it is left out."
        ),
    },
    "birth_date": {
        "type": "string",
        "format": "date",
        "description": (
            "The customer's date of birth, YYYY-MM-DD; empty clears it. It is printed on new "
            "invoices and credit notes. Answers only say whether there is one (has_birth_date)."
        ),
    },
}

# A contact stores a two-letter code. Assistants also write the home country out.
_NETHERLANDS = ("NEDERLAND", "NETHERLANDS", "THE NETHERLANDS")


def _any_contact(arguments) -> Contact:
    """A contact, archived or not: for changing or archiving it."""
    contact_id = arguments.get("id")
    contact = Contact.objects.filter(pk=contact_id).first() if isinstance(contact_id, int) else None
    if contact is None:
        raise ToolError(_("Deze klant staat niet in Huismus."))
    return contact


def _contact_answer(contact: Contact) -> dict:
    return {
        "id": contact.pk,
        "name": contact.display_name,
        "customer_number": contact.customer_number,
        "archived": contact.archived,
        **{name: getattr(contact, name) for name in CONTACT_FIELDS if name != "birth_date"},
        # Whether there is one, never which: an assistant has no need to read it
        # (SPEC.md M54).
        "has_birth_date": contact.birth_date is not None,
        "path": reverse("contacts:edit", kwargs={"pk": contact.pk}),
    }


def _save_contact(form) -> dict:
    """As Opslaan on the customer page: ContactForm, which gives a new
    customer the next customer number. Contact persons stay as they are."""
    if not form.is_valid():
        raise ToolError(form_messages.as_text(form))
    return _contact_answer(form.save())


def _given_fields(arguments) -> dict[str, str]:
    """The fields the assistant filled in, as the form takes them. null
    counts as left out; an empty text clears a field."""
    data = {
        name: str(arguments[name]) for name in CONTACT_FIELDS if arguments.get(name) is not None
    }
    if "country" in data:
        country = data["country"].strip().upper()
        data["country"] = "NL" if country in _NETHERLANDS else country
    return data


def add_contact(arguments):
    return _save_contact(ContactForm(_given_fields(arguments)))


def update_contact(arguments):
    contact = _any_contact(arguments)
    # The form as the page shows it, posted back with the changes: what
    # the assistant leaves out stays as it is.
    form = ContactForm(instance=contact)
    data = {name: form[name].value() for name in form.fields}
    data = {name: "" if value is None else value for name, value in data.items()}
    data.update(_given_fields(arguments))
    return _save_contact(ContactForm(data, instance=contact))


def archive_contact(arguments):
    """As Archiveren and Dearchiveren on the customer page
    (contacts.views.contact_archive_toggle), with the wanted state."""
    contact = _any_contact(arguments)
    contact.archived = bool(arguments.get("archived", True))
    contact.save()
    return _contact_answer(contact)
