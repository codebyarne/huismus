# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The copy of the administration for the other devices (issue #74, step 4;
docs/plannen/74-synchroniseren.md, "Hoe het werkt" 1).

The main device writes, the viewers read; nobody ever changes a file in
the store (devices.store). Below the folder Apparaten:

    kopie/000017.db.age        the database: a SQLite snapshot (the backup
                               API, as core.backup), gzipped, encrypted
    kopie/000017.manifest.age  what belongs to it, encrypted with the
                               recovery code; written last, so a copy without
                               its manifest is not there yet
    bestanden/<name>.age       each receipt, PDF and logo once, encrypted

The number goes up by one with every copy, also across installations
(a restored backup on a new computer goes on after the highest one), and a
name is never written twice. The last few copies stay; older ones, and
files no copy names any more, are removed by the writer.

Two keys. The recovery code (Back-ups, M15) encrypts the manifest: that is
what a viewer needs to type. Its scrypt takes a second or two per file on
purpose, too slow for a thousand receipts, so the database and the files
are encrypted to an age key of the main device, which is in the manifest.
Both are the open age format. A file's name in bestanden/ is a hash of
that key and its content: the same receipt is sent once, and the name says
nothing about the content to anyone without the key.

What the copy leaves out: everything core.backup leaves out (the
SECRET_KEY, the AI key, the cloud link and recovery code, which device
this is), and from the database the sessions and the accounts with their
password hashes: a viewer keeps its own login (devices.apply). What it
takes along that a backup doesn't: the mail password, in the manifest
(product-owner agent 2026-12-01: step 5 mails from the viewer).
"""

import gzip
import hashlib
import json
import re
import sqlite3
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pyrage
from django.db import connections
from django.utils import timezone
from pyrage import x25519

from huismus.business import smtp
from huismus.core import cloud_backups
from huismus.core.backup import administration_files

from .store import Missing, Taken

FORMAT = 1
COPY_FOLDER = "kopie"
FILES_FOLDER = "bestanden"
COPY_NAME = re.compile(r"^(\d{6,})\.(db|manifest)\.age$")
# How many copies stay in the store. A viewer that is reading one while
# the main device writes three more still finds its files.
KEEP = 3

# Tables that never leave the main device: who is signed in, and the
# accounts (a viewer has its own login). core_userpreferences hangs on an
# account; django_admin_log too.
LOCAL_TABLES = (
    "django_session",
    "django_admin_log",
    "core_userpreferences",
    "auth_user_groups",
    "auth_user_user_permissions",
    "auth_user",
)


class CopyError(Exception):
    """A copy that can't be used: damaged, or not what its manifest says."""


class WrongCode(CopyError):
    """The recovery code doesn't open this copy (design K03b)."""


@dataclass
class Manifest:
    seq: int
    written_at: str  # ISO
    installation: str  # who wrote it (design H13)
    letter: str  # the writer's letter: always the main device's
    main_name: str
    version: str  # Huismus's version that wrote it
    migrations: dict  # app -> the last migration applied
    identity: str  # the age key of the database and files
    db_sha256: str
    db_size: int
    files: dict  # path below DATA_DIR -> sha256
    unlinked: list = field(default_factory=list)  # letters that get nothing more
    mail_password: str = ""
    format: int = FORMAT

    @property
    def written(self):
        from datetime import datetime

        return datetime.fromisoformat(self.written_at)


def copy_name(seq: int, part: str) -> str:
    return f"{COPY_FOLDER}/{seq:06d}.{part}.age"


def blob_name(identity: str, sha256: str) -> str:
    """The name of a file in bestanden/: the content's hash, mixed with the
    key, so the name only means something to those who can read it."""
    mixed = hashlib.sha256(f"{identity}:{sha256}".encode()).hexdigest()
    return f"{FILES_FOLDER}/{mixed}.age"


def new_identity() -> str:
    return str(x25519.Identity.generate())


def _recipient(identity: str):
    return x25519.Identity.from_str(identity).to_public()


def encrypt_for(identity: str, data: bytes) -> bytes:
    return pyrage.encrypt(data, [_recipient(identity)])


def decrypt_with(identity: str, data: bytes) -> bytes:
    try:
        return pyrage.decrypt(data, [x25519.Identity.from_str(identity)])
    except (pyrage.DecryptError, ValueError) as error:
        raise CopyError(str(error)) from error


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# -- What is in the store -----------------------------------------------------


