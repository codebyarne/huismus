# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linking as a viewer, and what a viewer has of its own (issue #74, step
4; design docs/design/ronde-74-onderweg/, K00 to K10).

Linking only starts on an empty installation (K00): an administration is
never replaced without asking (product-owner agent 2026-12-01). Until the
first copy is in, the viewer shows only K04 (devices.middleware)."""

import os
import socket
from types import SimpleNamespace

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from huismus.core import cloud_backups
from huismus.overview import sample_data

from . import apply, drafts, identity, items, outbox, pairing, sync
from . import state as device_state
from .places import PLACE, choose_place, chosen_place, place_label
from .store import CloudError, store_for


def _may_link() -> bool:
    """On an empty installation, or on a phone that began without a main
    device (step 6e): what it added comes along."""
    if identity.has_begun():
        return True
    return not identity.is_viewer() and sample_data.is_empty() and not device_state.load().is_on


def default_name() -> str:
    """This device's name for the main device's list: the computer's name
    in the desktop app; in Docker "Huismus in Docker" (a container's own
    name is a number). The main device can change it (H15). In the app for
    iPhone and iPad: "iPhone" or "iPad", which the app says
    (HUISMUS_DEVICE_KIND); its host name is "localhost" (TestFlight, #74
    step 6d)."""
    if settings.IOS:
        return os.environ.get("HUISMUS_DEVICE_KIND", "").strip()[:100] or "iPhone"
    if settings.DESKTOP:
        name = socket.gethostname().removesuffix(".local").strip()
        if name:
            return name[:100]
    return _("Huismus in Docker")


@login_required
def pair(request):
    """Koppelen met je hoofdapparaat, step 1: where the copy is (K01)."""
    if not _may_link():
        return redirect("home")
    return choose_place(
        request, next_step="devices:pair_code", template="devices/pair_place.html", link_again=True
    )


# Under which field each refusal shows (K03, K03b, K03c).
LINK_ERROR_FIELDS = {
    pairing.WRONG_LINK_CODE: "link_code",
    pairing.WRONG_RECOVERY_CODE: "recovery_code",
    pairing.NO_COPY: "place",
}


def _link_error(kind: str) -> tuple[str, str]:
    texts = {
        pairing.WRONG_LINK_CODE: _(
            "Deze code klopt niet of is verlopen. Maak op je hoofdapparaat een nieuwe en"
            " probeer het opnieuw."
        ),
        pairing.WRONG_RECOVERY_CODE: _(
            "Deze herstelcode past niet bij de kopie in je cloud. Gebruik dezelfde als voor"
            " je back-ups."
        ),
        pairing.NO_COPY: _(
            "In deze cloud staat geen kopie van Huismus. Kies dezelfde cloud als op je"
            " hoofdapparaat."
        ),
    }
    return LINK_ERROR_FIELDS[kind], texts[kind]


@login_required
def pair_code(request):
    """Step 2: the link code and the recovery code (K02), with what was
    wrong under its field (K03, K03b, K03c); everything stays filled in."""
    if not _may_link():
        return redirect("home")
    chosen = chosen_place(request)
    if chosen is None:
        return redirect("devices:pair")
    errors = {}
    link_code = request.POST.get("link_code", "")
    recovery_code = request.POST.get("recovery_code", "")
    if request.method == "POST":
        try:
            recovery = cloud_backups.normalise_code(recovery_code)
        except cloud_backups.CodeError as problem:
            if recovery_code.strip():
                errors["recovery_code"] = str(problem)
            else:
                errors["recovery_code"] = _("Vul de herstelcode in.")
        if not pairing.normalise(link_code):
            errors["link_code"] = _("Vul de koppelcode in.")
        store = store_for(chosen["place"], chosen.get("folder", ""))
        if store is None:
            errors["place"] = _("Kies je cloud opnieuw.")
        if not errors:
            try:
                linked = pairing.claim(store, link_code, recovery, default_name())
            except pairing.LinkError as problem:
                field, text = _link_error(problem.kind)
                errors[field] = text
            except CloudError as problem:
                errors["place"] = _place_error(chosen, problem)
            else:
                _become_viewer(request, chosen, recovery, linked)
                return redirect("devices:pair_fetch")
    return render(
        request,
        "devices/pair_code.html",
        {
            "errors": errors,
            "link_code": link_code,
            "recovery_code": recovery_code,
            "place_label": place_label(chosen["place"]),
        },
    )


def _place_error(chosen, problem) -> str:
    probe = device_state.State(
        place=chosen["place"], folder=chosen.get("folder", ""), failure_reason=problem.reason
    )
    return sync.failure_sentence(probe) or _("Dat lukte niet. Probeer het later nog eens.")


def _become_viewer(request, chosen, recovery: str, linked) -> None:
    cloud_backups.use_code(recovery)
    begun = identity.has_begun()
    if begun:
        # Before anything goes to the cloud: its letter on what it added,
        # and its answers first (step 6e).
        outbox.link_begun(linked.letter)
    identity.become_viewer(linked.letter, begun=begun)
    device_state.installation()
    device_state.update(
        place=chosen["place"],
        folder=chosen.get("folder", ""),
        identity=linked.manifest.identity,
        main_name=linked.manifest.main_name,
        seq=0,
        first_done=False,
        unlinked=False,
        newer_version=False,
        offline=False,
    )
    request.session.pop(PLACE, None)
    _fetch_in_background()


def _fetch_in_background() -> None:
    if not sync.busy():
        sync.run_in_background(_first_fetch)


def _first_fetch() -> None:
    """The first copy, with the screen on in the app (core.ios_awake)."""
    from huismus.core import ios_awake

    with ios_awake.awake():
        sync.viewer_round()


@login_required
def pair_fetch(request):
    """Step 3: "Kopie ophalen…" with the files done (K04). A fetch that broke
    off goes on: what is in already isn't fetched again."""
    if not identity.is_viewer():
        return redirect("home")
    state = device_state.load()
    if state.refused:
        # The main device refused the claim (an old or late code, K03).
        place = {"place": state.place, "folder": state.folder}
        if identity.was_begun():
            # A phone that began keeps what it added (step 6e).
            outbox.back_to_begun()
            identity.back_to_begun()
            device_state.forget()
        else:
            _make_empty()
        request.session[PLACE] = place
        messages.error(request, _link_error(pairing.WRONG_LINK_CODE)[1])
        return _to(request, "devices:pair_code")
    if state.first_done:
        messages.success(request, _("De kopie is binnen. Je kijkt nu mee met je hoofdapparaat."))
        return _to(request, "home")
    if not sync.busy():
        _fetch_in_background()
    done, total = (state.progress + [0, 0])[:2]
    return render(
        request,
        "devices/pair_fetch.html",
        {
            "state": state,
            "letter": identity.this_device_letter(),
            "name": default_name(),
            "done": done,
            "total": total,
            "percent": int(done * 100 / total) if total else 0,
            "main_name": state.main_name,
            "newer_version": state.newer_version,
            "offline": state.offline,
        },
    )


