# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instellingen › Apparaten on the main device (issue #74, step 4; design
docs/design/ronde-74-onderweg/, H01 to H17). Every form is a plain POST;
htmx only refreshes the progress and "Wacht op je andere apparaat…".

Adding the first device is three steps: where the copy goes (H03), the
recovery code if there is none yet (H04), the first copy (H05). Then the
link code (H06), which later devices get straight away."""

import functools

import segno
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from huismus.core import cloud_backups, help
from huismus.core.backup import sample_data_in_use

from . import identity, letters, pairing, sync
from . import state as device_state
from .models import MAIN_LETTER, Device
from .places import (
    PLACE,
    choose_place,
    chosen_place,
    copy_line,
    place_in,
    place_label,
    place_path,
    relink_url,
)
from .store import DROPBOX, FOLDER, CloudError, store_for


def _main_only(view):
    """A viewer has no Apparaten of its own: Instellingen is K10 there."""

    @functools.wraps(view)
    def wrapped(request, *args, **kwargs):
        if identity.is_viewer():
            return redirect("business:overview")
        return view(request, *args, **kwargs)

    return login_required(wrapped)


def _status_line(state) -> str:
    """Under the title (H07, H09, H10): how the copy is."""
    from huismus.core.templatetags.backups import moment

    if sync.busy():
        return _("Kopie wordt bijgewerkt…")
    if state.failed:
        if state.last_success_at:
            return _("Laatste kopie %(moment)s") % {"moment": moment(state.last_success_at)}
        return _("Nog geen kopie")
    if state.copy_at_time:
        return copy_line(state.copy_at_time)
    return ""


def _viewers():
    """The viewers still linked, with "Laatst gezien"."""
    rows = []
    for device in Device.objects.exclude(letter=MAIN_LETTER).filter(unlinked_at=None):
        rows.append({"device": device, "seen": sync.last_seen(device.letter)})
    return rows


def _failure(state) -> dict | None:
    """H10, H11: the sentence of Back-ups, and for a refused link the
    button to link again."""
    if not state.failed:
        return None
    relink = None
    if state.failure_reason in (cloud_backups.REFUSED, sync.NOT_LINKED) and relink_url(state.place):
        label = (
            _("Dropbox opnieuw koppelen")
            if state.place == DROPBOX
            else _("WebDAV opnieuw instellen")
        )
        relink = (relink_url(state.place), label)
    return {"at": state.last_failure_at, "sentence": sync.failure_sentence(state), "relink": relink}


@_main_only
def index(request):
    """Apparaten: empty with the explanation (H02), or this device and its
    viewers (H07), busy (H09) or failed (H10, H11)."""
    state = device_state.load()
    context = {
        "state": state,
        "on": state.is_on,
        "main_name": sync.main_name(),
        "viewers": _viewers(),
        "status_line": _status_line(state),
        "busy": sync.busy(),
        "failure": _failure(state),
        "moved": state.moved,
        "place_label": place_label(state.place),
        "place_in": place_in(state.place),
        "help_url": help.url("apparaten"),
        # The sample data never leaves this computer: no copy then.
        "sample_data": sample_data_in_use(),
    }
    return render(request, "devices/index.html", context)


@_main_only
def add(request):
    """Apparaat toevoegen, step 1: where the copy goes (H03, H03b). With the
    copy on already: straight to the link code."""
    state = device_state.load()
    if state.is_on and state.first_done and "plek" not in request.GET:
        return redirect("devices:link_code")
    return choose_place(request, next_step="devices:add_code", template="devices/add_place.html")


@_main_only
def add_code(request):
    """Step 2: the recovery code, for whom has none yet (H04). With one,
    straight on: the copy starts."""
    chosen = chosen_place(request)
    if chosen is None:
        return redirect("devices:add")
    config = cloud_backups.load()
    has_code = bool(cloud_backups.code()) and config.code_confirmed
    shown = request.POST.get("shown", "")
    if not has_code and request.method == "POST":
        try:
            has_code = cloud_backups.normalise_code(shown) == cloud_backups.code()
        except cloud_backups.CodeError:
            has_code = False
        if has_code:
            cloud_backups.confirm_code()
    if has_code:
        request.session.pop(PLACE, None)
        sync.turn_on(chosen["place"], chosen.get("folder", ""))
        _write_in_background()
        return redirect("devices:first_copy")
    return render(
        request,
        "devices/add_code.html",
        {
            "code": cloud_backups.grouped(cloud_backups.new_code()),
            "place_label": place_label(chosen["place"]),
            "folder": chosen["place"] == FOLDER,
        },
    )


def _write_in_background() -> None:
    if not sync.busy():
        sync.run_in_background(lambda: sync.main_round(force=True))


@_main_only
def first_copy(request):
    """Step 3: "Eerste kopie wegzetten…" with the files done (H05). Goes on
    by itself to the link code; refreshes with htmx, or reload the page."""
    state = device_state.load()
    if not state.is_on:
        return redirect("devices:add")
    if state.first_done:
        if request.headers.get("HX-Request"):
            response = HttpResponse(status=204)
            response["HX-Redirect"] = reverse("devices:link_code")
            return response
        return redirect("devices:link_code")
    if not sync.busy() and not state.failed and not sample_data_in_use():
        _write_in_background()
    done, total = (state.progress + [0, 0])[:2]
    return render(
        request,
        "devices/first_copy.html",
        {
            "state": state,
            "done": done,
            "total": total,
            "percent": int(done * 100 / total) if total else 0,
            "failure": _failure(state),
            "sample_data": sample_data_in_use(),
        },
    )


def _qr_svg(text: str) -> str:
    """The QR code, made here as SVG: no online service, works without JS
    (product-owner agent 2026-12-01)."""
    return segno.make(text, error="m").svg_inline(
        scale=5, border=0, omitsize=True, dark="#0b2b2b", light="#fff"
    )


@_main_only
def link_code(request):
    """The link code with its QR code (H06), expired (H06b) with
    "Nieuwe code". POST makes a new one."""
    state = device_state.load()
    if not state.is_on or not state.first_done:
        return redirect("devices:add")
    store = store_for(state.place, state.folder)
    error = None
    waiting = pairing.pending()
    try:
        if store is None:
            raise CloudError(cloud_backups.REFUSED, "niet gekoppeld")
        if request.method == "POST" or waiting is None:
            waiting = pairing.new_code(store, sync.main_name())
            if request.method == "POST":
                return redirect("devices:link_code")
    except letters.NoLetterLeft:
        error = _("Alle letters van B tot en met Z zijn uitgedeeld. Er kan geen apparaat meer bij.")
    except CloudError as problem:
        device_state.update(last_failure=timezone.now().isoformat(), failure_reason=problem.reason)
        error = sync.failure_sentence(device_state.load())
    context = {"error": error, "pending": waiting}
    if waiting is not None:
        context.update(
            code=pairing.grouped(waiting.code),
            expired=waiting.expired,
            qr=_qr_svg(pairing.grouped(waiting.code)),
        )
    return render(request, "devices/link_code.html", context)


@_main_only
def link_status(request):
    """ "Kijk of hij gekoppeld is": has a device claimed the code? Then to
    Apparaten. htmx asks this every few seconds; without JS the link."""
    state = device_state.load()
    store = store_for(state.place, state.folder) if state.is_on else None
    device = None
    if store is not None:
        try:
            device = pairing.settle_claim(store)
        except CloudError:
            device = None
    if device is not None:
        messages.success(
            request,
            _("%(name)s is gekoppeld als meekijker %(letter)s.")
            % {"name": device.name, "letter": device.letter},
        )
        if request.headers.get("HX-Request"):
            response = HttpResponse(status=204)
            response["HX-Redirect"] = reverse("devices:index")
            return response
        return redirect("devices:index")
    waiting = pairing.pending()
    if request.headers.get("HX-Request"):
        return render(
            request,
            "devices/_link_status.html",
            {"pending": waiting, "expired": waiting is None or waiting.expired},
        )
    return redirect("devices:link_code")


@_main_only
def this_device(request):
    """Dit apparaat on the main device (H16): its name, where the copy is,
    and Uitzetten (H17)."""
    state = device_state.load()
    if not state.is_on:
        return redirect("devices:index")
    main, _created = Device.objects.get_or_create(
        letter=MAIN_LETTER, defaults={"name": sync.default_main_name()}
    )
    error = None
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if not name:
            error = _("Vul een naam in.")
        else:
            main.name = name[:100]
            main.save(update_fields=["name", "updated_at"])
            messages.success(request, _("Naam opgeslagen."))
            return redirect("devices:this")
    return render(
        request,
        "devices/this_device.html",
        {
            "state": state,
            "main": main,
            "error": error,
            "status_line": _status_line(state),
            "place_label": place_label(state.place),
            "place_in": place_in(state.place),
            "place_path": place_path(state),
            "viewer_names": [row["device"].name for row in _viewers()],
        },
    )


@_main_only
@require_POST
def turn_off(request):
    """Uitzetten (H17): the viewers are unlinked, then no more copies. When
    the last copy that tells them can't be written, nothing changes and the
    page says why."""
    try:
        sync.turn_off()
    except sync.TurnOffError as error:
        messages.error(
            request,
            _("Apparaten staat nog aan: de laatste kopie lukte niet. %(reason)s")
            % {"reason": str(error)},
        )
        return redirect("devices:this")
    messages.success(request, _("Apparaten staat uit. Je administratie hier is niet veranderd."))
    return redirect("devices:index")


@_main_only
def device(request, letter):
    """The page of a viewer (H15): its letter, its name, last seen, and
    Ontkoppelen (H14)."""
    viewer = get_object_or_404(Device.objects.exclude(letter=MAIN_LETTER), letter=letter)
    error = None
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if not name:
            error = _("Vul een naam in.")
        else:
            viewer.name = name[:100]
            viewer.save(update_fields=["name", "updated_at"])
            messages.success(request, _("Naam opgeslagen."))
            return redirect("devices:device", letter=viewer.letter)
    return render(
        request,
        "devices/device.html",
        {"viewer": viewer, "seen": sync.last_seen(viewer.letter), "error": error},
    )


@_main_only
@require_POST
def unlink(request, letter):
    """Ontkoppelen (H14): this viewer gets no new copy. Its letter stays
    taken."""
    viewer = get_object_or_404(Device.objects.exclude(letter=MAIN_LETTER), letter=letter)
    if viewer.unlinked_at is None:
        viewer.unlinked_at = timezone.now()
        viewer.save(update_fields=["unlinked_at", "updated_at"])
        # The next copy says so; written now, so the viewer hears it soon.
        device_state.update(fingerprint="")
        _write_in_background()
    messages.success(request, _("%(name)s is ontkoppeld.") % {"name": viewer.name})
    return redirect("devices:index")