def copies(store) -> list[int]:
    """The numbers of the complete copies (with their manifest), oldest first."""
    names = store.names(COPY_FOLDER)
    with_manifest = {int(m[1]) for n in names if (m := COPY_NAME.match(n)) and m[2] == "manifest"}
    with_db = {int(m[1]) for n in names if (m := COPY_NAME.match(n)) and m[2] == "db"}
    return sorted(with_manifest & with_db)


def highest_number(store) -> int:
    """The highest number in the store, also of a copy that isn't complete:
    the next copy never takes it."""
    numbers = [int(m[1]) for n in store.names(COPY_FOLDER) if (m := COPY_NAME.match(n))]
    return max(numbers, default=0)


def read_manifest(store, seq: int, recovery_code: str) -> Manifest:
    data = store.get(copy_name(seq, "manifest"))
    try:
        text = cloud_backups.decrypt(data, recovery_code)
    except cloud_backups.CodeError as error:
        raise WrongCode(str(error)) from error
    try:
        fields = json.loads(text)
        manifest = Manifest(**fields)
    except (ValueError, TypeError) as error:
        raise CopyError(f"manifest {seq}: {error}") from error
    if manifest.format != FORMAT or manifest.seq != seq:
        raise CopyError(f"manifest {seq}: format {manifest.format}, seq {manifest.seq}")
    return manifest


def newest(store, recovery_code: str) -> Manifest | None:
    found = copies(store)
    return read_manifest(store, found[-1], recovery_code) if found else None


# -- Writing (the main device) ------------------------------------------------


def _migrations(connection: sqlite3.Connection) -> dict:
    """Per app the last migration applied, by name (they sort by number)."""
    last = {}
    for app, name in connection.execute("SELECT app, name FROM django_migrations"):
        if name > last.get(app, ""):
            last[app] = name
    return last


def _snapshot(destination: Path) -> dict:
    """The live database into destination with sqlite's backup API, as
    core.backup does, then without the LOCAL_TABLES' rows. Returns the
    migrations it has."""
    source = sqlite3.connect(connections["default"].settings_dict["NAME"])
    try:
        target = sqlite3.connect(destination)
        try:
            source.backup(target)
            for table in LOCAL_TABLES:
                exists = target.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
                ).fetchone()
                if exists:
                    target.execute(f'DELETE FROM "{table}"')  # noqa: S608 (a fixed name)
            target.commit()
            target.execute("VACUUM")
            return _migrations(target)
        finally:
            target.close()
    finally:
        source.close()


@dataclass
class Written:
    manifest: Manifest
    uploaded: int  # files sent this time
    db_sha256: str


def write(
    store,
    *,
    seq: int,
    recovery_code: str,
    identity: str,
    installation: str,
    main_name: str,
    unlinked: list[str],
    progress: Callable[[int, int], None] | None = None,
    previous_db_sha256: str = "",
    previous_files: dict | None = None,
) -> Written | None:
    """Writes copy number seq: first the files that aren't in the store yet,
    then the database, then the manifest. Taken when another device wrote
    that number first. None when nothing changed since the copy with
    previous_db_sha256 and previous_files: then nothing is written."""
    from huismus.core.updates import current_version

    paths = administration_files()
    files = {path: _sha256(file) for path, file in paths.items()}
    with tempfile.TemporaryDirectory(prefix="huismus-kopie-") as scratch:
        snapshot = Path(scratch) / "db.sqlite3"
        migrations = _snapshot(snapshot)
        db_data = snapshot.read_bytes()
    db_sha256 = hashlib.sha256(db_data).hexdigest()
    if db_sha256 == previous_db_sha256 and files == (previous_files or {}):
        return None

    present = set(store.names(FILES_FOLDER))
    missing = {
        path: sha
        for path, sha in files.items()
        if blob_name(identity, sha).removeprefix(f"{FILES_FOLDER}/") not in present
    }
    total, done, sent = len(missing), 0, set()
    if progress:
        progress(done, total)
    for path, sha in missing.items():
        name = blob_name(identity, sha)
        if name not in sent:
            try:
                store.put(name, encrypt_for(identity, paths[path].read_bytes()))
            except Taken:
                pass  # the same content, sent before under this name
            sent.add(name)
        done += 1
        if progress:
            progress(done, total)

    store.put(copy_name(seq, "db"), encrypt_for(identity, gzip.compress(db_data)))
    manifest = Manifest(
        seq=seq,
        written_at=timezone.now().isoformat(),
        installation=installation,
        letter="A",
        main_name=main_name,
        version=current_version(),
        migrations=migrations,
        identity=identity,
        db_sha256=db_sha256,
        db_size=len(db_data),
        files=files,
        unlinked=sorted(unlinked),
        mail_password=smtp.password(),
    )
    text = json.dumps(asdict(manifest), indent=1).encode()
    store.put(copy_name(seq, "manifest"), cloud_backups.encrypt(text, recovery_code))
    return Written(manifest=manifest, uploaded=len(sent), db_sha256=db_sha256)


