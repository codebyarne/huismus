# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A customer, hours or a trip of the road through their own forms on the
main device (issue #74, step 5b; docs/plannen/74-synchroniseren.md).

As for an expense (devices.intake): the item becomes the POST of the
ordinary page (Nieuwe klant, the quick form of Uren or of Kilometers), and
only what that form accepts is saved. On top of that, hours need their
customer (product-owner agent 2026-12-02):

- one of the main device ({"id": pk}): there, even archived (he was chosen
  while he wasn't); gone, and the hours wait (CUSTOMER_GONE);
- one made on the road ({"item": id}): taken over before, since his item
  came first; still waiting himself, and the hours wait for him
  (CUSTOMER_WAITING) and follow by themselves once he is in
  (intake.retry_waiting); not read yet, and the hours wait for nothing:
  the next round (Defer).
"""

import uuid
from typing import NamedTuple

from huismus.contacts.forms import ContactForm
from huismus.contacts.models import Contact
from huismus.core.templatetags.money import euros
from huismus.hours.forms import TimeEntryForm
from huismus.hours.models import TimeEntry
from huismus.mileage.forms import TripForm

from . import items
from .models import RoadItem

CUSTOMER_GONE, CUSTOMER_WAITING = "customer_gone", "customer_waiting"
# The field of RoadItem that links to what an item became.
LINK = {
    items.EXPENSE: "expense",
    items.CONTACT: "contact",
    items.HOURS: "time_entry",
    items.TRIP: "trip",
    items.INVOICE: "document",
    items.QUOTE: "document",
    items.MAIL: "email",
    items.MAIL_REQUEST: "email",
    items.DRAFT: "document",
}


class Defer(Exception):
    """Not to be taken in this round, and nothing to wait for either."""


class Prepared(NamedTuple):
    """An item made ready for its form (form_data)."""

    data: dict  # the POST of the item's page
    customer: Contact | None = None  # the customer of hours, when found
    wait: tuple[str, str] | None = None  # (reason, detail) to wait before any form


def customer_of_the_road(ref: dict) -> Contact | None:
    """The customer an item of the road names by his item's id, once he is
    in; None for a ref without a readable id (never "any customer without
    an id")."""
    item_id = uuid_or_none(ref.get("item"))
    if item_id is None:
        return None
    return Contact.objects.filter(onderweg_id=item_id).first()


def customer(ref: dict) -> tuple[Contact | None, tuple[str, str] | None]:
    """(the customer, None) or (None, (reason, his name)). Defer when his
    item isn't in yet."""
    name = str(ref.get("name", ""))[:200]
    if "item" in ref:
        item_id = uuid_or_none(ref["item"])
        if item_id is None:
            return None, (CUSTOMER_GONE, name)
        found = customer_of_the_road(ref)
        if found is not None:
            return found, None
        row = RoadItem.objects.filter(item_id=item_id).first()
        if row is None:
            raise Defer
        if row.state == RoadItem.WAITING:
            return None, (CUSTOMER_WAITING, name)
        return None, (CUSTOMER_GONE, name)  # taken over, then deleted here
    found = Contact.objects.filter(pk=int_or_none(ref.get("id"))).first()
    return (found, None) if found is not None else (None, (CUSTOMER_GONE, name))


def uuid_or_none(value) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def int_or_none(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _text(fields: dict, name: str) -> str:
    value = fields.get(name)
    return "" if value is None else str(value)


def form_data(item: dict) -> Prepared:
    """The item ready for its form. Defer for hours whose customer isn't in
    yet."""
    kind, fields = item.get("kind"), items.body(item)
    if kind == items.CONTACT:
        return Prepared({name: _text(fields, name) for name in items.CONTACT_FIELDS})
    if kind == items.TRIP:
        names = ("date", "origin", "destination", "purpose", "distance_km")
        return Prepared({name: _text(fields, name) for name in names})
    ref = fields.get("customer") if isinstance(fields.get("customer"), dict) else {}
    found, wait = customer(ref)
    rate = fields.get("rate_cents")
    data = {
        "date": _text(fields, "date"),
        "contact": str(found.pk) if found else "",
        "description": _text(fields, "description"),
        "hours": _text(fields, "hours"),
        # Always an int from Huismus; anything else goes to the form as
        # typed, which refuses it, so the hours wait instead of the round failing.
        "rate_cents": "" if rate is None else euros(rate) if type(rate) is int else str(rate),
    }
    return Prepared(data, found, wait)


def bound_form(kind: str, data, customer: Contact | None = None):
    """The form of the item's page. Hours keep the customer of the item
    open to choose, also when he is archived."""
    if kind == items.CONTACT:
        return ContactForm(data)
    if kind == items.TRIP:
        return TripForm(data)
    return TimeEntryForm(data, instance=TimeEntry(contact_id=customer.pk if customer else None))


def save(form, item_id: str):
    """As Opslaan on the item's page, with the item's id. A customer
    without a number gets the next one here (ContactForm.save)."""
    form.instance.onderweg_id = uuid.UUID(item_id)
    return form.save()


def known(item_id: str) -> bool:
    """Taken in before, also when only what it became is left (a backup
    from before its RoadItem)."""
    from huismus.documents.models import Document, EmailLog
    from huismus.expenses.models import Expense
    from huismus.mileage.models import Trip

    return any(
        model.objects.filter(onderweg_id=item_id).exists()
        for model in (Expense, Contact, TimeEntry, Trip, Document, EmailLog)
    )
