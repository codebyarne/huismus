# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Template filters for Apparaten (issue #74)."""

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def path_breaks(value) -> str:
    """A folder's path that may break after each / or ›, never inside a
    name (verify-e2e at 390 px: "/tmp/e2e4b/clou d")."""
    text = escape(str(value or ""))
    return mark_safe(text.replace("/", "/<wbr>").replace("›", "›<wbr>"))  # noqa: S308 (escaped above)


@register.filter
def road_state(states, item_id) -> str:
    """The state of an item of the road on this viewer (devices.outbox),
    by the id on the expense; "" for anything else."""
    if not states or not item_id:
        return ""
    return states.get(str(item_id), "")


def _decimal(value):
    from decimal import Decimal, InvalidOperation

    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


@register.filter
def lcfirst(value) -> str:
    """ "Factuur B-2026-003" in the middle of a sentence: "factuur
    B-2026-003" (Django's lower would take the number along)."""
    text = str(value or "")
    return text[:1].lower() + text[1:]


@register.filter
def road_hours(value) -> str:
    """The hours of an item's summary (text, "1.50") as Uren shows them:
    "1,5 uur"."""
    from huismus.hours.listing import hours_text

    hours = _decimal(value)
    return hours_text(hours) if hours is not None else ""


@register.filter
def road_km(value) -> str:
    """The kilometers of an item's summary ("23.0") as Kilometers shows
    them: "23 km"."""
    from huismus.mileage.trips import km_text

    km = _decimal(value)
    return km_text(km) if km is not None else ""


_ROAD_LINKS = {
    "expense": ("expense_id", "expenses:edit", "receipt"),
    "contact": ("contact_id", "contacts:edit", "users"),
    "hours": ("time_entry_id", "hours:edit", "clock"),
    "trip": ("trip_id", "mileage:edit", "car"),
    # Step 5c: the document, and for a mail the document it was about.
    "invoice": ("document_id", "documents:edit", "file"),
    "quote": ("document_id", "quotes:edit", "tag"),
    "mail": ("email_id", "", "mail"),
}


@register.filter
def road_link(row) -> str:
    """Where an item taken over went (H15), "" when it is gone."""
    from django.urls import reverse

    if row.kind == "mail":
        document = row.email.document if row.email_id else None
        if document is None:
            return ""
        name = "quotes:edit" if document.kind == "quote" else "documents:edit"
        return reverse(name, args=[document.pk])
    field, name, _icon = _ROAD_LINKS.get(row.kind, _ROAD_LINKS["expense"])
    pk = getattr(row, field)
    return reverse(name, args=[pk]) if pk else ""


@register.filter
def road_icon(row) -> str:
    return _ROAD_LINKS.get(row.kind, _ROAD_LINKS["expense"])[2]
