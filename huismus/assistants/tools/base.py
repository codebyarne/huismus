# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shape of a tool and of its answer, and the small helpers every
group of tools uses to say amounts, dates and documents the same way."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from django.utils.translation import gettext as _

from huismus.core.templatetags.money import money
from huismus.core.text import Text
from huismus.documents.listing import contact_name
from huismus.documents.models import Document


class ToolError(Exception):
    """A refusal the assistant passes on to the user, not a bug."""


@dataclass(frozen=True)
class WithContent:
    """A handler's answer with more after its data: the images of a
    receipt, or a document's PDF."""

    data: dict
    content: list[dict]


@dataclass(frozen=True)
class Tool:
    name: str
    title: Text
    # Decides what the assistant's app asks first (see the module docstring).
    kind: Literal["read", "draft", "add", "change", "confirm"]
    description: str
    properties: dict
    required: tuple[str, ...]
    handler: Callable[[dict], dict | WithContent]
    # Reaches outside Huismus: mailing.
    open_world: bool = False

    def definition(self) -> dict:
        title = str(self.title)
        return {
            "name": self.name,
            "title": title,
            "description": self.description,
            "inputSchema": {
                "type": "object",
                "properties": self.properties,
                "required": list(self.required),
                "additionalProperties": False,
            },
            "annotations": {
                "title": title,
                "readOnlyHint": self.kind == "read",
                "destructiveHint": self.kind == "confirm",
                "idempotentHint": self.kind == "read",
                "openWorldHint": self.open_world,
            },
        }

    def call(self, arguments: dict) -> dict:
        try:
            data = self.handler(arguments)
        except ToolError as refusal:
            return {"content": [{"type": "text", "text": str(refusal)}], "isError": True}
        more = []
        if isinstance(data, WithContent):
            data, more = data.data, data.content
        text = json.dumps(data, ensure_ascii=False, indent=1)
        return {"content": [{"type": "text", "text": text}, *more], "structuredContent": data}


def plain_text(text) -> str:
    """Without the non-breaking spaces the pages use."""
    return str(text).replace("\u00a0", " ")


def euros_text(cents) -> str:
    """ "€ 1.815,00"."""
    return plain_text(money(cents))


def iso_date(value) -> str | None:
    return value.isoformat() if value else None


def _payment_fields(document) -> dict:
    if document.kind != "invoice" or document.status != "issued":
        return {}
    return {
        "payment_state": document.payment_state,
        "outstanding": euros_text(document.outstanding_cents),
        "overdue": document.is_overdue,
    }


def document_summary(document) -> dict:
    """A document in a list. The customer as the list in the app shows it:
    from the snapshot once issued (invariant 5)."""
    return {
        "id": document.pk,
        "kind": document.kind,
        "status": document.shown_status,
        "number": document.number or None,
        "customer": contact_name(document),
        "issue_date": iso_date(document.issue_date),
        "total": euros_text(document.total_cents),
        **_payment_fields(document),
    }


def _vat_percent(basis_points: int) -> str:
    return f"{plain_decimal(Decimal(basis_points) / 100)}%"


def plain_decimal(value: Decimal) -> str:
    """Decimal("2.500") -> "2.5", Decimal("10.000") -> "10"."""
    return format(value.normalize(), "f")


def document_detail(document) -> dict:
    lines = [
        {
            "description": line.description,
            "quantity": None if line.quantity is None else plain_decimal(line.quantity),
            "unit": line.unit,
            "unit_price": euros_text(line.unit_price_cents),
            "vat": _vat_percent(line.tax_rate_bp),
            # A "verlegd" line is 0%, but not an ordinary one (SPEC.md M18).
            "reverse_charge": line.reverse_charge,
            "line_total": euros_text(line.line_total_cents),
            # What the work was for (#550); None: no project.
            "project": line.project.name if line.project else None,
        }
        for line in document.lines.select_related("project")
    ]
    related = document.related_document
    return {
        **document_summary(document),
        "contact_id": document.contact_id,
        # The line prices include VAT (#362): the total is their sum.
        "prices_include_vat": document.prices_include_vat,
        "attention": document.attention,
        "reference": document.reference,
        "due_date": iso_date(document.due_date),
        "expiry_date": iso_date(document.expiry_date),
        "language": document.language,
        "currency": document.currency,
        "intro_text": document.intro_text,
        "footer_text": document.footer_text,
        "notes": document.notes,
        "lines": lines,
        "subtotal": euros_text(document.subtotal_cents),
        "vat_total": euros_text(document.tax_cents),
        "related_document": None
        if related is None
        else {"id": related.pk, "kind": related.kind, "number": related.number},
        "reopened": document.reopened_at is not None,
    }


def document_from(arguments, **filters) -> Document:
    document_id = arguments.get("id")
    document = (
        Document.objects.with_payment_totals().filter(pk=document_id, **filters).first()
        if isinstance(document_id, int)
        else None
    )
    if document is None:
        raise ToolError(_("Dit document bestaat niet in Huismus, of past niet bij deze actie."))
    return document