def prune(store, recovery_code: str, keep: int = KEEP) -> list[str]:
    """Older copies out of the store, and the files no kept copy names.
    Only Huismus's own names. A copy is removed manifest first: a device
    that lists the store meanwhile sees it as gone, never as half."""
    found = copies(store)
    kept = found[-keep:]
    removed = []
    names = store.names(COPY_FOLDER)
    for seq in found[:-keep] if len(found) > keep else []:
        for part in ("manifest", "db"):
            store.remove(copy_name(seq, part))
            removed.append(copy_name(seq, part))
    # A database without a manifest, older than the kept ones: left by a
    # copy that broke off halfway.
    if kept:
        for name in names:
            match = COPY_NAME.match(name)
            if match and match[2] == "db" and int(match[1]) < kept[0]:
                path = f"{COPY_FOLDER}/{name}"
                if path not in removed:
                    store.remove(path)
                    removed.append(path)
    if not kept:
        return removed
    wanted = set()
    for seq in kept:
        manifest = read_manifest(store, seq, recovery_code)
        wanted |= {
            blob_name(manifest.identity, sha).removeprefix(f"{FILES_FOLDER}/")
            for sha in manifest.files.values()
        }
    for name in store.names(FILES_FOLDER):
        if name.endswith(".age") and len(name) == 68 and name not in wanted:
            store.remove(f"{FILES_FOLDER}/{name}")
            removed.append(f"{FILES_FOLDER}/{name}")
    return removed


# -- Reading (a viewer) --------------------------------------------------------


@dataclass
class Fetched:
    """A copy on this computer, checked, ready to be put in place."""

    manifest: Manifest
    database: Path  # the SQLite file
    files: dict  # path below DATA_DIR -> a file in scratch, only what changed


def fetch(
    store,
    manifest: Manifest,
    scratch: Path,
    have: dict,
    progress: Callable[[int, int], None] | None = None,
) -> Fetched:
    """Downloads the database and every file that this computer doesn't have
    with that content (have: path -> sha256), into scratch, and checks each
    against the manifest. CopyError for anything that doesn't match; Missing
    when the main device removed the copy meanwhile (the next look takes the
    newer one)."""
    scratch.mkdir(parents=True, exist_ok=True)
    database = scratch / "db.sqlite3"
    try:
        packed = decrypt_with(manifest.identity, store.get(copy_name(manifest.seq, "db")))
        data = gzip.decompress(packed)
    except (OSError, EOFError) as error:
        raise CopyError(f"database {manifest.seq}: {error}") from error
    if hashlib.sha256(data).hexdigest() != manifest.db_sha256:
        raise CopyError(f"database {manifest.seq}: sha256 klopt niet")
    database.write_bytes(data)

    wanted = {path: sha for path, sha in manifest.files.items() if have.get(path) != sha}
    files, done = {}, 0
    if progress:
        progress(done, len(wanted))
    for index, (path, sha) in enumerate(sorted(wanted.items())):
        if Path(path).is_absolute() or ".." in Path(path).parts:
            raise CopyError(f"bestand buiten de administratie: {path}")
        content = decrypt_with(manifest.identity, store.get(blob_name(manifest.identity, sha)))
        if hashlib.sha256(content).hexdigest() != sha:
            raise CopyError(f"{path}: sha256 klopt niet")
        target = scratch / "bestanden" / str(index)
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
        files[path] = target
        done += 1
        if progress:
            progress(done, len(wanted))
    return Fetched(manifest=manifest, database=database, files=files)


def local_files() -> dict:
    """What this computer has now: path -> sha256."""
    return {path: _sha256(file) for path, file in administration_files().items()}


__all__ = [
    "CopyError",
    "Fetched",
    "Manifest",
    "Missing",
    "Taken",
    "WrongCode",
    "copies",
    "fetch",
    "highest_number",
    "newest",
    "prune",
    "read_manifest",
    "write",
]
