# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the copy is (issue #74, step 4): choosing it, the same on the main
device (design H03) and on a viewer (K01), and how pages name it."""

from pathlib import Path

from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.core import app_store, auto_backups, cloud_backups, help

from . import state as device_state
from .store import DROPBOX, FOLDER, WEBDAV

# In the session between the steps of "Apparaat toevoegen" and K01.
PLACE = "devices_place"
# Back-ups' Dropbox and WebDAV pages go here after linking (core.cloud_views).
AFTER_LINK = "after_cloud_link"
# Docker: the folder below the convention of Back-ups (design H03).
DOCKER_FOLDER = auto_backups.LINKED_FOLDER / "Apparaten"


def place_label(place: str) -> str:
    return {DROPBOX: "Dropbox", WEBDAV: "WebDAV", FOLDER: _("Map")}.get(place, "")


def place_in(place: str) -> str:
    """Where the copies go, after "een kopie in": Dropbox, WebDAV, je map."""
    return {DROPBOX: "Dropbox", WEBDAV: "WebDAV", FOLDER: _("je map")}.get(place, "")


def place_path(state) -> str:
    """Where the copy is, for Dit apparaat (H16): Apps › Huismus › Apparaten."""
    if state.place == FOLDER:
        return state.folder
    if state.place == DROPBOX:
        return "Apps › Huismus › Apparaten"
    if state.place == WEBDAV:
        return f"{cloud_backups.load().webdav_url.rstrip('/')} › Huismus › Apparaten"
    return ""


def check_folder(text: str) -> Path:
    """The folder for the copy, checked as the backup folder is
    (core.auto_backups.check_folder). In Docker one inside the container is
    refused with the sentence of design H03b."""
    folder = Path(text.strip()).expanduser() if text.strip() else None
    if folder is not None and folder.is_absolute() and not settings.DESKTOP:
        if auto_backups._inside_container(folder.resolve()):
            raise auto_backups.FolderError(
                _(
                    "Deze map staat niet op een gekoppelde schijf. Kies een map onder"
                    " /backups, dan blijft de kopie bewaard als je Huismus bijwerkt."
                )
            )
    return auto_backups.check_folder(text)


def copy_line(at) -> str:
    """ "Kopie bijgewerkt om 14:32", with the day when it isn't today."""
    from huismus.core.templatetags.backups import moment

    local = timezone.localtime(at)
    if local.date() == timezone.localdate():
        return _("Kopie bijgewerkt om %(time)s") % {"time": local.strftime("%H:%M")}
    return _("Kopie bijgewerkt %(moment)s") % {"moment": moment(at)}


def choose_place(
    request, *, next_step: str, template: str, no_folder: bool = False, link_again: bool = False
):
    """The choice of H03 and K01: Dropbox or WebDAV through the link of
    Back-ups (linked there first when it isn't yet), or a folder. Not in
    the app, and not on a computer that links a phone that began (no_folder,
    design T07): an app can't see a folder of your computer."""
    no_folder = no_folder or settings.IOS
    cloud = cloud_backups.load()
    error = None
    chosen = request.POST.get("place", "")
    path = request.POST.get("other_path", "")
    if request.method == "POST":
        if chosen in (DROPBOX, WEBDAV):
            request.session[PLACE] = {"place": chosen, "folder": ""}
            # link_again (a viewer linking, K01): never the cloud linked
            # before, which may be another account than the main device's.
            if cloud.service != chosen or link_again:
                request.session[AFTER_LINK] = next_step
                if chosen == DROPBOX:
                    return redirect("business:backups_dropbox")
                return redirect("business:backups_webdav")
            return redirect(next_step)
        if chosen == FOLDER and no_folder:
            # The app for iPhone and iPad sees no folder of your computer
            # (design K01 in the app, product-owner agent 2026-12-03, 2).
            error = _("Kies waar de kopie staat.")
        elif chosen == FOLDER:
            try:
                folder = check_folder(path)
            except auto_backups.FolderError as problem:
                error = str(problem)
            else:
                request.session[PLACE] = {"place": FOLDER, "folder": str(folder)}
                return redirect(next_step)
        else:
            error = _("Kies waar de kopie staat.")
    else:
        current = device_state.load()
        chosen = current.place or cloud.service or (DROPBOX if no_folder else FOLDER)
        path = current.folder or ("" if settings.DESKTOP else str(DOCKER_FOLDER))
    return render(
        request,
        template,
        {
            "chosen": chosen,
            "other_path": path,
            "error": error,
            "cloud": cloud,
            "desktop": settings.DESKTOP,
            "docker_folder": str(DOCKER_FOLDER),
            "help_url": help.url("apparaten"),
            "site_help_url": _site_help_url(),
            "ios": settings.IOS,
            "no_folder": no_folder,
            # Where you get the app (#539); not for one that began on it.
            "app_store_url": "" if no_folder else app_store.link_on_this_device(),
        },
    )


def _site_help_url() -> str:
    """Hulp over Apparaten on the site: the app for iPhone and iPad opens it
    in Safari (product-owner agent 2026-12-06, 1)."""
    from django.utils.translation import get_language

    from huismus.core.site_urls import site_help_url

    return site_help_url(get_language(), "apparaten")


def chosen_place(request) -> dict | None:
    chosen = request.session.get(PLACE)
    if not isinstance(chosen, dict) or chosen.get("place") not in (DROPBOX, WEBDAV, FOLDER):
        return None
    return chosen


def relink_url(place: str) -> str:
    """Where Dropbox or WebDAV is linked again, as Back-ups does; on a
    viewer that page only links (core.cloud_views). "" for a folder."""
    if place == DROPBOX:
        return reverse("business:backups_dropbox") + "?opnieuw"
    if place == WEBDAV:
        return reverse("business:backups_webdav") + "?opnieuw"
    return ""
