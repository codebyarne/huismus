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
"""

import base64
import json
import re
import uuid
from dataclasses import dataclass

from django.utils import timezone

from .copy import CopyError, decrypt_with, encrypt_for

FORMAT = 1
EXPENSE = "expense"
KINDS = (EXPENSE,)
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


def expense_item(
    expense, *, letter: str, seq: int, item_id: str, files, known_categories: set[str] | None
) -> dict:
    """The item of an expense just saved on a viewer. files: (name, bytes).
    known_categories: the names in the main device's copy; any other was
    made here, and the main device makes it too. None: not known, so none
    counts as new (the main device then waits rather than make one)."""
    return {
        "format": FORMAT,
        "id": item_id,
        "kind": EXPENSE,
        "letter": letter,
        "seq": seq,
        "made_at": timezone.now().isoformat(),
        "migrations": _migrations(),
        EXPENSE: {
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
                    "category": line.category.name if line.category else "",
                    "new_category": bool(line.category)
                    and known_categories is not None
                    and line.category.name.lower() not in known_categories,
                }
                for line in expense.lines.select_related("category")
            ],
        },
        "files": [
            {"name": name, "data": base64.b64encode(data).decode("ascii")} for name, data in files
        ],
    }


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


def summary(item: dict) -> dict:
    """What a list shows of an item: supplier, date and the gross amount."""
    expense = item.get(EXPENSE) or {}
    lines = expense.get("lines") or []
    return {
        "supplier": str(expense.get("supplier", ""))[:200],
        "date": str(expense.get("date", ""))[:10],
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
