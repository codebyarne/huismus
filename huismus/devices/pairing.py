# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linking a viewer with a code (issue #74, step 4; design H06, K02, K03).

The main device is never reachable from the internet, so the two devices
only meet in the store (devices.store), each with its own access to it:

1. The main device makes a link code ("7KQ-M4P-29X") and puts an offer in
   koppelen/<hash of the code>.age: the letter for the new device, when it
   expires, the main device's name. The offer is encrypted with the copy's
   key, which only the manifest has, which only the recovery code opens.
2. The viewer, with the same cloud, the recovery code and the link code,
   opens the newest manifest (wrong code: K03b), finds the offer (no offer,
   or expired: K03), and claims the letter by writing <letter>/gekoppeld.age.
   That file is never replaced (store.put without replace): of two devices
   with the same code, only the first gets the letter.
3. The main device sees the claim ("Kijk of hij gekoppeld is", and every
   round of devices.sync) and adds the device.

Expired is decided by the time in the offer, which the viewer checks
itself: the code is refused once that time has passed, also when the
picture of the QR code is still around (product-owner agent 2026-12-01,
H06b). A code works once: after the claim the letter is taken.
"""

import hashlib
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from huismus.core import cloud_backups

from . import copy, letters
from . import state as device_state
from .models import Device
from .store import Missing, Taken

LIFETIME = timedelta(minutes=10)
LINK_FOLDER = "koppelen"
CODE_LENGTH = 9


class LinkError(Exception):
    """Why linking didn't work, for the viewer's page."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


# LinkError.kind
NO_COPY, WRONG_RECOVERY_CODE, WRONG_LINK_CODE = "no_copy", "recovery", "link"


def normalise(text: str) -> str:
    return "".join(char for char in text.upper() if char.isalnum())


def grouped(code: str) -> str:
    """7KQ-M4P-29X: how the code is shown."""
    return "-".join(code[index : index + 3] for index in range(0, len(code), 3))


def _hash(code: str) -> str:
    return hashlib.sha256(f"huismus-koppelcode:{normalise(code)}".encode()).hexdigest()


def offer_path(code: str) -> str:
    return f"{LINK_FOLDER}/{_hash(code)}.age"


def claim_path(letter: str) -> str:
    return f"{letter}/gekoppeld.age"


def seen_path(letter: str) -> str:
    return f"{letter}/gezien.age"


def left_path(letter: str) -> str:
    """A viewer that unlinked itself (design K10) says so here."""
    return f"{letter}/ontkoppeld.age"


def _json(data: dict, identity: str) -> bytes:
    return copy.encrypt_for(identity, json.dumps(data).encode())


def _read(store, path: str, identity: str) -> dict | None:
    """The JSON at path, or None when it isn't there or can't be read."""
    try:
        data = json.loads(copy.decrypt_with(identity, store.get(path)))
    except (Missing, copy.CopyError, ValueError):
        return None
    return data if isinstance(data, dict) else None


# -- The main device --------------------------------------------------------


@dataclass(frozen=True)
class Pending:
    code: str
    letter: str
    expires: datetime

    @property
    def expired(self) -> bool:
        return timezone.now() >= self.expires


def pending() -> Pending | None:
    data = device_state.load().pending
    if not data:
        return None
    return Pending(data["code"], data["letter"], datetime.fromisoformat(data["expires"]))


def new_code(store, main_name: str) -> Pending:
    """A new link code; the one before stops working. The letter of a code
    nobody used is offered again; one somebody claimed meanwhile is taken
    first (accept_claim). letters.NoLetterLeft when B to Z are all given."""
    state = device_state.load()
    before = pending()
    letter = None
    if before is not None:
        if accept_claim(store) is None:
            letter = before.letter
        store.remove(offer_path(before.code))
    if letter is None:
        letter = _free_letter(store)
    code = "".join(secrets.choice(cloud_backups.CODE_ALPHABET) for _ in range(CODE_LENGTH))
    expires = timezone.now() + LIFETIME
    offer = {
        "letter": letter,
        "expires": expires.isoformat(),
        "main_name": main_name,
        "installation": state.installation,
    }
    store.put(offer_path(code), _json(offer, state.identity), replace=True)
    device_state.update(pending={"code": code, "letter": letter, "expires": expires.isoformat()})
    return Pending(code, letter, expires)


