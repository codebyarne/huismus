# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One transfer for several invoices (#255): how its amount is laid over
them. Each invoice gets what is open on it, in the order given (the
caller passes them oldest first); the last one that gets something takes
what is left, so less leaves the rest open there and more is paid too much
on it, as with one invoice. An invoice the money doesn't reach gets
nothing and is left out.

Pure: integer cents in, integer cents out (CLAUDE.md rule 1). What is open
comes from the caller (`reading.open_invoices`), the one place it is
computed.
"""

from .matching import OpenInvoice


def split(amount_cents: int, invoices: list[OpenInvoice]) -> list[tuple[OpenInvoice, int]]:
    if amount_cents <= 0:
        raise ValueError("only money coming in pays an invoice")
    if not invoices:
        raise ValueError("no invoice to pay")
    parts = []
    left = amount_cents
    for invoice in invoices[:-1]:
        if left <= invoice.outstanding_cents:
            break
        parts.append((invoice, invoice.outstanding_cents))
        left -= invoice.outstanding_cents
    # What is left goes onto the next one: all of it, less or more than is
    # open there.
    parts.append((invoices[len(parts)], left))
    return parts
