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

from dataclasses import dataclass

import segno


def payment_link_for(document) -> str:
    if document.kind != "invoice":
        return ""
    if document.payment_link:
        return document.payment_link
    return (document.business_snapshot or {}).get("payment_link", "")


# About 25 mm on paper (PO, 2026-11-29), but never a square smaller than
# 0.4 mm: a long link makes the code bigger, not finer, so a phone can
# still read it from a printed invoice.
QR_WIDTH_MM = 25
QR_MIN_MODULE_MM = 0.4
QR_BORDER = 4


@dataclass(frozen=True)
class QrCode:
    svg: str  # a data URI
    width_mm: float


def qr_code(link: str) -> QrCode:
    """The link as a QR code for the PDF: black on white with the quiet
    zone of four squares around it that scanners need."""
    code = segno.make(link, error="m")
    modules, _height = code.symbol_size(border=QR_BORDER)
    svg = code.svg_data_uri(scale=1, border=QR_BORDER, dark="#000", light="#fff")
    return QrCode(svg=svg, width_mm=max(QR_WIDTH_MM, round(modules * QR_MIN_MODULE_MM, 1)))
