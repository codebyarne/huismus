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
import os
import re
import sqlite3
import tarfile
import tempfile
import time
import zlib
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from django.db import connections
from django.utils import timezone

from huismus.business import smtp
from huismus.core import cloud_backups, encryption
from huismus.core.backup import (
    DB_NAME_IN_ARCHIVE,
    FALLBACK_DIR_NAME,
    RESTORING_PREFIX,
    administration_files,
    belongs_to_this_installation,
)

from .models import MAIN_LETTER
from .store import Missing, Taken, TooBig

FORMAT = 1
COPY_FOLDER = "kopie"
FILES_FOLDER = "bestanden"
COPY_NAME = re.compile(r"^(\d{6,})\.(db|manifest)\.age$")
BLOB_NAME = re.compile(r"^[0-9a-f]{64}\.age$")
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
# Of those, what a viewer keeps of its own when a copy comes in
# (devices.apply), in an order their foreign keys allow.
KEPT_TABLES = ("auth_user", "core_userpreferences", "django_session")

# Bounds on what is read from the store, which anyone with access to the
# cloud can write to: nothing is taken in whole without one.
MAX_MANIFEST = 64 * 1024 * 1024
MAX_DATABASE = 4 * 1024 * 1024 * 1024
MAX_FILE = 512 * 1024 * 1024
MAX_FILES = 200_000
# Files go and come several at once: one at a time, each waited for the round
# trip to Dropbox before the next, and a first copy of a hundred receipts took
# minutes (TestFlight, #74 step 6d). A file that fails (Dropbox's "too many
# requests", a dropped connection) is tried again, a few seconds apart.
WORKERS = 6
TRIES = 4
RETRY_WAIT = 1.0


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
    def written(self) -> datetime:
        return datetime.fromisoformat(self.written_at)


def copy_name(seq: int, part: str) -> str:
    return f"{COPY_FOLDER}/{seq:06d}.{part}.age"


def blob_name(identity: str, sha256: str) -> str:
    """The name of a file in bestanden/: the content's hash, mixed with the
    key, so the name only means something to those who can read it."""
    mixed = hashlib.sha256(f"{identity}:{sha256}".encode()).hexdigest()
    return f"{FILES_FOLDER}/{mixed}.age"


def new_identity() -> str:
    return encryption.new_identity()


def encrypt_for(identity: str, data: bytes) -> bytes:
    return encryption.encrypt_for(identity, data)


def decrypt_with(identity: str, data: bytes) -> bytes:
    try:
        return encryption.decrypt_with(identity, data)
    except encryption.EncryptionError as error:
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


def _copy_pdf(parts: tuple) -> bool:
    """A PDF the main device made for a viewer without one (devices.copy_pdfs):
    its folder starts with "devices", which a backup leaves out, but these do
    belong in the copy. Only names of its own form."""
    from . import copy_pdfs

    return (
        len(parts) == 2
        and parts[0] == copy_pdfs.FOLDER
        and copy_pdfs.NAME.fullmatch(parts[1]) is not None
    )


def check_path(path: str) -> None:
    """CopyError unless path is a file of the administration as a backup
    holds it: relative, inside DATA_DIR, and nothing a backup leaves out or
    a restore never takes (the database, the SECRET_KEY, the keys and links
    of this installation: core.backup.belongs_to_this_installation)."""
    parts = PurePosixPath(path).parts if isinstance(path, str) else ()
    if not parts or path.startswith("/") or "\\" in path or ".." in parts or "." in parts:
        raise CopyError(f"geen pad in de administratie: {path!r}")
    top = parts[0]
    if _copy_pdf(parts):
        return
    db_name = Path(connections["default"].settings_dict["NAME"]).name
    if (
        top == db_name
        or top.startswith(db_name + "-")
        or top in ("db.sqlite3", FALLBACK_DIR_NAME)
        or top.startswith(RESTORING_PREFIX)
        or belongs_to_this_installation(top)
    ):
        raise CopyError(f"hoort bij deze installatie, niet bij de administratie: {path!r}")


def _check(manifest: "Manifest", seq: int) -> None:
    if manifest.format != FORMAT or manifest.seq != seq:
        raise CopyError(f"manifest {seq}: format {manifest.format}, seq {manifest.seq}")
    if not isinstance(manifest.files, dict) or len(manifest.files) > MAX_FILES:
        raise CopyError(f"manifest {seq}: geen of te veel bestanden")
    if not isinstance(manifest.db_size, int) or not 0 < manifest.db_size <= MAX_DATABASE:
        raise CopyError(f"manifest {seq}: database van {manifest.db_size!r} bytes")
    for path, sha in manifest.files.items():
        check_path(path)
        if not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)):
            raise CopyError(f"manifest {seq}: geen sha256 bij {path!r}")