def _free_letter(store) -> str:
    """The next free letter whose claim isn't in the store already: such a
    letter was taken by a device the main device never added (it was
    turned off meanwhile), and a new device could never claim it."""
    taken: set[str] = set()
    while True:
        letter = letters.next_free_letter(frozenset(taken))
        if not store.names(letter):
            return letter
        taken.add(letter)


def accept_claim(store) -> Device | None:
    """The device that claimed the pending code's letter, added now; None
    while nobody did."""
    waiting = pending()
    if waiting is None:
        return None
    state = device_state.load()
    claim = _read(store, claim_path(waiting.letter), state.identity)
    if claim is None:
        return None
    name = str(claim.get("name") or "").strip()[:100] or waiting.letter
    with transaction.atomic():
        device, _created = Device.objects.get_or_create(
            letter=waiting.letter, defaults={"name": name}
        )
    try:
        store.remove(offer_path(waiting.code))
    except cloud_backups.CloudError:
        pass  # it expires anyway
    device_state.update(pending={})
    return device


def cancel(store) -> None:
    """No code waiting any more (Uitzetten)."""
    waiting = pending()
    if waiting is not None:
        try:
            store.remove(offer_path(waiting.code))
        except cloud_backups.CloudError:
            pass
    device_state.update(pending={})


def seen_at(store, letter: str, identity: str) -> datetime | None:
    data = _read(store, seen_path(letter), identity)
    try:
        return datetime.fromisoformat(data["at"]) if data else None
    except (KeyError, TypeError, ValueError):
        return None


def left(store, letter: str, identity: str) -> bool:
    return _read(store, left_path(letter), identity) is not None


# -- A viewer -----------------------------------------------------------------


@dataclass(frozen=True)
class Linked:
    letter: str
    name: str
    manifest: "copy.Manifest"


def claim(store, link_code: str, recovery_code: str, name: str) -> Linked:
    """Claims the letter of link_code for this device. LinkError says why
    not: no copy in this store, a recovery code that doesn't open it, or a
    link code that is wrong, expired or used."""
    try:
        manifest = copy.newest(store, recovery_code)
    except copy.WrongCode:
        raise LinkError(WRONG_RECOVERY_CODE) from None
    if manifest is None:
        raise LinkError(NO_COPY)
    if len(normalise(link_code)) != CODE_LENGTH:
        raise LinkError(WRONG_LINK_CODE)
    offer = _read(store, offer_path(link_code), manifest.identity)
    if offer is None:
        raise LinkError(WRONG_LINK_CODE)
    try:
        expires = datetime.fromisoformat(offer["expires"])
        letter = offer["letter"]
    except (KeyError, TypeError, ValueError):
        raise LinkError(WRONG_LINK_CODE) from None
    if timezone.now() >= expires or not (isinstance(letter, str) and "B" <= letter <= "Z"):
        raise LinkError(WRONG_LINK_CODE)
    request = {"name": name, "at": timezone.now().isoformat(), "code": _hash(link_code)}
    try:
        store.put(claim_path(letter), _json(request, manifest.identity))
    except Taken:
        raise LinkError(WRONG_LINK_CODE) from None
    return Linked(letter=letter, name=name, manifest=manifest)


def say_seen(store, letter: str, identity: str) -> None:
    """Laatst gezien on the main device (design H07); this device's own file."""
    store.put(seen_path(letter), _json({"at": timezone.now().isoformat()}, identity), replace=True)


def say_left(store, letter: str, identity: str) -> None:
    store.put(left_path(letter), _json({"at": timezone.now().isoformat()}, identity), replace=True)
