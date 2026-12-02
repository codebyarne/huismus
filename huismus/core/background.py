# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Work in a thread of its own. start(): what a page starts but doesn't
wait for ("Nu ophalen" for the receipts folder, reading receipts, an upload
to the cloud). repeat(): what runs again and again while Huismus runs
(backups, the update check, the receipts folder); which of those run is
listed once, in huismus.config.background."""

import logging
import threading
import time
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


def repeat(
    work: Callable[[], float | None],
    *,
    seconds: float,
    name: str,
    logger: logging.Logger,
    failure: str,
) -> threading.Thread:
    """Runs work now and then again and again in a thread of its own, until
    the process ends: after the seconds work returns, or after `seconds`
    when it returns None. A failure lands in logger with the message
    failure, and the loop goes on after `seconds`. The thread closes its
    database connections after every round, as they would stay open
    otherwise."""

    def run():
        while True:
            pause = seconds
            try:
                wait = work()
                if wait is not None:
                    pause = wait
            except Exception:
                logger.exception(failure)
            finally:
                connections.close_all()
            time.sleep(pause)

    thread = threading.Thread(target=run, name=name, daemon=True)
    thread.start()
    return thread
