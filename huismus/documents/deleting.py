# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deleting the last issued invoice (SPEC.md invariant 1, #499; decided by
the owner on 2026-12-08, confirmed 2026-12-30).

Only the invoice with the last number of this device's series, and only
while nobody else has it as far as Huismus knows: not mailed, not paid, not
credited, not imported. Its number is free again and the next invoice gets
it, so the series has no gap (invariant 2). Every other invoice is
corrected with a credit note.

An issued row itself is still never deleted: it goes back to draft first
(documents.reopening), and the model and the SQLite trigger let a draft
with a number go only when that number is in ReleasedNumber (migration
0030). All in one transaction: the invoice and its number go together, or
nothing changes.
"""

from django.db import transaction
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings

from .in_transit import no_new_mail
from .models import Document, Kind, RecurringInvoice, ReleasedNumber, Status
from .numbering import NumberingError, holds_last_number, release_last_number
from .reopening import reopen


class DeleteError(Exception):
    """This invoice can't be deleted: a user-facing refusal, not a bug."""


REFUSED = _(
    "Je kunt alleen je laatste factuur verwijderen, zolang hij niet gemaild, betaald of "
    "gecrediteerd is. Corrigeer deze factuur met een creditnota."
)


def _is_still_yours_alone(document: Document) -> bool:
    """An issued invoice made here that went nowhere yet. A mail that failed
    counts as sent: it may have arrived, and its log is never deleted."""
    return (
        document.kind == Kind.INVOICE
        and document.status == Status.ISSUED
        and not document.source
        and document.onderweg_id is None
        and not document.emails.exists()
        and not document.payments.exists()
        # Also a draft credit note: it would be left without its invoice.
        and not document.related_documents.exists()
    )


def _number_parts(document: Document) -> dict:
    """Which number of which sequence issue() gave it, by the settings now.
    After a change of the format it doesn't fit, and the invoice stays."""
    settings = Settings.load()
    issued_on = document.issue_date
    return {
        "template": settings.invoice_number_format,
        "year": issued_on.year if settings.number_reset_yearly and issued_on else None,
        "customer": (document.contact.customer_number if document.contact else "") or "",
        "number": document.number,
    }


def can_delete_issued(document: Document) -> bool:
    """Whether the page offers "Verwijderen". Reads only; delete_issued()
    checks again under the write lock."""
    return _is_still_yours_alone(document) and holds_last_number(
        "invoice", **_number_parts(document)
    )


def delete_issued(document: Document) -> None:
    """Deletes the last issued invoice and frees its number. DeleteError,
    and nothing changed, for any other document."""
    # Read before the transaction: one that starts with a read can't take the
    # write lock any more once another connection wrote ("database is locked").
    parts = _number_parts(document)
    with no_new_mail() as is_being_mailed, transaction.atomic():
        # First the counter: that UPDATE takes SQLite's write lock, so no
        # invoice can be issued, paid or credited between the checks and
        # the delete (the order documents.issuing uses).
        try:
            release_last_number("invoice", **parts)
        except NumberingError as error:
            raise DeleteError(str(REFUSED)) from error
        document.refresh_from_db()
        if is_being_mailed(document) or not _is_still_yours_alone(document):
            raise DeleteError(str(REFUSED))

        ReleasedNumber.objects.create(document_id=document.pk, number=document.number)
        series = list(
            RecurringInvoice.objects.filter(links__document=document).values_list("pk", flat=True)
        )
        reopen(document)
        document.delete()
        # A recurring series copies its latest invoice: without any left it
        # has nothing to make.
        RecurringInvoice.objects.filter(pk__in=series, links__isnull=True).delete()