def _to(request, name: str):
    """A redirect, also for htmx's every-few-seconds look (HX-Redirect)."""
    if request.headers.get("HX-Request"):
        response = HttpResponse(status=204)
        response["HX-Redirect"] = reverse(name)
        return response
    return redirect(name)


@login_required
def unlinked(request):
    """Dit apparaat is ontkoppeld (K08): the main device removed it, turned
    Apparaten off, or this device unlinked itself."""
    state = device_state.load()
    if not identity.is_viewer() or not state.unlinked:
        return redirect("home")
    # What isn't in the cloud yet: one more try, then K08b if it stays.
    if outbox.not_in_cloud() and request.method == "GET":
        _send(state)
    pending = [outbox.load(entry) for entry in outbox.entries() if not entry["in_cloud"]]
    return render(
        request,
        "devices/unlinked.html",
        {
            "main_name": state.main_name,
            "name": default_name(),
            "place": place_label(state.place),
            # As a RoadItem for devices/_road_title.html: each kind its line.
            "pending": [
                SimpleNamespace(kind=item["kind"], summary=items.summary(item)) for item in pending
            ],
            "anything": bool(outbox.entries()),
            "may_empty": outbox.may_empty(),
            # Drafts made here go with Opnieuw koppelen or a backup back
            # (product-owner agent 2026-12-03, 2).
            "drafts": drafts.drafts_here(),
        },
    )


def _send(state) -> bool:
    """Whatever waits here into the cloud, now. False when it can't."""
    store = store_for(state.place, state.folder)
    if store is None or not state.identity:
        return False
    try:
        outbox.upload(store, state.identity, identity.this_device_letter())
    except CloudError:
        return False
    return True


@login_required
def keep_file(request):
    """Bewaren als bestand (K08b): everything not in the cloud, in one
    encrypted file, to read in on the main device (H15)."""
    state = device_state.load()
    if not identity.is_viewer() or not state.identity or not outbox.not_in_cloud():
        return redirect("home")
    data = outbox.bundle(state.identity)
    letter = identity.this_device_letter()
    day = timezone.localdate().isoformat()
    response = HttpResponse(data, content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="huismus-onderweg-{letter}-{day}.age"'
    if settings.IOS:
        # Kept only once the share sheet saved it, not after Annuleren
        # (core.ios_downloads).
        response.after_saved = outbox.mark_kept
    else:
        outbox.mark_kept()
    return response


@login_required
@require_POST
def relink(request):
    """Opnieuw koppelen (K08, its dialog): this installation is empty again
    and starts at K01; linking gives it a new letter. The copy was the main
    device's: nothing of this device's own goes, as a viewer adds nothing
    in step 4; what this device added only once it is in the cloud or kept
    as a file."""
    if identity.has_begun() or not identity.is_viewer() or not device_state.load().unlinked:
        # Never on a phone that began: it would empty what it holds (6e).
        return redirect("home")
    if not outbox.may_empty():
        # Product-owner agent 2026-12-02, 8: never while something of this
        # device isn't in the cloud or in a kept file (a B number lost).
        messages.error(request, _("Bewaar eerst als bestand wat nog niet in je cloud staat."))
        return redirect("devices:unlinked")
    _make_empty()
    return redirect("devices:pair")


def _make_empty() -> None:
    apply.reset_to_empty(own_requests=1)
    outbox.clear()
    identity.become_unlinked()
    device_state.forget()


@login_required
@require_POST
def unlink_self(request):
    """Dit apparaat ontkoppelen (K10, the dialog of H14): the main device
    hears it, and this device gets no new copy."""
    if identity.has_begun() or not identity.is_viewer():
        # A phone that began has nothing to unlink from (step 6e).
        return redirect("home")
    state = device_state.load()
    # First what was added here (K10, eis 9); what doesn't make it, K08b
    # keeps as a file.
    _send(state)
    store = store_for(state.place, state.folder)
    if store is not None and state.identity:
        try:
            pairing.say_left(store, identity.this_device_letter(), state.identity)
        except CloudError:
            pass  # the main device unlinks it there itself
    device_state.update(unlinked=True)
    return redirect("devices:unlinked")
