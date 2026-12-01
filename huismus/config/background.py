# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What runs in the background while Huismus runs, listed once. gunicorn's
one worker (gunicorn.conf.py) and the desktop app (desktop/app.py) start
all of it; the demo server (runserver_with_receipts) all but the backups
and the update check, as it uploads nothing and asks GitHub nothing on its
own. Started
once per process: with more workers, each would make its own backup."""


def start(*, backups_and_updates: bool = True) -> None:
    from huismus.core import auto_backups, updates
    from huismus.devices import sync
    from huismus.expenses import inbox, watch

    if backups_and_updates:
        # The daily backup (SPEC.md M15) and the daily look for a new
        # version (SPEC.md M11), each checked every hour.
        auto_backups.start_hourly_thread()
        updates.start_hourly_thread()
    # Every ten minutes a look in the receipts folder, and one at once when
    # something new is there (SPEC.md M20).
    inbox.start_thread()
    watch.start_thread()
    # The copy for the other devices, or fetching it on a viewer (issue #74,
    # M45): off until the user turns it on.
    sync.start_thread()
