# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An item: something a viewer added on the road (issue #74, step 5;
docs/plannen/74-synchroniseren.md, "Hoe het werkt" 2).

One item is one file, with its proof inside (an expense with its receipt),
encrypted with the key of the copy (devices.copy) and never changed. The
viewer puts it in the store at

    <letter>/uit/<seq>-<id>.age

where seq counts up per viewer (the order it was made in) and id is the
item's own: the main device takes an item in once (Expense.onderweg_id,
devices.models.RoadItem).

The same content, a list of items, is the file a viewer keeps when it
can't reach its cloud ("Bewaren als bestand", design K08b), which the main
device reads in on the viewer's page (H15).

Inside, plain JSON:

    {"format": 1, "id": "...", "kind": "expense", "letter": "B", "seq": 3,
     "made_at": "...", "migrations": {...},
     "expense": {"date": "2026-12-01", "supplier": "NS", "description": "",
                 "paid_privately": false,
                 "lines": [{"description": "", "amount_cents": 2340,
                            "vat_info_cents": 193, "vat_rate": "9",
                            "category": "Reiskosten", "new_category": false}]},
     "files": [{"name": "bon.jpg", "data": "<base64>"}]}

Amounts are integer cents (hard rule 1), gross (hard rule 7). A category
goes by its name: the main device's own ids are not the viewer's once it
added one.

Step 5b adds three kinds, each with its fields under its own name:
"contact" (the fields of Nieuwe klant; a customer number only when typed),
"hours" (date, customer, description, hours as text with two decimals,
rate_cents) and "trip" (date, origin, destination, purpose, distance_km as
text). Hours name their customer as {"id": <pk in the copy>} for one of
the main device, or {"item": <item id>} for one made on the road, which
the main device took in before (it has a lower seq); "name" is there for
the sentences.

