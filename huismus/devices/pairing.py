# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linking a viewer with a code (issue #74, step 4; design H06, K02, K03;
product-owner agent 2026-12-02, point 3).

The main device is never reachable from the internet, so the two devices
only meet in the store (devices.store), each with its own access to it:

1. The main device makes a link code ("7KQ-M4P-29X") and puts an offer in
   koppelen/<hash of the code>.age: the letter for the new device, when it
   expires, the main device's name. The offer is encrypted with the copy's
   key, which only the manifest has, which only the recovery code opens.
   A new code removes the offer of the one before: that code stops working.
2. The viewer, with the same cloud, the recovery code and the link code,
   opens the newest manifest (wrong code: K03b), finds the offer (no offer,
   or expired by the viewer's clock: K03), and claims the letter by writing
   <letter>/gekoppeld.age with the hash of the code and the time. That
   file is never replaced (store.put without replace): of two devices with
   the same code, the first gets the letter and the second sees K03.
3. The main device checks the claim ("Kijk of hij gekoppeld is", and every
   round of devices.sync): made with the code that waits now, before it
   expired. Then it adds the device; else it refuses, always, with
   <letter>/geweigerd.age, which the viewer sees while it fetches (and
   shows K03). That letter is never offered again: its folder holds files.

Two clocks decide: the viewer's refuses a code it sees as expired, the
time it writes in the claim is what the main device compares with the
expiry. A clock that is minutes off can refuse a code that was still good;
the user makes a new one.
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
from .models import LETTERS, Device
from .store import Missing, Taken, TooBig

LIFETIME = timedelta(minutes=10)
LINK_FOLDER = "koppelen"
CODE_LENGTH = 9
# The files of linking are a few lines of JSON.
MAX_SMALL_FILE = 64 * 1024


class LinkError(Exception):
    """Why linking didn't work, for the viewer's page."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


# LinkError.kind
NO_COPY, WRONG_RECOVERY_CODE, WRONG_LINK_CODE = "no_copy", "recovery", "link"


def is_viewer_letter(letter) -> bool:
    """A letter a viewer can have: one capital, B to Z."""
    return isinstance(letter, str) and len(letter) == 1 and letter in LETTERS[1:]


def normalise(text: str) -> str:
    return "".join(char for char in text.upper() if char.isalnum())


def grouped(code: str) -> str:
    """7KQ-M4P-29X: how the code is shown."""
    return "-".join(code[index : index + 3] for index in range(0, len(code), 3))


def code_hash(code: str) -> str:
    return hashlib.sha256(f"huismus-koppelcode:{normalise(code)}".encode()).hexdigest()


def offer_path(code: str) -> str:
    return f"{LINK_FOLDER}/{code_hash(code)}.age"


def claim_path(letter: str) -> str:
    return f"{letter}/gekoppeld.age"


def refused_path(letter: str) -> str:
    return f"{letter}/geweigerd.age"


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
        data = json.loads(copy.decrypt_with(identity, store.get(path, MAX_SMALL_FILE)))
    except (Missing, TooBig, copy.CopyError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _time(value) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if timezone.is_aware(moment) else None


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
    """A new link code, and the one before stops working. Settles a claim
    on the code before first (settle_claim: added or refused), so the
    letter of a code nobody claimed is offered again and a claimed one
    never. letters.NoLetterLeft when B to Z are all given."""
    state = device_state.load()
    before = pending()
    letter = None
    if before is not None:
        if settle_claim(store) is None and not store.names(before.letter):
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
    """The next free letter whose folder in the store is empty: a letter
    with a claim (or a refusal) there was taken by a device the main device
    never added, and could never be claimed again."""
    taken: set[str] = set()
    while True:
        letter = letters.next_free_letter(frozenset(taken))
        if not store.names(letter):
            return letter
        taken.add(letter)


def settle_claim(store) -> Device | None:
    """Looks whether the waiting code was claimed. A claim with this code,
    made before it expired, adds the device (returned) and ends the code.
    Any other claim on the letter (an old code, too late, unreadable) is
    refused for good: geweigerd.age, and the code ends. None while nobody
    claimed, and after a refusal."""
    waiting = pending()
    if waiting is None:
        return None
    state = device_state.load()
    try:
        store.get(claim_path(waiting.letter), MAX_SMALL_FILE)
    except Missing:
        return None
    claim = _read(store, claim_path(waiting.letter), state.identity) or {}
    made = _time(claim.get("at"))
    good = (
        claim.get("code") == code_hash(waiting.code)
        and made is not None
        and made <= waiting.expires
    )
    if not good:
        store.put(
            refused_path(waiting.letter),
            _json({"at": timezone.now().isoformat()}, state.identity),
            replace=True,
        )
        _end(store, waiting)
        return None
    name = str(claim.get("name") or "").strip()[:100] or waiting.letter
    with transaction.atomic():
        device, _created = Device.objects.get_or_create(
            letter=waiting.letter, defaults={"name": name}
        )
    _end(store, waiting)
    return device


def _end(store, waiting: Pending) -> None:
    store.remove(offer_path(waiting.code))
    device_state.update(pending={})


def cancel(store) -> None:
    """No code waiting any more (Uitzetten). A CloudError goes to the caller."""
    waiting = pending()
    if waiting is not None:
        store.remove(offer_path(waiting.code))
    device_state.update(pending={})


def seen_at(store, letter: str, identity: str) -> datetime | None:
    data = _read(store, seen_path(letter), identity)
    return _time(data.get("at")) if data else None


def makes_no_pdf(store, letter: str, identity: str) -> bool:
    """The viewer said it makes no PDFs (issue #74, step 6b; the app for
    iPhone and iPad makes its own since step 6f): the main device puts them
    in the copy."""
    data = _read(store, seen_path(letter), identity)
    # A viewer from before step 6b has no such key: it makes its own. Before
    # step 6f the key was "makes_files".
    return bool(data) and data.get("makes_pdf", data.get("makes_files")) is False


def left(store, letter: str, identity: str) -> bool:
    return _read(store, left_path(letter), identity) is not None


# -- A viewer -----------------------------------------------------------------


@dataclass(frozen=True)
class Linked:
    letter: str
    name: str
    manifest: "copy.Manifest"


def claim(store, link_code: str, recovery_code: str, name: str) -> Linked:
    """Claims the letter of link_code for this device by writing its claim
    in the store. LinkError says why not: no copy in this store, a recovery
    code that doesn't open it, or a link code that is wrong, expired, made
    useless by a newer one, or claimed by another device first."""
    try:
        manifest = copy.newest(store, recovery_code)
    except copy.WrongCode:
        raise LinkError(WRONG_RECOVERY_CODE) from None
    if manifest is None:
        raise LinkError(NO_COPY)
    if len(normalise(link_code)) != CODE_LENGTH:
        raise LinkError(WRONG_LINK_CODE)
    offer = _read(store, offer_path(link_code), manifest.identity) or {}
    expires = _time(offer.get("expires"))
    letter = offer.get("letter")
    if expires is None or timezone.now() >= expires or not is_viewer_letter(letter):
        raise LinkError(WRONG_LINK_CODE)
    request = {"name": name, "at": timezone.now().isoformat(), "code": code_hash(link_code)}
    try:
        store.put(claim_path(letter), _json(request, manifest.identity))
    except Taken:
        raise LinkError(WRONG_LINK_CODE) from None
    return Linked(letter=letter, name=name, manifest=manifest)


def refused(store, letter: str, identity: str) -> bool:
    """The main device refused this device's claim (an old or late code)."""
    return _read(store, refused_path(letter), identity) is not None


def say_seen(store, letter: str, identity: str) -> None:
    """Laatst gezien on the main device (design H07); this device's own file."""
    from huismus.core import abilities

    seen = {"at": timezone.now().isoformat(), "makes_pdf": abilities.makes_pdf()}
    store.put(seen_path(letter), _json(seen, identity), replace=True)


def say_left(store, letter: str, identity: str) -> None:
    store.put(left_path(letter), _json({"at": timezone.now().isoformat()}, identity), replace=True)
