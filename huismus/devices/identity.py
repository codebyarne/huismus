# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which device this installation is (issue #74).

Not in the database: the database goes to the other devices as a copy, and
then every device would think it was the one that wrote it. A small file in
DATA_DIR instead, left out of every backup and never taken from one
(core.backup), like the link to a cloud service: it belongs to this
installation. A backup restored on a new computer makes that computer the
main device, which is what restoring means (huismus-intern/besluiten.md,
2026-12-01, "Ander hoofdapparaat").

Without the file this is the main device: every installation from before
#74, and every new one until it is linked as another device."""

import json
from pathlib import Path

from django.conf import settings

from huismus.core.private_files import THIS_DEVICE_FILE, write_owner_only

from .models import MAIN_LETTER

FILE_NAME = THIS_DEVICE_FILE
# A phone that began without a main device (issue #74, step 6e): no letter
# yet. Only in the file of what it added (devices.outbox); never a number
# (documents.numbering), and replaced by its real letter when it is linked.
BEGUN = "?"


class DeviceIdentityError(Exception):
    """The file is there but unreadable. Never guessed as the main device:
    a linked device that numbered as the main device would give numbers
    the main device also gives (invariant 3)."""


def _path() -> Path:
    return Path(settings.DATA_DIR) / FILE_NAME


def this_device_letter() -> str:
    try:
        text = _path().read_text(encoding="utf-8")
    except FileNotFoundError:
        return MAIN_LETTER
    try:
        found = json.loads(text)
        if found == {"begun": True}:
            return BEGUN
        letter = found["letter"]
    except (ValueError, KeyError, TypeError) as error:
        raise DeviceIdentityError(f"{_path()} is not readable") from error
    if not (isinstance(letter, str) and len(letter) == 1 and "A" <= letter <= "Z"):
        raise DeviceIdentityError(f"{_path()} holds no letter A to Z")
    return letter


def this_series() -> str:
    """The series this device numbers in: "" for the main device."""
    letter = this_device_letter()
    return "" if letter == MAIN_LETTER else letter


def set_this_device_letter(letter: str) -> None:
    """For linking (issue #74, step 4) and tests."""
    write_owner_only(_path(), json.dumps({"letter": letter}))


def is_viewer() -> bool:
    """A linked device that reads the main device's copy (issue #74, step
    4). An unreadable file counts as one: never as the main device."""
    try:
        return this_device_letter() != MAIN_LETTER
    except DeviceIdentityError:
        return True


def has_begun() -> bool:
    """The app for iPhone and iPad, begun without a main device ("Nog
    niet", issue #74, step 6e): a viewer with no letter, no cloud and no
    copy yet. What you add stays on the phone until you link it."""
    try:
        return this_device_letter() == BEGUN
    except DeviceIdentityError:
        return False


def was_begun() -> bool:
    """Linked, but begun on the phone first: when the main device refuses
    the claim, it goes back to begun instead of empty (its own work stays)."""
    try:
        return json.loads(_path().read_text(encoding="utf-8")).get("begun") is True
    except (FileNotFoundError, ValueError, AttributeError):
        return False


def begin_here() -> None:
    """ "Nog niet": begin on this phone (step 6e). Only on a new
    installation: never over a linked device's letter."""
    if _path().exists():
        raise DeviceIdentityError(f"{_path()} is there already")
    write_owner_only(_path(), json.dumps({"begun": True}))


def become_viewer(letter: str, *, begun: bool = False) -> None:
    """After linking (devices.pairing): this installation numbers in its
    own series from now on, and reads the main device's copy. A letter
    other than the main device's is what makes a viewer. begun: it was a
    phone that began without a main device (step 6e)."""
    found: dict[str, str | bool] = {"letter": letter}
    if begun:
        found["begun"] = True
    write_owner_only(_path(), json.dumps(found))


def back_to_begun() -> None:
    """The main device refused the claim of a phone that began (K03): it
    is begun again, with everything it added."""
    write_owner_only(_path(), json.dumps({"begun": True}))


def become_unlinked() -> None:
    """Back to an installation of its own (Opnieuw koppelen, design K08):
    only once its administration is empty again (devices.apply)."""
    _path().unlink(missing_ok=True)
