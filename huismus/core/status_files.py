# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The small JSON files in DATA_DIR where a background job keeps its status
between starts: the update check (core.updates), automatic backups
(core.auto_backups), the receipts folder (expenses.inbox) and reading
receipts (expenses.reading). One way to write them, so none of them can
be left half-written."""

import json
import logging
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger("huismus")


@dataclass
class Attempts:
    """When a job last worked and last failed, for a status that shows a
    red line until the next success: backups to a folder or the cloud,
    and reading receipts. ISO timestamps, so the file stays readable."""

    last_success: str = ""
    last_failure: str = ""
    failure_reason: str = ""  # one of the job's own reasons

    @property
    def last_success_at(self) -> datetime | None:
        return datetime.fromisoformat(self.last_success) if self.last_success else None

    @property
    def last_failure_at(self) -> datetime | None:
        return datetime.fromisoformat(self.last_failure) if self.last_failure else None

    @property
    def failed(self) -> bool:
        """The last attempt failed (after the last one that worked)."""
        failure, success = self.last_failure_at, self.last_success_at
        return failure is not None and (success is None or failure > success)


def read[T](path: Path, kind: type[T], *, damaged: T | None = None) -> T:
    """The status in path as a kind (a dataclass). No file yet: kind()
    with its defaults. A file that can't be read or isn't a JSON object:
    logged, and damaged, or kind() when there is none. Fields the file
    doesn't have get their default; keys kind doesn't know (an older or
    newer version wrote them) are left out."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return kind()
    except (OSError, ValueError) as error:
        data = error
    if not isinstance(data, dict):
        logger.warning("%s is niet te lezen: %s", path.name, data)
        return kind() if damaged is None else damaged
    names = {field.name for field in fields(kind)}
    return kind(**{key: value for key, value in data.items() if key in names})


def write_json(path: Path, data: dict[str, Any]) -> None:
    """Written to a temporary file first and then renamed over the old one.
    The temporary name starts with the file's own name, so a backup made
    at this moment leaves it out together with the file."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def update[T](lock: threading.Lock, load: Callable[[], T], path: Path, changes: dict) -> T:
    """Reads the status with load(), sets the changed fields, writes it to
    path and returns it; under lock, so two threads never lose each
    other's change. T is a dataclass."""
    with lock:
        status = load()
        for key, value in changes.items():
            setattr(status, key, value)
        write_json(path, asdict(status))
        return status
