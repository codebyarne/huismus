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

from .snapshots import payee_name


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


def qr_code(data: str) -> QrCode:
    """A payment link or an EPC payload as a QR code for the PDF: black,
    without a background, so the user's letterhead shows through (M56). With
    the quiet zone of four squares around it that scanners need and error
    correction M (as EPC069-12 asks)."""
    code = segno.make(data, error="m", encoding="utf-8")
    modules, _height = code.symbol_size(border=QR_BORDER)
    svg = code.svg_data_uri(scale=1, border=QR_BORDER, dark="#000", light=None)
    return QrCode(svg=svg, width_mm=max(QR_WIDTH_MM, round(modules * QR_MIN_MODULE_MM, 1)))


# EPC069-12 v3.0 (European Payments Council, 13 September 2022): the data a
# bank app reads to fill in a transfer. Not every bank app reads it, so the
# PDF shows the same data as text (the payment sentence with the IBAN).
EPC_MAX_BYTES = 331
EPC_MAX_NAME = 70
EPC_MAX_CENTS = 99_999_999_999


def epc_payload(document) -> str:
    """The text of the EPC QR code for an issued invoice, or "" when it has
    none: a credit note or quote, no IBAN, not in euros, nothing to pay, or
    issued before this code was on invoices (no "epc_qr" in the snapshot).
    The amount is the invoice's total, the description its number."""
    snapshot = document.business_snapshot or {}
    iban = (snapshot.get("iban") or "").replace(" ", "").upper()
    if (
        document.kind != "invoice"
        or not snapshot.get("epc_qr")
        or not iban
        or document.currency != "EUR"
        or not 1 <= document.total_cents <= EPC_MAX_CENTS
    ):
        return ""
    cents = document.total_cents
    name = " ".join(payee_name(document).split())[:EPC_MAX_NAME]
    elements = [
        "BCD",
        "002",  # version 2: the BIC may be left out within the EEA
        "1",  # UTF-8
        "SCT",
        (snapshot.get("bic") or "").replace(" ", "").upper(),
        name,
        iban,
        f"EUR{cents // 100}.{cents % 100:02d}",
        "",  # purpose
        "",  # structured reference; the number goes in the line after it
        document.number,
    ]
    # "The last populated element is not followed by any ... separator":
    # on a draft's preview the number is still empty.
    while not elements[-1]:
        elements.pop()
    payload = "\n".join(elements)
    # A name of many multi-byte characters can go over the limit: shorten it.
    while len(payload.encode()) > EPC_MAX_BYTES and elements[5]:
        elements[5] = elements[5][:-1]
        payload = "\n".join(elements)
    return payload