Step 5c adds "invoice" and "quote" (DOCUMENT_FIELDS and DOCUMENT_DATES of
the document as it was issued or sent, its lines with their line totals,
its customer as hours name theirs, the sequence it drew from, and its PDF
as the file) and "mail" (an EmailLog row; its document named as a
customer is, by pk or by its item's id).
"""

import base64
import json
import re
import uuid
from dataclasses import dataclass

from django.utils import timezone
from django.utils.text import capfirst

from .copy import CopyError, decrypt_with, encrypt_for

FORMAT = 1
EXPENSE, CONTACT, HOURS, TRIP = "expense", "contact", "hours", "trip"
INVOICE, QUOTE, MAIL = "invoice", "quote", "mail"
# Step 6b: a viewer that makes no files asks the main device to mail.
MAIL_REQUEST = "mail_request"
# Step 6e: the answers of the welcome questions of a phone that began
# without a main device, always seq 0: the first the main device reads.
WELCOME = "welcome"
WELCOME_SEQ = 0
# Step 6e: a draft of a phone that began goes to the main device when it is
# linked (the owner, 2026-12-06): it is issued there, in the main series.
DRAFT = "draft"
KINDS = (EXPENSE, CONTACT, HOURS, TRIP, INVOICE, QUOTE, MAIL, MAIL_REQUEST, WELCOME, DRAFT)
# What the welcome item holds of the phone's settings: the name, the answer
# about VAT as Je werk has it (overview.onboarding), and what you keep.
WELCOME_SHOWS = ("show_quotes", "show_expenses", "show_hours", "show_mileage")
# Both name a document and end up as an EmailLog there.
MAIL_KINDS = (MAIL, MAIL_REQUEST)
DOCUMENT_KINDS = (INVOICE, QUOTE)
# What an invoice or quote item holds of its document, as it was issued
# or sent on the viewer (step 5c): never changed on the way.
DOCUMENT_FIELDS = (
    "number",
    "attention",
    "reference",
    "payment_link",
    "contact_snapshot",
    "business_snapshot",
    "kor_text_snapshot",
    "reverse_charge_text_snapshot",
    "exempt_text_snapshot",
    "language",
    "currency",
    "intro_text",
    "footer_text",
    "notes",
    "prices_include_vat",
    "subtotal_cents",
    "tax_cents",
    "total_cents",
)
DOCUMENT_DATES = ("issue_date", "due_date", "delivery_date", "expiry_date")
LINE_FIELDS = (
    "position",
    "description",
    "unit",
    "unit_price_cents",
    "tax_rate_bp",
    "reverse_charge",
    "vat_exempt",
    "line_total_cents",
)
MAIL_FIELDS = (
    "to",
    "bcc",
    "subject",
    "body",
    "attachment_name",
    "attachment_sha256",
    "succeeded",
    "error",
    "e_invoice_name",
    "e_invoice_sha256",
    "terms_name",
    "terms_sha256",
)
# What a contact item holds: the fields of Nieuwe klant (contacts.forms).
CONTACT_FIELDS = (
    "customer_number",
    "company_name",
    "first_name",
    "last_name",
    "attention",
    "address_line1",
    "address_line2",
    "postal_code",
    "city",
    "country",
    "email",
    "quote_email",
    "phone",
    "delivery_method",
    "birth_date",
    "kvk_number",
    "vat_number",
    "iban",
    "payment_terms_days",
    "notes",
)
OUT = "uit"
ITEM_NAME = re.compile(r"^(\d{6,})-([0-9a-f-]{36})\.age$")
# Bounds on what is read from the store, which anyone with access to the
# cloud can write to (as devices.copy). A receipt is at most 10 MB
# (expenses.receipts); base64 and JSON add a third.
MAX_ITEM = 16 * 1024 * 1024
MAX_BUNDLE = 512 * 1024 * 1024
BUNDLE = "huismus-onderweg"


class ItemError(CopyError):
    """Not an item of Huismus, or not readable with this key."""


class WrongDevice(ItemError):
    """A kept file (K08b) of another device than the page it is read in on."""


@dataclass(frozen=True)
class Name:
    seq: int
    item_id: str

    def path(self, letter: str) -> str:
        return f"{letter}/{OUT}/{self.seq:06d}-{self.item_id}.age"


def parse_name(name: str) -> Name | None:
    match = ITEM_NAME.match(name)
    if not match:
        return None
    try:
        return Name(int(match[1]), str(uuid.UUID(match[2])))
    except ValueError:
        return None


def pending_name(path) -> Name | None:
    """The name of an item file on the viewer (devices.outbox), whatever its
    suffix (.json, or .wacht while pending): the same <seq>-<id> as in the
    store."""
    return parse_name(f"{path.stem}.age")


def _migrations() -> dict:
    """Per app the last migration this Huismus has, as in a copy's
    manifest: the main device sees from it that an item comes from a newer
    Huismus (design O08, "Bijwerken")."""
    from django.db.migrations.loader import MigrationLoader

    last: dict[str, str] = {}
    for app, name in MigrationLoader(None, ignore_no_migrations=True).disk_migrations:
        if name > last.get(app, ""):
            last[app] = name
    return last


def _envelope(kind: str, fields: dict, *, letter: str, seq: int, item_id: str, files=()) -> dict:
    return {
        "format": FORMAT,
        "id": item_id,
        "kind": kind,
        "letter": letter,
        "seq": seq,
        "made_at": timezone.now().isoformat(),
        "migrations": _migrations(),
        kind: fields,
        "files": [
            {"name": name, "data": base64.b64encode(data).decode("ascii")} for name, data in files
        ],
    }


def expense_item(
    expense, *, letter: str, seq: int, item_id: str, files, known_categories: set[str] | None
) -> dict:
    """The item of an expense just saved on a viewer. files: (name, bytes).
    known_categories: the names in the main device's copy; any other was
    made here, and the main device makes it too. None: not known, so none
    counts as new (the main device then waits rather than make one)."""
    return _envelope(
        EXPENSE,
        {
            "date": expense.date.isoformat(),
            "supplier": expense.supplier,
            "description": expense.description,
            "paid_privately": expense.paid_privately,
            "lines": [
                {
                    "description": line.description,
                    "amount_cents": line.amount_cents,
                    "vat_info_cents": line.vat_info_cents,
                    "vat_rate": line.vat_rate,
                    # Which work (#282); an older main device ignores it.
                    "used_for": line.used_for,
                    # What the costs were for (#234), by name, as the
                    # category; an older main device ignores it.
                    "project": line.project.name if line.project else "",
                    "category": line.category.name if line.category else "",
                    "new_category": bool(line.category)
                    and known_categories is not None
                    and line.category.name.lower() not in known_categories,
                }
                for line in expense.lines.select_related("category", "project")
            ],
        },
        letter=letter,
        seq=seq,
        item_id=item_id,
        files=files,
    )


def contact_item(contact, *, letter: str, seq: int, item_id: str) -> dict:
    """The item of a customer just saved on a viewer."""
    body = {name: getattr(contact, name) for name in CONTACT_FIELDS}
    if contact.birth_date:
        body["birth_date"] = contact.birth_date.isoformat()
    return _envelope(CONTACT, body, letter=letter, seq=seq, item_id=item_id)


def customer_ref(contact) -> dict:
    """How an item names its customer: by the id of his own item when he
    was made on the road (his pk on the viewer means nothing on the main
    device), else by his pk, which the copy shares with the main device."""
    if contact.onderweg_id:
        return {"item": str(contact.onderweg_id), "name": contact.display_name}
    return {"id": contact.pk, "name": contact.display_name}


def hours_item(entry, *, letter: str, seq: int, item_id: str) -> dict:
    """The item of hours just saved on a viewer."""
    body = {
        "date": entry.date.isoformat(),
        "customer": customer_ref(entry.contact),
        "description": entry.description,
        "hours": f"{entry.hours:.2f}",
        "rate_cents": entry.rate_cents,
    }
    return _envelope(HOURS, body, letter=letter, seq=seq, item_id=item_id)


def trip_item(trip, *, letter: str, seq: int, item_id: str) -> dict:
    """The item of a trip just saved on a viewer."""
    body = {
        "date": trip.date.isoformat(),
        "origin": trip.origin,
        "destination": trip.destination,
        "purpose": trip.purpose,
        "distance_km": f"{trip.distance_km:.1f}",
    }
    return _envelope(TRIP, body, letter=letter, seq=seq, item_id=item_id)


def document_ref(document) -> dict:
    """How a mail item names its document: as customer_ref() a customer."""
    label = f"{capfirst(document.get_kind_display())} {document.number}".strip()
    if document.onderweg_id:
        return {"item": str(document.onderweg_id), "name": label}
    return {"id": document.pk, "name": label}


def same_document(ref: dict, other: dict) -> bool:
    """Whether two references (document_ref) name the same document: both by
    its item's id, or both by its pk. A reference without either names
    nothing."""
    for key in ("item", "id"):
        if ref.get(key) is not None or other.get(key) is not None:
            return ref.get(key) is not None and ref.get(key) == other.get(key)
    return False


def document_item(
    document,
    *,
    letter: str,
    seq: int,
    item_id: str,
    pdf: tuple[str, bytes] | None,
    sequence: dict,
) -> dict:
    """The item of an invoice just issued, or a quote just sent, on a
    viewer: the document as it is now, with its lines, its customer, the
    PDF the customer gets, and how far the series is (sequence: kind,
    year, value), so the main device never hands out that number again."""
    fields = {name: getattr(document, name) for name in DOCUMENT_FIELDS}
    for name in DOCUMENT_DATES:
        value = getattr(document, name)
        fields[name] = value.isoformat() if value else None
    fields["status"] = document.status
    fields["customer"] = customer_ref(document.contact)
    fields["sequence"] = sequence
    fields["lines"] = [
        {
            **{name: getattr(line, name) for name in LINE_FIELDS},
            "quantity": None if line.quantity is None else str(line.quantity),
            # The project by name (#550), as for an expense line (#234).
            "project": line.project_name,
        }
        for line in document.lines.select_related("project").order_by("position", "pk")
    ]
    kind = QUOTE if document.kind == "quote" else INVOICE
    # Without a PDF from a viewer that makes none (step 6b): no file.
    files = [pdf] if pdf else []
    return _envelope(kind, fields, letter=letter, seq=seq, item_id=item_id, files=files)


def mail_item(log, *, letter: str, seq: int, item_id: str) -> dict:
    """The item of a mail sent on a viewer (or tried): the EmailLog row,
    with the document it was about."""
    body = {name: getattr(log, name) for name in MAIL_FIELDS}
    body["sent_at"] = log.sent_at.isoformat()
    body["document"] = document_ref(log.document)
    return _envelope(MAIL, body, letter=letter, seq=seq, item_id=item_id)


def mail_request_item(
    document, cleaned: dict, *, terms=None, letter: str, seq: int, item_id: str
) -> dict:
    """The item of Mailen on a viewer that makes no files (step 6b): the
    mail form as it was filled in, and its document. The main device mails
    it as it would mail from its own form (documents.mailing.send_document).
    terms: the terms and conditions the form named (business.terms); the
    main device sends exactly that PDF, or nothing."""
    body = {
        "to": [str(address) for address in cleaned.get("to") or []],
        "subject": str(cleaned.get("subject") or ""),
        "body": str(cleaned.get("body") or ""),
        "bcc_self": cleaned.get("bcc_self") is True,
        "e_invoice": cleaned.get("e_invoice") is True,
        "terms": {"name": terms.name, "sha256": terms.sha256} if terms else None,
        "accept_link": cleaned.get("accept_link") is True,
        "document": document_ref(document),
    }
    return _envelope(MAIL_REQUEST, body, letter=letter, seq=seq, item_id=item_id)


def welcome_item(settings, *, letter: str, item_id: str, later: bool = False) -> dict:
    """The answers of the welcome questions on the phone (step 6e), from
    its own settings at the moment it is linked. later: "Weet ik nog
    niet", which no setting holds (as Je werk, overview.onboarding)."""
    if later:
        vat = "later"
    elif settings.kor_enabled:
        vat = "kor"
    elif settings.vat_exempt:
        vat = "other"
    elif settings.vat_mixed:
        vat = "mixed"
    else:
        vat = "yes"
    fields = {"business_name": settings.business_name, "vat": vat}
    fields.update({name: bool(getattr(settings, name)) for name in WELCOME_SHOWS})
    return _envelope(WELCOME, fields, letter=letter, seq=WELCOME_SEQ, item_id=item_id)


# What a draft holds of its document (step 6e): what you typed. No number,
# no snapshots, no totals: the main device numbers it when it is issued
# there, and works out its totals itself (hard rule 4).
DRAFT_FIELDS = (
    "attention",
    "reference",
    "payment_link",
    "language",
    "currency",
    "intro_text",
    "footer_text",
    "notes",
    "prices_include_vat",
)


def draft_item(document, *, letter: str, seq: int, item_id: str) -> dict:
    """A draft made on a phone that began (step 6e), as it is when the
    phone is linked: no number, no snapshots; its customer, its lines."""
    fields = {name: getattr(document, name) for name in DRAFT_FIELDS}
    for name in DOCUMENT_DATES:
        value = getattr(document, name)
        fields[name] = value.isoformat() if value else None
    fields["document_kind"] = "quote" if document.kind == "quote" else "invoice"
    fields["customer"] = customer_ref(document.contact) if document.contact else None
    fields["lines"] = [
        {
            **{name: getattr(line, name) for name in LINE_FIELDS if name != "line_total_cents"},
            "quantity": None if line.quantity is None else str(line.quantity),
            "project": line.project_name,
        }
        for line in document.lines.select_related("project").order_by("position", "pk")
    ]
    return _envelope(DRAFT, fields, letter=letter, seq=seq, item_id=item_id)


def files_of(item: dict) -> list[tuple[str, bytes]]:
    """The proof inside an item: (name, bytes)."""
    found = []
    for entry in item.get("files") or []:
        try:
            name = str(entry["name"]).replace("/", "_").replace("\\", "_")[:200] or "bonnetje"
            found.append((name, base64.b64decode(entry["data"], validate=True)))
        except (KeyError, TypeError, ValueError) as error:
            raise ItemError(f"bestand in item: {error}") from error
    return found


def without_files(item: dict) -> dict:
    return {key: value for key, value in item.items() if key != "files"}


def body(item: dict) -> dict:
    """The fields of the item's own kind."""
    found = item.get(item.get("kind"))
    return found if isinstance(found, dict) else {}


def contact_name(fields: dict) -> str:
    """A customer's name as Contact.display_name has it."""
    company = str(fields.get("company_name") or "").strip()
    person = f"{fields.get('first_name') or ''} {fields.get('last_name') or ''}".strip()
    return (company or person)[:200]


def summary(item: dict) -> dict:
    """What a list shows of an item (devices.road_titles): an expense's
    supplier, date and gross amount; a customer's name; the customer, date
    and hours of hours; a trip's date, places and kilometers."""
    kind, fields = item.get("kind"), body(item)
    date = str(fields.get("date", ""))[:10]
    if kind == WELCOME:
        return {
            "name": str(fields.get("business_name", ""))[:200],
            "later": fields.get("vat") == "later",
        }
    if kind == CONTACT:
        return {"name": contact_name(fields)}
    if kind == HOURS:
        customer = fields.get("customer") if isinstance(fields.get("customer"), dict) else {}
        return {
            "name": str(customer.get("name", ""))[:200],
            "date": date,
            "hours": str(fields.get("hours", ""))[:10],
        }
    if kind == DRAFT:
        customer = fields.get("customer") if isinstance(fields.get("customer"), dict) else {}
        return {
            "name": str(customer.get("name", ""))[:200],
            "quote": fields.get("document_kind") == "quote",
        }
    if kind in DOCUMENT_KINDS:
        customer = fields.get("customer") if isinstance(fields.get("customer"), dict) else {}
        total = fields.get("total_cents")
        return {
            "number": str(fields.get("number", ""))[:50],
            "name": str(customer.get("name", ""))[:200],
            "date": str(fields.get("issue_date") or "")[:10],
            "amount_cents": total if type(total) is int else 0,
        }
    if kind in MAIL_KINDS:
        document = fields.get("document") if isinstance(fields.get("document"), dict) else {}
        to = fields.get("to", "")
        if isinstance(to, list):
            to = ", ".join(str(address) for address in to)
        return {
            "document": str(document.get("name", ""))[:100],
            "to": str(to)[:300],
        }
    if kind == TRIP:
        return {
            "date": date,
            "origin": str(fields.get("origin", ""))[:200],
            "destination": str(fields.get("destination", ""))[:200],
            "km": str(fields.get("distance_km", ""))[:10],
        }
    lines = fields.get("lines") or []
    return {
        "supplier": str(fields.get("supplier", ""))[:200],
        "date": date,
        "amount_cents": sum(int(line.get("amount_cents") or 0) for line in lines),
    }


def encode(item: dict) -> bytes:
    return json.dumps(item, separators=(",", ":")).encode()


def decode(data: bytes) -> dict:
    try:
        item = json.loads(data)
    except ValueError as error:
        raise ItemError(f"geen item: {error}") from error
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        raise ItemError("geen item")
    try:
        item["id"] = str(uuid.UUID(item["id"]))
    except ValueError as error:
        raise ItemError("geen id") from error
    if not isinstance(item.get("seq"), int) or not isinstance(item.get("letter"), str):
        raise ItemError("geen volgnummer of letter")
    return item


def seal(identity: str, item: dict) -> bytes:
    return encrypt_for(identity, encode(item))


def open_sealed(identity: str, data: bytes) -> dict:
    return decode(decrypt_with(identity, data))


def bundle(identity: str, letter: str, items: list[dict]) -> bytes:
    """The file of K08b: every item that isn't in the cloud, in one."""
    content = {"format": FORMAT, "kind": BUNDLE, "letter": letter, "items": items}
    return encrypt_for(identity, json.dumps(content, separators=(",", ":")).encode())


def open_bundle(identity: str, data: bytes) -> tuple[str, list[dict]]:
    """(letter, items) of a file of K08b. ItemError for anything else."""
    try:
        content = json.loads(decrypt_with(identity, data))
    except (CopyError, ValueError) as error:
        raise ItemError(str(error)) from error
    if not isinstance(content, dict) or content.get("kind") != BUNDLE:
        raise ItemError("geen bestand van onderweg")
    letter = content.get("letter")
    raw = content.get("items")
    if not isinstance(letter, str) or not isinstance(raw, list):
        raise ItemError("geen bestand van onderweg")
    return letter, [decode(encode(item)) for item in raw if isinstance(item, dict)]
