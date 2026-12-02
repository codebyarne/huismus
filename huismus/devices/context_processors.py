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

from . import identity
from . import state as device_state


def devices(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    viewer = identity.is_viewer()
    state = device_state.load()
    if not viewer:
        stopped = bool(state.moved and state.is_on)
        context = {"viewer": False, "devices_stopped": stopped}
        if stopped:
            from .series import main_device_name

            context["main_device_name"] = main_device_name()
            context["stopped_since"] = state.copy_at_time
        return context
    bar = None
    if state.first_done and not state.unlinked:
        at = state.copy_at_time
        local = timezone.localtime(at) if at else None
        bar = {
            "kind": "newer" if state.newer_version else ("offline" if state.offline else "stand"),
            "today": local is not None and local.date() == timezone.localdate(),
            "at": local,
        }
    return {
        "viewer": True,
        "devices_stopped": False,
        "viewer_bar": bar,
        "main_device_name": state.main_name,
    }
