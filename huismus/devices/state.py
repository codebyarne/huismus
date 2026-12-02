# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What this installation knows about the copy (issue #74, step 4): where
it goes, how the last round went, and on the main device the key the copy
is encrypted with.

In DATA_DIR/devices.json, owner-only (core.private_files), and never in a
backup or a copy (core.backup leaves out names starting with FILE_PREFIX):
it belongs to this installation, like the link to a cloud service. Which
device this is (letter, role) is in devices.identity.
"""

import json
import logging
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from django.conf import settings

from huismus.core.private_files import DEVICES_STATE_FILE_PREFIX, write_owner_only

FILE_PREFIX = DEVICES_STATE_FILE_PREFIX
FILE_NAME = f"{FILE_PREFIX}.json"

_lock = threading.Lock()
logger = logging.getLogger("huismus.devices")


class DeviceStateError(Exception):
    """devices.json is there but unreadable. Never read as "off": that would
    make a new installation id, and the next copy of this device would look
    like another device's (design H13). Nothing goes round until it is
    readable again (devices.sync logs it)."""


@dataclass
class State:
    # Where the copy is: store.FOLDER, DROPBOX or WEBDAV; "" when off.
    place: str = ""
    folder: str = ""  # FOLDER: the path of the folder Apparaten
    # This installation, in every copy it writes: a copy of another one in
    # the cloud means the administration moved (design H13).
    installation: str = ""
    # Main device: the age key the database and files are encrypted with
    # (fast, unlike the recovery code's scrypt); it goes in the manifest,
    # which the recovery code encrypts.
    identity: str = ""
    seq: int = 0  # the number of the last copy written (main) or read (viewer)
    copy_at: str = ""  # when that copy was written, ISO
    last_success: str = ""  # ISO: the last round that worked
    last_failure: str = ""
    failure_reason: str = ""  # core.cloud_backups' reasons
    fingerprint: str = ""  # main: what the administration looked like then
    # Main: the content of its last copy, to see without opening the
    # manifest (a second or two of scrypt) whether anything changed.
    db_sha256: str = ""
    files: dict = field(default_factory=dict)
    first_done: bool = False  # the first copy is written (main) or in (viewer)
    progress: list = field(default_factory=list)  # [done, total] files, while busy
    # Main: a copy of another installation was seen (H13): {"installation", "at"}.
    moved: dict = field(default_factory=dict)
    # Main: the link code shown now (H06): {"code", "letter", "expires"}.
    pending: dict = field(default_factory=dict)
    # Viewer: offline at the last look; the copy needs a newer Huismus
    # (K07); this device was unlinked (K08); the main device refused its
    # claim (K03); when it last said it was seen (H07).
    offline: bool = False
    refused: bool = False
    seen_said: str = ""
    newer_version: bool = False
    unlinked: bool = False
    main_name: str = ""  # viewer: the main device's name, from the copy

    @property
    def last_success_at(self) -> datetime | None:
        return datetime.fromisoformat(self.last_success) if self.last_success else None

    @property
    def last_failure_at(self) -> datetime | None:
        return datetime.fromisoformat(self.last_failure) if self.last_failure else None

    @property
    def copy_at_time(self) -> datetime | None:
        return datetime.fromisoformat(self.copy_at) if self.copy_at else None

    @property
    def failed(self) -> bool:
        failure, success = self.last_failure_at, self.last_success_at
        return failure is not None and (success is None or failure > success)

    @property
    def is_on(self) -> bool:
        return bool(self.place)


def _path() -> Path:
    return Path(settings.DATA_DIR) / FILE_NAME


def load() -> State:
    """What this installation knows; State() without the file. Raises
    DeviceStateError for a file that is there but can't be read."""
    try:
        text = _path().read_text(encoding="utf-8")
    except FileNotFoundError:
        return State()
    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise TypeError("geen object")
        defaults = asdict(State())
        return State(**{key: data.get(key, default) for key, default in defaults.items()})
    except (ValueError, TypeError) as error:
        logger.error("%s is niet te lezen: %s", _path(), error)
        raise DeviceStateError(f"{_path()} is niet te lezen") from error


def save(state: State) -> None:
    write_owner_only(_path(), json.dumps(asdict(state), indent=2))


def update(**changes) -> State:
    with _lock:
        state = load()
        for key, value in changes.items():
            setattr(state, key, value)
        save(state)
        return state


def installation() -> str:
    """This installation's id, made once."""
    with _lock:
        state = load()
        if not state.installation:
            state.installation = uuid.uuid4().hex
            save(state)
        return state.installation


def forget() -> None:
    """Back to nothing, keeping the installation's id."""
    with _lock:
        save(State(installation=load().installation))
