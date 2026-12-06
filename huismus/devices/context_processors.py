# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What every page needs to know about Apparaten (issue #74, step 4):

- viewer: this installation reads the main device's copy; nothing that
  changes something is shown (design K09), and the bar "Stand van 14:32"
  is on top of every page (K05, K06, K07).
- devices_stopped: this main device's administration moved to another
  device (H13): "Nieuwe factuur" and "Nieuw" are off, with the reason.
"""

from django.utils import timezone

from huismus.core import cloud_backups

from . import identity, sync
from . import state as device_state
from .places import relink_url


def devices(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    viewer = identity.is_viewer()
    try:
        state = device_state.load()
    except device_state.DeviceStateError:
        # Logged there; nothing about devices on the pages until it reads.
        return {"viewer": viewer, "devices_stopped": False}
    if not viewer:
        stopped = bool(state.moved and state.is_on)
        context = {"viewer": False, "devices_stopped": stopped}
        if stopped:
            from .series import main_device_name

            context["main_device_name"] = main_device_name()
            context["stopped_since"] = state.copy_at_time
        return context
    from . import outbox

    if identity.has_begun():
        # A phone without a main device yet (step 6e, design T03).
        return {
            "viewer": True,
            "begun": True,
            "devices_stopped": False,
            "viewer_bar": {"kind": "begun"},
            "main_device_name": "",
            "road_states": outbox.states(),
        }
    bar = None
    if state.first_done and not state.unlinked:
        at = state.copy_at_time
        local = timezone.localtime(at) if at else None
        kind = "newer" if state.newer_version else ("offline" if state.offline else "stand")
        relink = ""
        if state.failed and state.failure_reason in (cloud_backups.REFUSED, sync.NOT_LINKED):
            # The cloud refuses: the sentence of Back-ups and the way to link
            # again (product-owner agent 2026-12-02, 7).
            kind, relink = "refused", relink_url(state.place)
        bar = {
            "kind": kind,
            "sentence": sync.failure_sentence(state) if kind == "refused" else "",
            "relink": relink,
            "today": local is not None and local.date() == timezone.localdate(),
            "at": local,
        }
    return {
        "viewer": True,
        "devices_stopped": False,
        "viewer_bar": bar,
        "main_device_name": state.main_name,
        # What this device added on the road, by item id (design O04, O05).
        "road_states": outbox.states() if state.first_done else {},
    }
