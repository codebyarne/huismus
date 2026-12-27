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


def add_contact(arguments):
    data = {name: arguments[name] for name in CONTACT_FIELDS if name in arguments}
    return _save_contact(ContactForm({name: str(value) for name, value in data.items()}))


def update_contact(arguments):
    contact = _any_contact(arguments)
    # The form as the page shows it, posted back with the changes: what
    # the assistant leaves out stays as it is.
    form = ContactForm(instance=contact)
    data = {name: form[name].value() for name in form.fields}
    data = {name: "" if value is None else value for name, value in data.items()}
    data.update({name: str(arguments[name]) for name in CONTACT_FIELDS if name in arguments})
    return _save_contact(ContactForm(data, instance=contact))


def archive_contact(arguments):
    """As Archiveren and Dearchiveren on the customer page
    (contacts.views.contact_archive_toggle), with the wanted state."""
    contact = _any_contact(arguments)
    contact.archived = bool(arguments.get("archived", True))
    contact.save()
    return _contact_answer(contact)
