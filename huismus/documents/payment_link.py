# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Your own payment link on an invoice (#375, SPEC.md M37).

Huismus only prints it: on the PDF as a link and a QR code, and in the
mail as {betaallink}. It makes no connection and does not know whether the
customer paid; that stays by hand or from the bank statement (M23).

The link of the invoice itself wins (a payment request with the amount in
it); otherwise the one from the settings, as it was when the invoice was
issued (business snapshot, invariant 5). A snapshot from before this
feature has no link, so an issued invoice never gains one afterwards. A
credit note or a quote never has one: nothing to pay.
"""

import segno


def payment_link_for(document) -> str:
    if document.kind != "invoice":
        return ""
    if document.payment_link:
        return document.payment_link
    return (document.business_snapshot or {}).get("payment_link", "")


def qr_code_svg(link: str) -> str:
    """The link as a QR code, an SVG data URI for the PDF: black on white
    with the quiet zone around it that scanners need."""
    return segno.make(link, error="m").svg_data_uri(scale=4, border=4, dark="#000", light="#fff")
