# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The outbox of a viewer (issue #74, step 5; design O01 to O05, K08b).

What you add on a viewer is saved here as usual, and kept as an item
(devices.items) in DATA_DIR/devices-onderweg/: this installation's own,
never in a copy or a backup (core.backup leaves out names starting with
"devices"). From there it goes to the store, one file per item, as soon
as the cloud can be reached.

The viewer's database is replaced by every copy of the main device
(devices.apply). After that, after_copy() looks in the copy what became of
each item (devices.models.RoadItem): taken over, and it goes, also from
the store; or not yet, and it is put back in the database, so the lists
keep showing it, with its state:

- NOT_IN_CLOUD: "Nog niet in je cloud" (only on this device: lost with it)
- NOT_ON_MAIN:  "Nog niet op je hoofdapparaat" (safe in the cloud)
- WAITING:      "Je hoofdapparaat kon dit niet overnemen. Bekijk het daar."
"""

import json
import logging
import threading
import uuid
from pathlib import Path

from django.conf import settings
from django.db import transaction

from huismus.core.private_files import write_owner_only

from . import identity, items
from .store import Taken

logger = logging.getLogger("huismus.devices")

FOLDER_NAME = "devices-onderweg"
UPLOADED = ".in-cloud"
NOT_IN_CLOUD, NOT_ON_MAIN, WAITING = "not_in_cloud", "not_on_main", "waiting"
# A draft made here (step 5c): never sent, until it is issued.
ONLY_HERE = "only_here"

_lock = threading.Lock()


def folder() -> Path:
    return Path(settings.DATA_DIR) / FOLDER_NAME


def _item_path(seq: int, item_id: str) -> Path:
    return folder() / f"{seq:06d}-{item_id}.json"


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return default


def _write_json(path: Path, value) -> None:
    folder().mkdir(exist_ok=True)
    write_owner_only(path, json.dumps(value))


def _next_seq() -> int:
    """Counts up for good: a number is never used twice, also not after
    its item went."""
    counter = folder() / "volgnummer"
    last = _read_json(counter, 0)
    seq = (last if isinstance(last, int) else 0) + 1
    _write_json(counter, seq)
    return seq


def entries() -> list[dict]:
    """The items on this device, oldest first: {seq, id, path, in_cloud}."""
    found = []
    if not folder().is_dir():
        return found
    for path in sorted(folder().glob("*.json")):
        name = items.parse_name(path.stem + ".age")
        if name is None:
            continue
        found.append(
            {
                "seq": name.seq,
                "id": name.item_id,
                "path": path,
                "in_cloud": path.with_suffix(UPLOADED).exists(),
            }
        )
    return found


def load(entry: dict) -> dict:
    return items.decode(entry["path"].read_bytes())


def known_categories() -> set[str] | None:
    """The category names in the last copy, lowercase (devices.items); None
    before a copy said so."""
    names = _read_json(folder() / "categorieen.json", None)
    return set(names) if isinstance(names, list) else None


def _add(made, build) -> dict:
    """What was just saved on this viewer (an expense, customer, hours or a
    trip) becomes an item, the next in this device's order: a customer
    made here always comes before the hours that use him. build(letter=,
    seq=, item_id=) makes the item. Its id goes on what was saved, so the
    lists show its state."""
    with _lock:
        seq = _next_seq()
        item_id = str(uuid.uuid4())
        item = build(letter=identity.this_device_letter(), seq=seq, item_id=item_id)
        folder().mkdir(exist_ok=True)
        write_owner_only(_item_path(seq, item_id), items.encode(item).decode())
    # The id goes on it after the file is written. Cut off in between, it
    # only lacks its state until the next copy, which replaces it with the
    # item put back (after_copy): never one twice.
    made.onderweg_id = uuid.UUID(item_id)
    made.save(update_fields=["onderweg_id", "updated_at"])
    return item


def add_expense(expense) -> dict:
    """An expense just saved on this viewer, with its receipts."""
    files = []
    for attachment in expense.attachments.all():
        with attachment.file.open("rb") as file:
            files.append((attachment.filename, file.read()))
    item = _add(
        expense,
        lambda **where: items.expense_item(
            expense, files=files, known_categories=known_categories(), **where
        ),
    )
    _remember_local([a.file.name for a in expense.attachments.all()])
    return item


def add_contact(contact) -> dict:
    return _add(contact, lambda **where: items.contact_item(contact, **where))


def add_hours(entry) -> dict:
    return _add(entry, lambda **where: items.hours_item(entry, **where))


def add_trip(trip) -> dict:
    return _add(trip, lambda **where: items.trip_item(trip, **where))


# An invoice or quote's item while its number isn't committed yet: never
# listed, sent or counted (finalize, settle).
PENDING = ".wacht"


def _write_with_id(item_id: str, build, *, pending: bool = False) -> Path:
    """As _add(), for what has its id already (it can't be saved again)."""
    with _lock:
        seq = _next_seq()
        item = build(letter=identity.this_device_letter(), seq=seq, item_id=item_id)
        folder().mkdir(exist_ok=True)
        path = _item_path(seq, item_id)
        if pending:
            path = path.with_suffix(PENDING)
        write_owner_only(path, items.encode(item).decode())
    return path


def finalize(path: Path) -> None:
    """The number of a pending item is committed: its series counts it,
    then the item may go."""
    item = items.decode(path.read_bytes())
    remember_sequence(items.body(item).get("sequence"))
    path.rename(path.with_suffix(".json"))


def settle() -> None:
    """A pending item left by a request cut off: kept when its document was
    issued or sent (the commit happened), else removed (it never was)."""
    from huismus.documents.models import Document

    if not folder().is_dir():
        return
    for path in sorted(folder().glob(f"*{PENDING}")):
        name = items.pending_name(path)
        committed = (
            name is not None
            and Document.objects.filter(onderweg_id=name.item_id).exclude(status="draft").exists()
        )
        if committed:
            finalize(path)
        else:
            path.unlink(missing_ok=True)


def add_document(document, pdf: tuple[str, bytes] | None, sequence: dict) -> Path:
    """An invoice just issued, or a quote just sent, on this viewer (step
    5c): its item has the draft's own id (Document.onderweg_id), which the
    lists already show. Inside the issuing transaction
    (road_documents._on_the_road), so pending until finalize(): returns the
    file, so a rollback can take it away again."""
    path = _write_with_id(
        str(document.onderweg_id),
        lambda **where: items.document_item(document, pdf=pdf, sequence=sequence, **where),
        pending=True,
    )
    known = _read_json(folder() / IDS, {})
    known[str(document.onderweg_id)] = document.pk
    _write_json(folder() / IDS, known)
    return path


def add_mail(log) -> Path:
    """A mail just sent (or tried) on this viewer, saved with its id
    (EmailLog.onderweg_id: it never changes after): an item for the main
    device's administration."""
    return _write_with_id(str(log.onderweg_id), lambda **where: items.mail_item(log, **where))


def add_mail_request(document, cleaned: dict) -> Path:
    """Mailen on a viewer that makes no files (step 6b): an item that asks
    the main device to mail the document."""
    item_id = str(uuid.uuid4())
    return _write_with_id(
        item_id, lambda **where: items.mail_request_item(document, cleaned, **where)
    )


def mail_asked(document) -> bool:
    """A mail of this document waits for the main device (design P04)."""
    wanted = items.document_ref(document)
    for entry in entries():
        try:
            item = load(entry)
        except (OSError, ValueError, items.ItemError):
            continue
        if item.get("kind") != items.MAIL_REQUEST:
            continue
        ref = items.body(item).get("document")
        if isinstance(ref, dict) and items.same_document(ref, wanted):
            return True
    return False


SEQUENCES = "reeks.json"
# Item id -> the id its document had here, to put it back with the same
# address (after_copy).
IDS = "ids.json"
DRAFTS = "concepten.json"
# Drafts that couldn't be put back after a copy: kept for the next one.
DRAFTS_LEFT = "concepten-niet-terug.json"
# Drafts whose customer is gone on the main device (product-owner agent
# 2026-12-03): the editor says so.
CUSTOMER_GONE = "klant-weg.json"
# Ids from here up are this viewer's own (lift_ids): a copy's rows have
# lower ones, so a draft keeps its id, and the editor its address, when a
# copy comes in.
OWN_IDS = 1_000_000_000
OWN_ID_TABLES = ("documents_document", "documents_documentline")


def remember_sequence(sequence) -> None:
    """How far this device's series is, kept outside the database: a copy
    may come in before the main device took the number over, with the
    counter still lower (step 5c, hard rule 3)."""
    if not isinstance(sequence, dict):
        return
    # Per sequence (kind and year) only the highest: the file stays small.
    known = {}
    for entry in _read_json(folder() / SEQUENCES, []) + [sequence]:
        if isinstance(entry, dict) and type(entry.get("value")) is int:
            key = (entry.get("kind"), entry.get("year"))
            if entry["value"] > known.get(key, {}).get("value", 0):
                known[key] = entry
    _write_json(folder() / SEQUENCES, list(known.values()))


def raise_sequences() -> None:
    """After a copy: this device's series at least as far as it ever was."""
    from .road_documents import raise_sequence

    series = identity.this_series()
    for sequence in _read_json(folder() / SEQUENCES, []):
        raise_sequence(series, sequence)


def add_and_send(made, add) -> bool:
    """After Opslaan on a viewer: add(made) makes the item, which is sent at
    once in the background. Returns whether this device is offline, so the
    page says it goes later (design O01b)."""
    from . import state as device_state
    from . import sync

    add(made)
    if not sync.busy():
        sync.run_in_background(sync.viewer_round)
    return device_state.load().offline


# Step 6e: "Weet ik nog niet" on the welcome questions of a phone that
# began, which no setting holds.
WELCOME_LATER = "welkom-later"


def answered_later() -> bool:
    """The answer "Weet ik nog niet" on the welcome questions (T02)."""
    return (folder() / WELCOME_LATER).exists()


def set_answered_later(later: bool) -> None:
    path = folder() / WELCOME_LATER
    if later:
        folder().mkdir(exist_ok=True)
        write_owner_only(path, "1")
    else:
        path.unlink(missing_ok=True)


def _rewrite(letter: str) -> None:
    """Every item here with this letter; the welcome item and the drafts
    sent along (made by link_begun) go. Under _lock."""
    for entry in entries():
        item = load(entry)
        if item.get("kind") in (items.WELCOME, items.DRAFT):
            entry["path"].unlink(missing_ok=True)
            continue
        item["letter"] = letter
        write_owner_only(entry["path"], items.encode(item).decode())


def link_begun(letter: str) -> None:
    """A phone that began is linked (step 6e), before anything goes to the
    cloud: what it added gets its letter, the answers of its welcome
    questions go first (seq 0), and its drafts go along after what they
    name (the owner, 2026-12-06), to be issued on the main device."""
    from huismus.business.models import Settings

    from .road_documents import own_drafts

    with _lock:
        _rewrite(letter)
        folder().mkdir(exist_ok=True)
        welcome_id = str(uuid.uuid4())
        welcome = items.welcome_item(
            Settings.load(), letter=letter, item_id=welcome_id, later=answered_later()
        )
        write_owner_only(_item_path(items.WELCOME_SEQ, welcome_id), items.encode(welcome).decode())
        for document in own_drafts().select_related("contact").order_by("pk"):
            seq, item_id = _next_seq(), str(document.onderweg_id)
            draft = items.draft_item(document, letter=letter, seq=seq, item_id=item_id)
            write_owner_only(_item_path(seq, item_id), items.encode(draft).decode())


def back_to_begun() -> None:
    """The main device refused the claim of a phone that began (K03): what
    it added is as it was before, without a letter; the welcome item and
    the drafts sent along go (the drafts themselves are still here)."""
    with _lock:
        _rewrite(identity.BEGUN)


def not_in_cloud() -> int:
    return sum(1 for entry in entries() if not entry["in_cloud"])


def upload(store, key: str, letter: str) -> int:
    """Every item not yet in the store, in order, and the ones taken over
    out of it. CloudError when the store can't be reached: the rest waits
    for the next time. Returns how many went up."""
    settle()
    gone_file = folder() / "weg.json"
    for path in _read_json(gone_file, []):
        store.remove(path)
    if folder().is_dir():
        gone_file.unlink(missing_ok=True)
    sent = 0
    for entry in entries():
        if entry["in_cloud"]:
            continue
        item = load(entry)
        if letter == identity.BEGUN or item.get("letter") != letter:
            # Never an item without this device's letter (step 6e: a phone
            # that began gives them its letter when it is linked, link_begun).
            logger.warning("Item %s heeft niet de letter %s", entry["id"], letter)
            continue
        name = items.Name(entry["seq"], entry["id"])
        try:
            store.put(name.path(letter), items.seal(key, item))
        except Taken:
            pass  # sent before, the marker got lost
        entry["path"].with_suffix(UPLOADED).touch()
        sent += 1
    return sent


def states() -> dict[str, str]:
    """Item id -> its state, for the lists (O04, O05); a draft made here
    "Alleen op dit apparaat" by its own id."""

    from .models import RoadItem
    from .road_documents import own_drafts

    found = {
        str(onderweg_id): ONLY_HERE
        for onderweg_id in own_drafts().values_list("onderweg_id", flat=True)
    }
    begun = identity.has_begun()
    found.update(
        {
            entry["id"]: (
                ONLY_HERE if begun else NOT_ON_MAIN if entry["in_cloud"] else NOT_IN_CLOUD
            )
            for entry in entries()
        }
    )
    if found:
        letter = identity.this_device_letter()
        for item_id in RoadItem.objects.filter(
            letter=letter, state=RoadItem.WAITING, item_id__in=list(found)
        ).values_list("item_id", flat=True):
            found[str(item_id)] = WAITING
    return found


def after_copy() -> None:
    """A new copy is in place: forget what the main device took over, put
    the rest back in the database. sync._viewer_round calls this right
    after apply.put_in_place."""
    from huismus.expenses.models import ExpenseCategory

    from .models import RoadItem

    folder().mkdir(exist_ok=True)
    _write_json(
        folder() / "categorieen.json",
        [name.lower() for name in ExpenseCategory.objects.values_list("name", flat=True)],
    )
    lift_ids()
    raise_sequences()
    letter = identity.this_device_letter()
    current = entries()
    taken = {
        str(item_id)
        for item_id in RoadItem.objects.filter(
            letter=letter, state=RoadItem.TAKEN, item_id__in=[entry["id"] for entry in current]
        ).values_list("item_id", flat=True)
    }
    gone = _read_json(folder() / "weg.json", [])
    _forget_local_files()
    for entry in current:
        if entry["id"] in taken:
            gone.append(items.Name(entry["seq"], entry["id"]).path(letter))
            entry["path"].unlink(missing_ok=True)
            entry["path"].with_suffix(UPLOADED).unlink(missing_ok=True)
            continue
        try:
            replay(load(entry))
        except Exception:
            # Only what the lists show: the item stays in the outbox, goes
            # to the cloud and counts on K08b; the next copy tries again.
            logger.exception("Item %s terugzetten mislukt", entry["id"])
    if gone:
        _write_json(folder() / "weg.json", gone)
    restore_drafts()


def replay(item: dict) -> None:
    """An item back in the database of this viewer, to be seen. Not through
    the form: it was checked when it was saved here, and only the main
    device decides whether it fits. In order (after_copy), so a customer
    made here is back before his hours."""
    kind = item.get("kind")
    if kind == items.CONTACT:
        return _replay_contact(item)
    if kind == items.HOURS:
        return _replay_hours(item)
    if kind == items.TRIP:
        return _replay_trip(item)
    if kind in (items.WELCOME, items.DRAFT):
        # Step 6e: the answers live in the settings; a draft that went to
        # the main device comes back with its copy, as a draft of home.
        return None
    if kind == items.MAIL_REQUEST:
        # Nothing to put back: only the main device mails it, and the
        # document's page reads it from here (mail_asked).
        return None
    if kind in items.DOCUMENT_KINDS or kind == items.MAIL:
        return _replay_document(item)
    return _replay_expense(item)


def _replay_document(item: dict) -> None:
    """An invoice, quote or mail of this viewer the main device hasn't taken
    in yet: back as it was issued (the PDF the customer got included), with
    the id it had here, through the same code the main device takes it in
    with (road_documents.make)."""
    from huismus.documents.models import Document, EmailLog

    from .road_documents import Wait, make

    model = EmailLog if item.get("kind") == items.MAIL else Document
    if model.objects.filter(onderweg_id=item["id"]).exists():
        return
    pk = _read_json(folder() / IDS, {}).get(item["id"]) if model is Document else None
    if pk is not None and Document.objects.filter(pk=pk).exists():
        pk = None
    try:
        with transaction.atomic():
            made = make(item, items.files_of(item), pk=pk)
    except Wait as wait:
        raise ValueError(f"{item['id']} wacht: {wait.reason}") from None
    if model is Document:
        _remember_local([a.file.name for a in made.attachments.all()])


# -- Drafts made here (step 5c) ----------------------------------------------------------


def _draft_values(instance, skip=()) -> dict:
    from django.core.serializers.json import DjangoJSONEncoder

    values = {}
    for field in instance._meta.concrete_fields:
        if field.primary_key or field.name in skip or field.is_relation:
            continue
        values[field.name] = getattr(instance, field.attname)
    return json.loads(json.dumps(values, cls=DjangoJSONEncoder))


def keep_drafts() -> None:
    """Before a copy replaces the database (devices.apply, behind its gate):
    every draft made here, with its lines, its customer and its id. They
    are this device's only ("Alleen op dit apparaat"): never in the cloud,
    a copy or a backup. A draft that couldn't be put back last time stays."""
    from .items import customer_ref
    from .road_documents import own_drafts

    if not identity.is_viewer():
        return
    drafts = []
    settle()
    sent = {entry["id"] for entry in entries() if load(entry).get("kind") == items.DRAFT}
    for document in own_drafts().select_related("contact"):
        if str(document.onderweg_id) in sent:
            # Gone to the main device when this phone was linked (step 6e).
            continue
        drafts.append(
            {
                "pk": document.pk,
                "document": _draft_values(document),
                "customer": customer_ref(document.contact) if document.contact else None,
                "lines": [
                    {"pk": line.pk, "line": _draft_values(line)}
                    for line in document.lines.order_by("position", "pk")
                ],
            }
        )
    here = {draft["document"]["onderweg_id"] for draft in drafts}
    for draft in _read_json(folder() / DRAFTS_LEFT, []):
        if draft["document"]["onderweg_id"] not in here:
            drafts.append(draft)
    _write_json(folder() / DRAFTS, drafts)


def restore_drafts() -> None:
    """After a copy (after_copy): the drafts made here back, with their ids.
    One whose customer is gone on the main device stays, without a
    customer (product-owner agent 2026-12-03); an archived one stays
    chosen."""
    left, customer_gone = [], set(_read_json(folder() / CUSTOMER_GONE, []))
    for draft in _read_json(folder() / DRAFTS, []):
        try:
            if _restore_draft_without_customer(draft):
                customer_gone.add(draft["document"]["onderweg_id"])
        except Exception:
            logger.exception("Concept terugzetten mislukt")
            left.append(draft)
    _write_json(folder() / DRAFTS_LEFT, left)
    _write_json(folder() / CUSTOMER_GONE, sorted(customer_gone))


def _restore_draft_without_customer(draft: dict) -> bool:
    """One draft back. True when it had a customer who is gone here."""
    from huismus.contacts.models import Contact
    from huismus.documents.models import Document, DocumentLine

    from .road_forms import customer_of_the_road

    values = dict(draft["document"])
    if Document.objects.filter(onderweg_id=values["onderweg_id"]).exists():
        return False
    ref = draft.get("customer")
    contact = None
    if ref:
        if "item" in ref:
            contact = customer_of_the_road(ref)
        else:
            contact = Contact.objects.filter(pk=ref.get("id")).first()
    pk = draft["pk"] if not Document.objects.filter(pk=draft["pk"]).exists() else None
    with transaction.atomic():
        document = Document(pk=pk, contact=contact)
        _set_values(document, values)
        document.save()
        for entry in draft["lines"]:
            line_pk = entry["pk"]
            if DocumentLine.objects.filter(pk=line_pk).exists():
                line_pk = None
            line = DocumentLine(pk=line_pk, document=document)
            _set_values(line, entry["line"])
            line.save()
    return bool(ref) and contact is None


def _set_values(instance, values: dict) -> None:
    for field in instance._meta.concrete_fields:
        if field.name in values and not field.primary_key and not field.is_relation:
            setattr(instance, field.attname, field.to_python(values[field.name]))


def customer_gone(document) -> bool:
    """The editor's "De klant van dit concept bestaat niet meer op je
    hoofdapparaat.": a draft of this device that lost its customer."""
    return (
        document.contact_id is None
        and document.onderweg_id is not None
        and str(document.onderweg_id) in _read_json(folder() / CUSTOMER_GONE, [])
    )


def drafts_here() -> int:
    """How many drafts are on this device only (K08, K10)."""
    from .road_documents import own_drafts

    return own_drafts().count()


def lift_ids() -> None:
    """New rows of a document or line made here get ids from OWN_IDS up
    (SQLite's AUTOINCREMENT counter), never one a copy uses."""
    from django.db import connection

    with connection.cursor() as cursor:
        for table in OWN_ID_TABLES:
            cursor.execute("SELECT seq FROM sqlite_sequence WHERE name = %s", [table])
            row = cursor.fetchone()
            if row is None:
                cursor.execute(
                    "INSERT INTO sqlite_sequence (name, seq) VALUES (%s, %s)", [table, OWN_IDS]
                )
            elif row[0] < OWN_IDS:
                cursor.execute(
                    "UPDATE sqlite_sequence SET seq = %s WHERE name = %s", [OWN_IDS, table]
                )


def _replay_contact(item: dict) -> None:
    from huismus.contacts.models import Contact

    if Contact.objects.filter(onderweg_id=item["id"]).exists():
        return
    fields = items.body(item)
    contact = Contact(onderweg_id=uuid.UUID(item["id"]))
    for name in items.CONTACT_FIELDS:
        if name in fields and fields[name] is not None:
            setattr(contact, name, fields[name])
    contact.save()


def _replay_hours(item: dict) -> None:
    from decimal import Decimal

    from huismus.contacts.models import Contact
    from huismus.hours.models import TimeEntry

    if TimeEntry.objects.filter(onderweg_id=item["id"]).exists():
        return
    fields = items.body(item)
    ref = fields.get("customer") or {}
    if "item" in ref:
        from .road_forms import customer_of_the_road

        contact = customer_of_the_road(ref)
    else:
        contact = Contact.objects.filter(pk=ref.get("id")).first()
    if contact is None:
        # after_copy() catches this: the item stays in the outbox and goes
        # to the cloud; only the list doesn't show it this time.
        raise ValueError(f"klant van uren {item['id']} niet gevonden")
    TimeEntry.objects.create(
        date=fields.get("date"),
        contact=contact,
        description=str(fields.get("description", "")),
        hours=Decimal(str(fields.get("hours"))),
        rate_cents=fields.get("rate_cents"),
        onderweg_id=uuid.UUID(item["id"]),
    )


def _replay_trip(item: dict) -> None:
    from decimal import Decimal

    from huismus.mileage.models import Trip

    if Trip.objects.filter(onderweg_id=item["id"]).exists():
        return
    fields = items.body(item)
    Trip.objects.create(
        date=fields.get("date"),
        origin=str(fields.get("origin", "")),
        destination=str(fields.get("destination", "")),
        purpose=str(fields.get("purpose", "")),
        distance_km=Decimal(str(fields.get("distance_km"))),
        onderweg_id=uuid.UUID(item["id"]),
    )


def _replay_expense(item: dict) -> None:
    from huismus.expenses.lines import ExpenseLineInput, create_expense
    from huismus.expenses.models import Expense, ExpenseCategory

    from .intake import attach

    if Expense.objects.filter(onderweg_id=item["id"]).exists():
        return
    expense = item.get(items.EXPENSE) or {}
    lines = []
    for line in expense.get("lines") or []:
        name = str(line.get("category") or "")
        category = None
        if name:
            category = ExpenseCategory.objects.filter(name__iexact=name).first()
            if category is None and line.get("new_category"):
                category = ExpenseCategory.at_the_bottom(name)
        lines.append(
            ExpenseLineInput(
                description=str(line.get("description", "")),
                amount_cents=int(line.get("amount_cents") or 0),
                vat_info_cents=line.get("vat_info_cents"),
                category=category,
                vat_rate=str(line.get("vat_rate") or ""),
            )
        )
    with transaction.atomic():
        saved = create_expense(
            lines,
            date=expense.get("date"),
            supplier=str(expense.get("supplier", "")),
            description=str(expense.get("description", "")),
            paid_privately=bool(expense.get("paid_privately")),
            onderweg_id=uuid.UUID(item["id"]),
        )
        attach(saved, items.files_of(item))
    _remember_local([a.file.name for a in saved.attachments.all()])


# The receipts of items put back in the database: the next copy has no
# row for them, so after_copy() removes them before putting the items back
# again. Never a file a row of the copy uses (the main device may have
# taken the item over with the same name and content).
LOCAL_FILES = "lokaal.json"


def _remember_local(names: list[str]) -> None:
    known = _read_json(folder() / LOCAL_FILES, [])
    _write_json(folder() / LOCAL_FILES, sorted(set(known) | set(names)))


def _forget_local_files() -> None:
    from huismus.core.models import Attachment

    data_dir = Path(settings.DATA_DIR).resolve()
    for name in _read_json(folder() / LOCAL_FILES, []):
        if Attachment.objects.filter(file=name).exists():
            continue
        path = (data_dir / name).resolve()
        if data_dir in path.parents:
            path.unlink(missing_ok=True)
    _write_json(folder() / LOCAL_FILES, [])


def bundle(key: str) -> bytes:
    """K08b: every item not in the cloud, as one file."""
    pending = [load(entry) for entry in entries() if not entry["in_cloud"]]
    return items.bundle(key, identity.this_device_letter(), pending)


def mark_kept() -> None:
    """After Bewaren als bestand (K08b): these items are in the file the user
    takes to the main device. Opnieuw koppelen may empty this device then
    (product-owner agent 2026-12-02, 8)."""
    ids = [entry["id"] for entry in entries() if not entry["in_cloud"]]
    _write_json(folder() / "bewaard.json", ids)


def may_empty() -> bool:
    """Nothing would be lost: every item is in the cloud or in a kept file."""
    kept = set(_read_json(folder() / "bewaard.json", []))
    return all(entry["in_cloud"] or entry["id"] in kept for entry in entries())


def clear() -> None:
    """Opnieuw koppelen: only once nothing waits to go to the cloud."""
    import shutil

    shutil.rmtree(folder(), ignore_errors=True)