def read_manifest(store, seq: int, recovery_code: str) -> Manifest:
    """The manifest of copy seq, checked: WrongCode for another recovery
    code (or a work factor that asks too much, core.cloud_backups), CopyError
    for anything a manifest of Huismus doesn't hold."""
    data = store.get(copy_name(seq, "manifest"), MAX_MANIFEST)
    try:
        text = cloud_backups.decrypt(data, recovery_code)
    except cloud_backups.CodeError as error:
        raise WrongCode(str(error)) from error
    try:
        fields = json.loads(text)
        manifest = Manifest(**fields)
    except (ValueError, TypeError) as error:
        raise CopyError(f"manifest {seq}: {error}") from error
    _check(manifest, seq)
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


def _each(items: Iterable, work: Callable, progress: Callable[[int, int], None] | None) -> list:
    """work(item) for each item, WORKERS at once; their results, in any
    order. progress(done, total) from this thread only. A CloudError is tried
    again, except what trying again can't change (gone, too big, taken);
    still failing, it stops the rest and is raised."""
    items = list(items)
    total, done, results = len(items), 0, []

    def tried(item):
        for attempt in range(TRIES):
            try:
                return work(item)
            except (Missing, TooBig, Taken, cloud_backups.NotFound):
                raise
            except cloud_backups.CloudError:
                if attempt == TRIES - 1:
                    raise
                time.sleep(RETRY_WAIT * 2**attempt)
        return None  # not reached

    if progress:
        progress(done, total)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(tried, item) for item in items]
        try:
            for future in as_completed(futures):
                results.append(future.result())
                done += 1
                if progress:
                    progress(done, total)
        except BaseException:
            for future in futures:
                future.cancel()
            raise
    return results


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

    from . import copy_pdfs

    # With the PDFs for a viewer that makes none (step 6b), never in a backup.
    paths = administration_files() | copy_pdfs.files()
    files = {path: _sha256(file) for path, file in paths.items()}
    with tempfile.TemporaryDirectory(prefix="huismus-kopie-") as scratch:
        snapshot = Path(scratch) / "db.sqlite3"
        migrations = _snapshot(snapshot)
        db_data = snapshot.read_bytes()
    db_sha256 = hashlib.sha256(db_data).hexdigest()
    if db_sha256 == previous_db_sha256 and files == (previous_files or {}):
        return None

    # One upload per content: the store's names, and two paths with the same
    # receipt, are left out before anything is sent.
    present = {f"{FILES_FOLDER}/{name}" for name in store.names(FILES_FOLDER)}
    missing: dict[str, str] = {}  # blob name -> a path with that content
    for path, sha in files.items():
        name = blob_name(identity, sha)
        if name not in present:
            missing.setdefault(name, path)

    def send(item):
        name, path = item
        try:
            store.put(name, encrypt_for(identity, paths[path].read_bytes()))
        except Taken:
            pass  # a try before this one got it there: the name is its content

    _each(missing.items(), send, progress)

    store.put(copy_name(seq, "db"), encrypt_for(identity, gzip.compress(db_data)))
    manifest = Manifest(
        seq=seq,
        written_at=timezone.now().isoformat(),
        installation=installation,
        letter=MAIN_LETTER,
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
    return Written(manifest=manifest, uploaded=len(missing), db_sha256=db_sha256)


def prune(store, recovery_code: str, keep: int = KEEP) -> list[str]:
    """The store's clean-up, after a copy was written: older copies out, then
    the files no kept copy names. Only Huismus's own names."""
    kept = copies(store)[-keep:]
    if not kept:
        return []
    return _remove_old_copies(store, kept[0]) + _remove_unused_files(store, kept, recovery_code)


def _remove_old_copies(store, oldest_kept: int) -> list[str]:
    """Every copy older than the oldest kept one, manifest first: a device
    that lists the store meanwhile sees it as gone, never as half. Also a
    database without its manifest, left by a copy that broke off."""
    numbers = {int(m[1]) for n in store.names(COPY_FOLDER) if (m := COPY_NAME.match(n))}
    removed = []
    for seq in sorted(number for number in numbers if number < oldest_kept):
        for part in ("manifest", "db"):
            store.remove(copy_name(seq, part))
            removed.append(copy_name(seq, part))
    return removed


def _remove_unused_files(store, kept: list[int], recovery_code: str) -> list[str]:
    wanted = set()
    for seq in kept:
        manifest = read_manifest(store, seq, recovery_code)
        wanted |= {blob_name(manifest.identity, sha) for sha in manifest.files.values()}
    removed = []
    for name in store.names(FILES_FOLDER):
        path = f"{FILES_FOLDER}/{name}"
        if BLOB_NAME.match(name) and path not in wanted:
            store.remove(path)
            removed.append(path)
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
    # Encrypted and gzipped, a database is at most a little larger than itself.
    limit = manifest.db_size + manifest.db_size // 50 + 1024 * 1024
    packed = decrypt_with(manifest.identity, store.get(copy_name(manifest.seq, "db"), limit))
    data = _gunzip(packed, manifest.db_size, manifest.seq)
    if hashlib.sha256(data).hexdigest() != manifest.db_sha256:
        raise CopyError(f"database {manifest.seq}: sha256 klopt niet")
    database.write_bytes(data)

    wanted = {path: sha for path, sha in manifest.files.items() if have.get(path) != sha}
    for path in wanted:
        check_path(path)
    (scratch / "bestanden").mkdir(exist_ok=True)

    def receive(item):
        index, (path, sha) = item
        blob = store.get(blob_name(manifest.identity, sha), MAX_FILE)
        content = decrypt_with(manifest.identity, blob)
        if hashlib.sha256(content).hexdigest() != sha:
            raise CopyError(f"{path}: sha256 klopt niet")
        target = scratch / "bestanden" / str(index)
        target.write_bytes(content)
        return path, target

    received = _each(enumerate(sorted(wanted.items())), receive, progress)
    return Fetched(manifest=manifest, database=database, files=dict(received))


def _gunzip(packed: bytes, size: int, seq: int) -> bytes:
    """The database, never more than the size its manifest says."""
    unpacker = zlib.decompressobj(wbits=31)
    try:
        data = unpacker.decompress(packed, size + 1)
    except zlib.error as error:
        raise CopyError(f"database {seq}: {error}") from error
    if len(data) != size or not unpacker.eof:
        raise CopyError(f"database {seq}: niet de {size} bytes van het manifest")
    return data


def to_backup(store, manifest: Manifest, destination: Path) -> Path:
    """The copy as an ordinary backup archive (core.backup), to restore it
    with the ordinary Terugzetten and nothing but the recovery code (besluit
    3b: the copy is a whole backup). Its database gets this computer's own
    accounts (KEPT_TABLES), so whoever restores can sign in again; the
    archive's moment is when the copy was written."""
    with tempfile.TemporaryDirectory(prefix="huismus-kopie-") as scratch:
        fetched = fetch(store, manifest, Path(scratch), have={})
        _add_local_accounts(fetched.database)
        moment = manifest.written.timestamp()
        os.utime(fetched.database, (moment, moment))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(destination, "w:gz") as tar:
            tar.add(fetched.database, arcname=DB_NAME_IN_ARCHIVE)
            for path, file in sorted(fetched.files.items()):
                tar.add(file, arcname=path)
    return destination


def _add_local_accounts(database: Path) -> None:
    live = connections["default"].settings_dict["NAME"]
    connection = sqlite3.connect(database)
    try:
        connection.execute("ATTACH DATABASE ? AS live", (str(live),))
        for table in KEPT_TABLES:
            ours = {row[1] for row in connection.execute(f'PRAGMA main.table_info("{table}")')}
            theirs = [row[1] for row in connection.execute(f'PRAGMA live.table_info("{table}")')]
            columns = ", ".join(f'"{name}"' for name in theirs if name in ours)
            if columns:
                connection.execute(f'DELETE FROM main."{table}"')  # noqa: S608 (fixed names)
                connection.execute(
                    f'INSERT INTO main."{table}" ({columns}) SELECT {columns} FROM live."{table}"'  # noqa: S608
                )
        connection.commit()
        connection.execute("DETACH DATABASE live")
    finally:
        connection.close()


def local_files() -> dict:
    """What this computer has now: path -> sha256."""
    from . import copy_pdfs

    found = administration_files() | copy_pdfs.files()
    return {path: _sha256(file) for path, file in found.items()}


__all__ = [
    "TooBig",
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
