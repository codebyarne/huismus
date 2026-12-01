# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""gunicorn reads this file from its working directory (/app in the
Docker image). One worker, the default: the daily backup thread and the
gate that stops pages during a restore live in one process
(huismus/core/auto_backups.py, huismus/core/maintenance.py)."""

workers = 1
# "Nu back-up maken" and restoring run inside a request; on a Raspberry Pi
# that can take longer than gunicorn's default 30 seconds.
timeout = 300


def post_worker_init(worker):
    """The background work (huismus.config.background), started once the
    worker has loaded Django."""
    from huismus.config import background

    background.start()
