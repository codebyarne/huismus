# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Work that a page starts but doesn't wait for: "Nu ophalen" for the
receipts folder (expenses.inbox), reading receipts (expenses.reading) and
an upload to the cloud (core.cloud_backups)."""

import logging
import threading
from collections.abc import Callable

from django.db import connections


def start(work: Callable[[], object], *, name: str, logger: logging.Logger, failure: str) -> None:
    """Runs work in a thread of its own. An error lands in logger with the
    message failure instead of only on stderr; the thread's own database
    connections are closed afterwards, as they would stay open otherwise."""

    def run():
        try:
            work()
        except Exception:
            logger.exception(failure)
        finally:
            connections.close_all()

    threading.Thread(target=run, name=name, daemon=True).start()
