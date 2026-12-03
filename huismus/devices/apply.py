# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Putting a copy in place on a viewer (issue #74, step 4).

Through the gate of a restore (core.maintenance): no page is served while
the database is replaced, and the requests that run finish first. Whole or
not at all: the database, every file it replaces and the mail password
are set aside first, the new database is migrated, and only then do the
new files go in; anything that fails puts everything back as it was.

What stays this viewer's own: its accounts, preferences and sessions
(devices.copy.KEPT_TABLES; the copy has none of them), so you stay signed
in, with your own password. A copy from an older Huismus is migrated here
(as a restore does); one from a newer Huismus never gets here (devices.sync,
design K07).
"""

import logging
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connections

from huismus.business import smtp
from huismus.core import maintenance
from huismus.core.backup import RESTORING_PREFIX, administration_files

from .copy import KEPT_TABLES, Fetched

logger = logging.getLogger("huismus.devices")


class ApplyError(Exception):
    """The copy could not be put in place; everything before is back."""


def database_path() -> Path:
    """Where the database is: DATA_DIR and its name, as core.backup puts it
    back (in the tests DATA_DIR isn't where the test database is)."""
    return Path(settings.DATA_DIR) / Path(connections["default"].settings_dict["NAME"]).name


def scratch_dir() -> Path:
    """A folder inside DATA_DIR, so putting files in place is a rename;
    core.backup never takes a name with RESTORING_PREFIX along."""
    return Path(tempfile.mkdtemp(prefix=RESTORING_PREFIX + "kopie-", dir=settings.DATA_DIR))


def _rows(database: Path) -> dict[str, tuple[list[str], list[tuple]]]:
    kept = {}
    if not database.exists():
        return kept
    connection = sqlite3.connect(database)
    try:
        for table in KEPT_TABLES:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
            ).fetchone()
            if not exists:
                continue
            cursor = connection.execute(f'SELECT * FROM "{table}"')  # noqa: S608 (a fixed name)
            columns = [column[0] for column in cursor.description]
            kept[table] = (columns, cursor.fetchall())
    finally:
        connection.close()
    return kept


def _put_back(kept: dict) -> None:
    with connections["default"].cursor() as cursor:
        for table in reversed(KEPT_TABLES):
            if table in kept:
                cursor.execute(f'DELETE FROM "{table}"')  # noqa: S608
        for table in KEPT_TABLES:
            if table not in kept:
                continue
            columns, rows = kept[table]
            names = ", ".join(f'"{column}"' for column in columns)
            marks = ", ".join(["%s"] * len(columns))
            for row in rows:
                cursor.execute(f'INSERT INTO "{table}" ({names}) VALUES ({marks})', row)  # noqa: S608


def _triggers() -> set[tuple[str, str]]:
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")
        return set(cursor.fetchall())


def put_in_place(fetched: Fetched, *, own_requests: int = 0, before=None, then=None) -> None:
    """The fetched copy becomes this installation's administration.
    own_requests: 1 when a request calls this, 0 for the background thread.
    before() and then() run behind the same gate, so no request sees the
    copy without them: before() first, on the database as it was (the
    drafts made here, devices.outbox.keep_drafts); then() once the copy is
    in place (what was made here put back, outbox.after_copy). A then()
    that fails is logged; the copy stays."""
    _replace(
        fetched.database,
        fetched.files,
        fetched.manifest.mail_password,
        own_requests,
        before=before,
        then=then,
    )
    shutil.rmtree(fetched.database.parent, ignore_errors=True)


def reset_to_empty(*, own_requests: int = 1) -> None:
    """Back to an empty installation (Opnieuw koppelen, design K08): a new
    database with only this viewer's own accounts, without the files and
    the mail password of the main device's copy."""
    gone = dict.fromkeys(administration_files(), None)
    _replace(None, gone, "", own_requests)


def _replace(
    new_database: Path | None,
    files: dict,
    mail_password: str,
    own_requests: int,
    *,
    before=None,
    then=None,
):
    """files: path below DATA_DIR -> the new file, or None to remove it."""
    data_dir = Path(settings.DATA_DIR)
    database = database_path()
    with maintenance.gate.exclusive(own_requests=own_requests, reason=maintenance.COPY):
        if before is not None:
            try:
                before()
            except Exception as error:
                # Nothing replaced: what before() keeps would be lost.
                raise ApplyError(str(error)) from error
        triggers = _triggers()
        kept = _rows(database)
        mail_before = smtp.password()
        connections.close_all()
        with tempfile.TemporaryDirectory(prefix=RESTORING_PREFIX, dir=data_dir) as aside_dir:
            aside = Path(aside_dir)
            before = aside / "voor-de-kopie.sqlite3"
            for suffix in ("-wal", "-shm"):
                Path(f"{database}{suffix}").unlink(missing_ok=True)
            if database.exists():
                os.replace(database, before)
            moved: list[tuple[Path, Path]] = []  # (where it was, where it is now)
            placed: list[Path] = []
            try:
                if new_database is not None:
                    os.replace(new_database, database)
                call_command("migrate", interactive=False, verbosity=0)
                if not triggers <= _triggers():
                    raise ApplyError("de bescherming van uitgegeven documenten ontbreekt")
                _put_back(kept)
                # Only now the files: what they replace goes aside first.
                for index, (path, source) in enumerate(sorted(files.items())):
                    target = data_dir / path
                    if target.exists():
                        backup = aside / "bestanden" / str(index)
                        backup.parent.mkdir(exist_ok=True)
                        os.replace(target, backup)
                        moved.append((target, backup))
                    if source is not None:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        os.replace(source, target)
                        placed.append(target)
                smtp.set_password(mail_password)
            except Exception as error:
                logger.exception("Kopie neerzetten mislukt")
                connections.close_all()
                for target in placed:
                    target.unlink(missing_ok=True)
                for target, backup in moved:
                    os.replace(backup, target)
                for suffix in ("-wal", "-shm"):
                    Path(f"{database}{suffix}").unlink(missing_ok=True)
                if before.exists():
                    os.replace(before, database)
                else:
                    database.unlink(missing_ok=True)
                smtp.set_password(mail_before)
                raise ApplyError(str(error)) from error
        if then is not None:
            try:
                then()
            except Exception:
                logger.exception("Na de kopie terugzetten mislukt")
