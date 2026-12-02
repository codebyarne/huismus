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
        letter = json.loads(text)["letter"]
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


def become_viewer(letter: str) -> None:
    """After linking (devices.pairing): this installation numbers in its
    own series from now on, and reads the main device's copy. A letter
    other than the main device's is what makes a viewer."""
    write_owner_only(_path(), json.dumps({"letter": letter}))


def become_unlinked() -> None:
    """Back to an installation of its own (Opnieuw koppelen, design K08):
    only once its administration is empty again (devices.apply)."""
    _path().unlink(missing_ok=True)
