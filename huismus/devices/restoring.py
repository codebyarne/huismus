# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Restoring a backup never gives numbers twice (issue #74, besluit 3b;
product-owner agent 2026-12-01 and 2026-12-02).

Once there is a copy for the other devices, the newest state of the
administration may be that copy, not the backup you restore: a laptop that
died after its last backup but before its last copy. Restoring the older
backup would hand out the numbers that the copy already holds again (hard
rule 3). So Terugzetten asks the store for the newest copy, and when it is
newer than the backup says so and restores the copy instead. The copy is a
whole backup (devices.copy.to_backup): only the recovery code is needed.

Which store: the one this installation writes to, or else the folder
Apparaten through the link of Back-ups (a new computer that restores from
Dropbox or WebDAV). A copy in a folder that this installation doesn't know
can't be seen.
"""

import logging
from datetime import datetime
from pathlib import Path

from django.utils import timezone

from huismus.core import cloud_backups

from . import copy
from . import state as device_state
from .store import CloudError, CloudStore, store_for

logger = logging.getLogger("huismus.devices")


def _store():
    try:
        state = device_state.load()
    except device_state.DeviceStateError:
        state = device_state.State()
    if state.is_on:
        return store_for(state.place, state.folder)
    service = cloud_backups.remote()
    return CloudStore(service) if service is not None else None


def newer_copy(created: datetime) -> copy.Manifest | None:
    """The newest copy in the store when it is newer than a backup from
    created; None when there is none, or it can't be read now."""
    store = _store()
    code = cloud_backups.code()
    if store is None or not code:
        return None
    try:
        manifest = copy.newest(store, code)
    except (CloudError, copy.CopyError) as error:
        logger.warning("Kopie in de cloud niet te lezen bij terugzetten: %s", error)
        return None
    if manifest is None:
        return None
    if timezone.is_naive(created):
        created = timezone.make_aware(created)
    return manifest if manifest.written > created else None


def copy_as_backup(seq: int, destination: Path) -> copy.Manifest:
    """Copy seq as an ordinary backup archive at destination. CloudError
    or CopyError when it can't be fetched."""
    store = _store()
    if store is None:
        raise CloudError(cloud_backups.REFUSED, "geen plek voor de kopie")
    manifest = copy.read_manifest(store, seq, cloud_backups.code())
    copy.to_backup(store, manifest, destination)
    return manifest
