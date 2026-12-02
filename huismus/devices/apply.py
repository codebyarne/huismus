# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Putting a copy in place on a viewer (issue #74, step 4).

Through the gate of a restore (core.maintenance): no page is served while
the database is replaced, and the requests that run finish first. Whole or
not at all: the database before stays next to it until the new one is in
place and migrated, and comes back when anything fails.

What stays this viewer's own: its accounts, preferences and sessions
(devices.copy.LOCAL_TABLES; the copy has none of them), so you stay signed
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
from huismus.core.backup import RESTORING_PREFIX

from .copy import Fetched

# The tables kept from this viewer, in an order their foreign keys allow.
KEPT_TABLES = ("auth_user", "core_userpreferences", "django_session")

logger = logging.getLogger("huismus.devices")


class ApplyError(Exception):
    """The copy could not be put in place; the database before is back."""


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
            cursor = connection.execute(f'SELECT * FROM "{table}"')  # noqa: S608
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


def put_in_place(fetched: Fetched | None, *, own_requests: int = 0) -> None:
    """The fetched copy becomes this installation's administration; None
    makes it empty again (Opnieuw koppelen, design K08). own_requests: 1
    when a request calls this, 0 for the background thread."""
    data_dir = Path(settings.DATA_DIR)
    database = database_path()
    with maintenance.gate.exclusive(own_requests=own_requests):
        triggers = _triggers()
        kept = _rows(database)
        connections.close_all()
        with tempfile.TemporaryDirectory(prefix=RESTORING_PREFIX, dir=data_dir) as aside:
            before = Path(aside) / "voor-de-kopie.sqlite3"
            for suffix in ("-wal", "-shm"):
                Path(f"{database}{suffix}").unlink(missing_ok=True)
            if database.exists():
                os.replace(database, before)
            try:
                if fetched is not None:
                    os.replace(fetched.database, database)
                    for path, source in fetched.files.items():
                        target = data_dir / path
                        target.parent.mkdir(parents=True, exist_ok=True)
                        os.replace(source, target)
                call_command("migrate", interactive=False, verbosity=0)
                if not triggers <= _triggers():
                    raise ApplyError("de bescherming van uitgegeven documenten ontbreekt")
                _put_back(kept)
            except Exception as error:
                logger.exception("Kopie neerzetten mislukt")
                connections.close_all()
                for suffix in ("-wal", "-shm"):
                    Path(f"{database}{suffix}").unlink(missing_ok=True)
                if before.exists():
                    os.replace(before, database)
                else:
                    database.unlink(missing_ok=True)
                raise ApplyError(str(error)) from error
        if fetched is not None:
            smtp.set_password(fetched.manifest.mail_password)
            shutil.rmtree(fetched.database.parent, ignore_errors=True)
        else:
            smtp.set_password("")
