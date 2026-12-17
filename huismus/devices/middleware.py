# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A viewer only reads (issue #74, step 4; design K09).

The templates leave out what a viewer can't do; this is the server's own
refusal behind that, per address (devices.viewer_routes): a POST to an
address that only reads, and every request to one that changes the
administration, gets a page that says where to do it. Until the first
copy is in only K04 is there, and once unlinked only K08.

On the main device it does nothing: one small file read per request
(devices.identity)."""

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render

from huismus.core import abilities

from . import identity, outbox
from . import state as device_state
from .viewer_routes import (
    BEGUN_EDIT,
    BEGUN_OWN,
    FIRST_START_WITHOUT_FILES,
    NEEDS_FILES,
    NEEDS_PDF,
    NOT_IN_THE_APP,
    OWN,
    READ,
    ROAD,
    ROAD_OWN,
    WHEN_UNLINKED,
    WHILE_LINKING,
    route_name,
)

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
RESTORE = "business:backups_restore"


class ViewerMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        """Linking began between the check below and the change (issue
        #515): nothing was changed (the view's transaction rolled back)."""
        if isinstance(exception, outbox.NotOnlyHere):
            return refused(request, device_state.State())
        return None

    def process_view(self, request, view_func, view_args, view_kwargs):
        name = route_name(request.resolver_match)
        if settings.IOS and name in NOT_IN_THE_APP:
            raise Http404
        if name in NEEDS_PDF and not abilities.makes_pdf():
            raise Http404
        if not abilities.makes_files():
            stop = _without_files(name)
            if stop is not None:
                return stop
        if not identity.is_viewer():
            return None
        if identity.has_begun():
            return _begun(request, name, view_kwargs)
        try:
            state = device_state.load()
        except device_state.DeviceStateError:
            # Unreadable: read nothing, change nothing (logged there).
            return None if name in WHILE_LINKING else refused(request, device_state.State())
        if state.unlinked:
            if name == RESTORE and not abilities.makes_files():
                # It would become a main device (step 6b, 7).
                return redirect("devices:unlinked")
            if name == RESTORE and not outbox.may_empty():
                # A backup back would lose what this device added and isn't
                # in the cloud (product-owner agent 2026-12-02, 8): K08b first.
                return redirect("devices:unlinked")
            return None if name in WHEN_UNLINKED else redirect("devices:unlinked")
        if not state.first_done and name not in WHILE_LINKING:
            return redirect("devices:pair_fetch")
        if name in OWN or name in ROAD:
            return None
        if name in READ and request.method in SAFE_METHODS:
            return None
        if name in ROAD_OWN and (
            request.method in SAFE_METHODS or own_draft(view_kwargs.get("pk"))
        ):
            return None
        # MAIN_ONLY, a POST to READ, and an address in no list at all.
        return refused(request, state)


def _without_files(name: str):
    """The app for iPhone and iPad, which makes no files (issue #74, step
    6b): what needs them is not there (404), and it is never a main device,
    so until it is linked only linking is there. Linked, or unlinked
    (where Terugzetten is off too, below), the viewer's own rules apply."""
    if name in NEEDS_FILES:
        raise Http404
    if not identity.is_viewer() and name not in FIRST_START_WITHOUT_FILES:
        return redirect("devices:pair")
    return None


def _begun(request, name, view_kwargs):
    """A phone that began without a main device (step 6e): what a viewer
    may do, with no copy to wait for, plus its welcome questions and "Zet
    Huismus op je computer"."""
    if name in OWN or name in ROAD or name in BEGUN_OWN:
        return None
    if name in BEGUN_EDIT and _only_here(BEGUN_EDIT[name], view_kwargs.get("pk")):
        return None
    if name in READ and request.method in SAFE_METHODS:
        return None
    if name in ROAD_OWN and (request.method in SAFE_METHODS or own_draft(view_kwargs.get("pk"))):
        return None
    return redirect("devices:to_computer")


def _only_here(model_label: str, pk) -> bool:
    """A row this phone added itself and is still only here (issue #515)."""
    from django.apps import apps

    made = apps.get_model(model_label).objects.filter(pk=pk).first()
    return made is not None and outbox.only_here(made)


def own_draft(pk) -> bool:
    """A draft this viewer made (issue #74, step 5c): the only document it
    changes."""
    from .road_documents import own_drafts

    return own_drafts().filter(pk=pk).exists()


def refused(request, state):
    return render(request, "devices/refused.html", {"main_name": state.main_name}, status=403)
