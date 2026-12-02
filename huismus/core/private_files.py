# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Small secrets kept in a file of their own in DATA_DIR, readable only by
Huismus: the mail password (business.smtp) and the AI connection's key
(assistants.key). Not in the database, so not in a backup."""

import os
from pathlib import Path

# The names in DATA_DIR of the apps' own files that stay out of every
# backup, here so that core.backup can leave them out without importing
# those apps.
AI_CONNECTION_KEY_FILE = "mcp-key"  # assistants.key
AI_SERVICE_FILE_PREFIX = "ai-service"  # expenses.ai_service: its settings and key
THIS_DEVICE_FILE = "this-device.json"  # devices.identity: which device this is
DEVICES_STATE_FILE_PREFIX = "devices"  # devices.state: the key and link code of the copy


def write_owner_only(path: Path, value: str | bytes) -> None:
    """Written to a temporary file first and then renamed, so a half-written
    secret never exists; the file is created owner-only, never briefly
    readable."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    if isinstance(value, bytes):
        with os.fdopen(descriptor, "wb") as file:
            file.write(value)
    else:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(value)
    temporary.replace(path)
