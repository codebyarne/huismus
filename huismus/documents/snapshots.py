# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Business/contact snapshots (SPEC.md invariant 4), shared by every place
that finalizes a customer-facing document — issuing.py's issue() and
quoting.py's send_quote(). Both copy this same data at that moment, never
a live reference, so a later Settings or Contact edit can't change how an
already-sent/issued document renders.
"""

import base64

from huismus.business.models import Settings

CONTENT_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "svg": "image/svg+xml",
}


def business_snapshot(settings: Settings) -> dict:
    snapshot = {
        "business_name": settings.business_name,
        "legal_form": settings.legal_form,
        "address_line1": settings.address_line1,
        "address_line2": settings.address_line2,
        "postal_code": settings.postal_code,
        "city": settings.city,
        "country": settings.country,
        "kvk_number": settings.kvk_number,
        "vat_number": settings.vat_number,
        "iban": settings.iban,
        "bic": settings.bic,
        "account_name": settings.account_name,
        "email": settings.email,
        "phone": settings.phone,
        "website": settings.website,
        # The link on every invoice (#375); documents.payment_link.
        "payment_link": settings.payment_link,
        # The QR code with IBAN and amount is on invoices issued from #375
        # on; one issued before keeps its PDF (documents.payment_link).
        "epc_qr": True,
        # Without any VAT the PDF has no subtotal and no VAT, on documents
        # issued or sent from #595 on; earlier ones keep theirs (documents.pdf).
        "short_without_vat": True,
        # Which letterhead goes behind the PDF (SPEC.md M56). Only the sha256:
        # the file in data/briefpapier/ is named after its content and never
        # changes, and it can be megabytes (business.letterhead).
        "letterhead_sha256": settings.letterhead_sha256,
        "logo_base64": None,
        "logo_content_type": None,
    }
    # The logo is a FileField — a live reference to a mutable file on disk,
    # not data. Copying its bytes in (not built as an Attachment yet, see
    # huismus-intern/STATUS.md M1's note next to logo_upload_to) is what actually makes
    # this a snapshot: a later logo replacement must not change how an
    # already-finalized document renders.
    if settings.logo:
        extension = (settings.logo.name or "").rsplit(".", 1)[-1].lower()
        with settings.logo.open("rb") as logo_file:
            snapshot["logo_base64"] = base64.b64encode(logo_file.read()).decode("ascii")
        snapshot["logo_content_type"] = CONTENT_TYPES.get(extension)
    return snapshot


def imported_business_snapshot(settings: Settings) -> dict:
    """The business snapshot of a document that came in through an import:
    it was issued in another package, so without the payment link and the
    name on the account that are in the settings now, without the QR code
    with IBAN and amount (#375, invariant 5), without the letterhead (M56)
    and with the PDF's usual subtotal and VAT (#595)."""
    return {
        **business_snapshot(settings),
        "payment_link": "",
        "account_name": "",
        "epc_qr": False,
        "short_without_vat": False,
        "letterhead_sha256": "",
    }


def payee_name(document) -> str:
    """Who the customer transfers to: the name on the account, or the
    business name when there is none (SPEC.md M61), as on every document
    from before."""
    snapshot = document.business_snapshot or {}
    return snapshot.get("account_name") or snapshot.get("business_name") or ""


def contact_snapshot(contact) -> dict:
    return {
        "customer_number": contact.customer_number,
        "display_name": contact.display_name,
        "company_name": contact.company_name,
        "first_name": contact.first_name,
        "last_name": contact.last_name,
        "address_line1": contact.address_line1,
        "address_line2": contact.address_line2,
        "postal_code": contact.postal_code,
        "city": contact.city,
        "country": contact.country,
        "email": contact.email,
        "phone": contact.phone,
        "kvk_number": contact.kvk_number,
        "vat_number": contact.vat_number,
    }


def contact_snapshot_for(document) -> dict:
    """The contact snapshot of a document made in Huismus. An invoice or credit
    note also keeps the customer's date of birth, when there is one; a
    quote doesn't show it, so it doesn't keep it either (SPEC.md M54)."""
    snapshot = contact_snapshot(document.contact)
    if document.kind != "quote" and document.contact.birth_date:
        snapshot["birth_date"] = document.contact.birth_date.isoformat()
    return snapshot
