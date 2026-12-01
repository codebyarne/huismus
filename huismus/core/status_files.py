# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The small JSON files in DATA_DIR where a background job keeps its status
between starts: the update check (core.updates), automatic backups
(core.auto_backups), the receipts folder (expenses.inbox) and reading
receipts (expenses.reading). One way to write them, so none of them can
be left half-written."""

import json
import threading
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any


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
