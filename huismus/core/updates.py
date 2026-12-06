# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Updates in the desktop app (SPEC.md M11; huismus-intern/besluiten.md, 2026-10-29).

The app looks in GitHub Releases for a newer version: the one outgoing
request Huismus makes (SPEC.md principle 6), and it can be turned off. It
fetches only the public release list and sends nothing but a User-Agent.
When it finds a newer version it downloads it in the background and
checks it against the SHA-256 GitHub lists for the file (prepare). The
next time the app opens, before the window shows Huismus, it makes a
backup and hands the file to the desktop shell, which replaces the app
and starts it again (install_at_start, desktop/updater.py); never in the
middle of a session. "Bijwerken" on Instellingen → Updates does the same
right away. The first start of the new version runs the migrations; if
they fail, the shell offers to restore that backup
(huismus-intern/besluiten.md, 2026-11-04).

On a Mac a new version may ask a newer macOS than this one has (0.1.4 asked
15 instead of 14). After downloading, the shell reads the minimum from the
new app (minimum_os, desktop/updater.py); on an older macOS the current
version stays and Instellingen → Updates says to update macOS first
(needs_macos; issue #155).

Whether to look and what was found belong to this computer, like the
backup folder: a small file next to the database that no backup carries
(UPDATE_STATUS_FILE_NAME).

Huismus in Docker looks too, from gunicorn's worker (start_hourly_thread),
but only to say so: the overview and Instellingen → Updates name the new
version and what to type. It never downloads or replaces anything; the
user updates with `docker compose pull` (huismus-intern/besluiten.md,
2026-11-04).
"""

import hashlib
import json
import logging
import os
import platform
import re
import sys
import threading
import tomllib
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from . import background, status_files
from .backup import UPDATE_STATUS_FILE_NAME

logger = logging.getLogger("huismus.updates")


@dataclass
class DesktopHooks:
    """What the desktop shell lends this module once its server runs
    (desktop/app.py, App.boot, through connect_desktop()). All None outside
    the packaged app (Docker, tests, the demo server): then install() says
    updating only works in the app, and nothing is held back for macOS."""

    # Takes the checked file, starts replacing the app and closes it, or
    # raises UpdateError.
    installer: Callable[[Path, str], None] | None = None
    # Raises UpdateError when the app can't replace itself where it is, so
    # no download or backup is spent on it.
    precheck: Callable[[], None] | None = None
    # The macOS a downloaded .dmg needs (LSMinimumSystemVersion), "" when it
    # names none; only on a Mac. Set before the hourly thread's first
    # prepare(); install() reads the package again anyway, so a minimum
    # missed then is found before anything changes.
    minimum_os: Callable[[Path], str] | None = None


hooks = DesktopHooks()


def connect_desktop(
    *,
    installer: Callable[[Path, str], None],
    precheck: Callable[[], None],
    minimum_os: Callable[[Path], str] | None = None,
) -> None:
    """The desktop shell's one call to make updating work in the app."""
    hooks.installer, hooks.precheck, hooks.minimum_os = installer, precheck, minimum_os


RELEASES_URL = "https://api.github.com/repos/codebyarne/huismus/releases"
# The file a release carries for each platform (built by release.yml).
ASSET_NAMES = {
    "darwin": "Huismus-{version}-macos.dmg",
    "win32": "Huismus-{version}-windows.exe",
}
CHECK_EVERY = timedelta(hours=24)
TIMEOUT_SECONDS = 15
# Far above a real release (about 45 MB) and its list.
MAX_DOWNLOAD_BYTES = 500_000_000
MAX_LIST_BYTES = 5_000_000
VERSION_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")

_status_lock = threading.Lock()


class UpdateError(Exception):
    """Updating stopped before anything changed. Its code (str(error)) says
    why; core.update_views turns it into a sentence."""


class NeedsNewerMacOS(UpdateError):
    """The new version needs a newer macOS than this Mac has: no error to
    the user, Instellingen → Updates says what to do (issue #155)."""

    def __init__(self):
        super().__init__("macos")


@dataclass
class Release:
    version: str
    page_url: str
    asset_url: str
    asset_name: str
    sha256: str  # "" when GitHub lists none: then it can't be installed


@dataclass
class Status:
    enabled: bool = True
    last_check: str = ""  # ISO timestamp
    available: dict = field(default_factory=dict)  # a Release, or {}
    # Set just before the app replaces itself; read by the new version's
    # first start (desktop/app.py), then cleared.
    pending: dict = field(default_factory=dict)  # from_version, to_version, backup
    # For the overview's toast after the next start: the version that didn't
    # get installed (desktop/app.py).
    not_installed: str = ""
    # The checked file that waits for the next start (prepare): version,
    # path, sha256, minimum_os (the oldest macOS it opens on, "" if unknown).
    downloaded: dict = field(default_factory=dict)
    # When downloading last failed (ISO timestamp): tried again a day later.
    download_failed: str = ""
    # The version that didn't get installed automatically once: the next
    # starts leave it to the button on Updates (install_at_start).
    auto_failed: str = ""
    # The version whose "Huismus is bijgewerkt" notice was closed or whose
    # "Wat is er nieuw" was opened: the overview's notice stays until then
    # (updated_to). "" until the overview first had something to say.
    seen_version: str = ""

    @property
    def release(self) -> Release | None:
        return Release(**self.available) if self.available else None


def current_version() -> str:
    """From pyproject.toml, which the desktop app carries too
    (desktop/huismus.spec). The app for iPhone and iPad can carry only
    folders, so ios/maak.py writes the version in huismus/VERSION."""
    pyproject = Path(settings.BASE_DIR) / "pyproject.toml"
    if not pyproject.exists():
        return (Path(settings.CODE_DIR) / "VERSION").read_text(encoding="utf-8").strip()
    return tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]


def asset_name(version: str) -> str:
    """This computer's file in a release. The macOS one anywhere else too:
    Docker never updates, and the tests run on Linux."""
    return ASSET_NAMES.get(sys.platform, ASSET_NAMES["darwin"]).format(version=version)


def _parse(version: str) -> tuple[int, int, int] | None:
    match = VERSION_TAG.match(version if version.startswith("v") else f"v{version}")
    return tuple(int(part) for part in match.groups()) if match else None


def is_newer(version: str, than: str) -> bool:
    new, old = _parse(version), _parse(than)
    return new is not None and old is not None and new > old


# -- The status file ----------------------------------------------------------


def _status_path() -> Path:
    return Path(settings.DATA_DIR) / UPDATE_STATUS_FILE_NAME


def load_status() -> Status:
    # Damaged: don't look for updates rather than assume it was on.
    return status_files.read(_status_path(), Status, damaged=Status(enabled=False))


def update_status(**changes) -> Status:
    return status_files.update(_status_lock, load_status, _status_path(), changes)


# -- Looking for a new version ------------------------------------------------


def _test_list() -> str:
    """HUISMUS_RELEASES_URL: a fake list for tests and the demo server.
    Never in the packaged app (huismus-intern/besluiten.md, 2026-10-29)."""
    if getattr(sys, "frozen", False):
        return ""
    return os.environ.get("HUISMUS_RELEASES_URL", "")


def releases_url() -> str:
    return _test_list() or RELEASES_URL


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Huismus"})
    # The fixed https:// RELEASES_URL, or a test list outside the packaged app.
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # nosec B310
        return response.read(MAX_LIST_BYTES)


def newest_release(releases: list, current: str) -> Release | None:
    """The newest release that isn't a draft or pre-release, is newer than
    the current version, and has a file for this platform. In Docker any
    such release counts: its image is published with it, and it carries no
    file to download."""
    best = None
    for entry in releases:
        if entry.get("draft") or entry.get("prerelease"):
            continue
        tag = entry.get("tag_name", "")
        if not is_newer(tag, current):
            continue
        version = tag.removeprefix("v")
        wanted = asset_name(version)
        asset = next((a for a in entry.get("assets", []) if a.get("name") == wanted), None)
        if not settings.DESKTOP:
            asset, wanted = {}, ""
        elif asset is None:
            continue
        digest = asset.get("digest") or ""
        release = Release(
            version=version,
            page_url=entry.get("html_url", ""),
            asset_url=asset.get("browser_download_url", ""),
            asset_name=wanted,
            sha256=digest.removeprefix("sha256:").lower() if digest.startswith("sha256:") else "",
        )
        if best is None or is_newer(release.version, best.version):
            best = release
    return best


def check(now: datetime | None = None) -> Release | None:
    """Fetches the release list and records what's available. Silent on a
    network error (no internet): the last result stays."""
    try:
        return look_now(now)
    except UpdateError:
        return load_status().release


def look_now(now: datetime | None = None) -> Release | None:
    """check(), but UpdateError("look") when GitHub can't be reached, so
    "Nu zoeken" on Instellingen → Updates can say so."""
    if by_store():
        return None
    now = now or timezone.localtime()
    try:
        releases = json.loads(_fetch(releases_url()))
    except (OSError, ValueError) as error:
        logger.info("Zoeken naar een nieuwe versie lukte niet: %s", error)
        raise UpdateError("look") from error
    release = newest_release(releases if isinstance(releases, list) else [], current_version())
    update_status(last_check=now.isoformat(), available=asdict(release) if release else {})
    return release


def by_store() -> bool:
    """The Windows app from the Microsoft Store (settings.STORE): the Store
    updates it, so Huismus never looks, downloads or installs itself
    (SPEC.md M11, "Microsoft Store"; huismus-intern/besluiten.md, 2026-11-13).
    The app for iPhone and iPad too: the App Store updates it (issue #74,
    step 6c)."""
    return settings.STORE or settings.IOS


def check_if_due(now: datetime | None = None) -> None:
    """At start and once a day after (desktop/app.py, start_hourly_thread),
    if it's on."""
    status = load_status()
    if not status.enabled or by_store():
        return
    now = now or timezone.localtime()
    last = datetime.fromisoformat(status.last_check) if status.last_check else None
    if last is None or now - last >= CHECK_EVERY:
        check(now)


def available() -> Release | None:
    """What the overview and Instellingen → Updates show: a newer version,
    found earlier, and only while looking is on."""
    status = load_status()
    release = status.release
    if not status.enabled or release is None or by_store():
        return None
    # Found by an older version than this one (after updating by hand).
    return release if is_newer(release.version, current_version()) else None


# -- "Huismus is bijgewerkt" ---------------------------------------------------


def updated_to() -> str:
    """The version the overview's notice says Huismus was updated to: the
    running one, until it's seen (seen). In the desktop app after it
    updated itself, in Docker after `docker compose pull`. Without a seen
    version an administration from before this notice gets it once; a new
    one never does, as the overview marks the version seen first
    (overview.views._updated_to). "" when there is nothing to say."""
    seen_version = load_status().seen_version
    current = current_version()
    if not seen_version or is_newer(current, seen_version):
        return current
    if seen_version != current:
        # An older version put back by hand: nothing new about it, and the
        # next newer one gets the notice again.
        mark_seen()
    return ""


def mark_seen() -> None:
    """The notice was closed, or "Wat is er nieuw" opened."""
    if load_status().seen_version != current_version():
        update_status(seen_version=current_version())


# -- Downloading ahead ---------------------------------------------------------


def _update_folder() -> Path:
    folder = Path(settings.DATA_DIR).parent / ".huismus-update"
    folder.mkdir(exist_ok=True)
    return folder


def _forget_download(status: Status) -> None:
    if status.downloaded.get("path"):
        Path(status.downloaded["path"]).unlink(missing_ok=True)
    update_status(downloaded={})


def prepare(now: datetime | None = None) -> None:
    """After a check (desktop/app.py): downloads and checks a newer
    version, so the next start can install it. Silent when that fails;
    tried again a day later. Never in Docker."""
    release = available()
    if release is None or not settings.DESKTOP:
        return
    with _one_download:
        _prepare(release, now)


def _prepare(release: Release, now: datetime | None) -> None:
    status = load_status()
    if status.downloaded.get("version") == release.version and _waiting_file(status):
        return
    now = now or timezone.localtime()
    if status.download_failed:
        if now - datetime.fromisoformat(status.download_failed) < CHECK_EVERY:
            return
    if status.downloaded:
        # An older new version: this one replaces it.
        _forget_download(status)
    try:
        path = download(release, _update_folder())
    except UpdateError as error:
        logger.info("Downloaden van %s lukte niet: %s", release.version, error)
        update_status(download_failed=now.isoformat())
        return
    _record_download(release, path, _read_minimum_os(path))


def _record_download(release: Release, path: Path, minimum_os: str) -> None:
    """The checked file for the next start, with the oldest macOS it opens
    on ("" if unknown)."""
    update_status(
        downloaded={
            "version": release.version,
            "path": str(path),
            "sha256": release.sha256,
            "minimum_os": minimum_os,
        },
        download_failed="",
    )


def _waiting_file(status: Status) -> Path | None:
    path = Path(status.downloaded.get("path", ""))
    return path if status.downloaded and path.is_file() else None


def ready_to_install() -> Release | None:
    """The new version that is downloaded and will be installed at the
    next start: what the overview and Updates say "staat klaar" about.
    Not while it needs a newer macOS (needs_macos)."""
    release = available()
    status = load_status()
    if release is None or status.auto_failed == release.version or needs_macos():
        return None
    if status.downloaded.get("version") != release.version or not _waiting_file(status):
        return None
    return release


def being_downloaded() -> Release | None:
    """A newer version found and not downloaded yet: what the overview
    says "wordt gedownload" about. Not after a failed download (no
    internet; tried again a day later) or a failed automatic install: then
    the plain notice."""
    release = available()
    status = load_status()
    if release is None or status.auto_failed == release.version or status.download_failed:
        return None
    if not settings.DESKTOP or needs_macos():
        return None
    return None if ready_to_install() is not None else release


# -- A newer macOS ------------------------------------------------------------


def _read_minimum_os(package: Path) -> str:
    """The minimum from minimum_os, or "" when there is no reader or it
    can't read the package. Then updating goes as before, with a line in
    the log (huismus-intern/besluiten.md, 2026-11-13): a .dmg that can't be
    mounted here can't be installed by desktop/updater.py either, and that
    script then opens the old app again."""
    if hooks.minimum_os is None:
        return ""
    try:
        return hooks.minimum_os(package) or ""
    except Exception:
        logger.exception("Huismus kon niet lezen welke macOS %s nodig heeft", package)
        return ""


def this_macos() -> str:
    """This Mac's macOS version, like "14.6.1"; "" anywhere else."""
    return platform.mac_ver()[0] if sys.platform == "darwin" else ""


def _macos_parts(version: str) -> tuple[int, ...] | None:
    parts = version.split(".")
    if not all(part.isdigit() for part in parts):
        return None
    while len(parts) > 1 and parts[-1] == "0":
        parts.pop()
    return tuple(int(part) for part in parts)


def older_macos(this: str, minimum: str) -> bool:
    """True when this macOS is older than minimum. False when either is
    unknown: then nothing is held back."""
    this_parts, minimum_parts = _macos_parts(this), _macos_parts(minimum)
    if this_parts is None or minimum_parts is None:
        return False
    return this_parts < minimum_parts


# The names macOS shows next to its number, for "macOS 15 (Sequoia)"
# (huismus-intern/besluiten.md, 2026-11-13). Another number gets no name.
MACOS_NAMES = {"15": "Sequoia", "26": "Tahoe"}


def macos_label(version: str) -> str:
    """ "15 (Sequoia)" for "15", or the number alone."""
    name = MACOS_NAMES.get(version)
    return f"{version} ({name})" if name else version


def too_old_for(minimum: str) -> str:
    """minimum as the user reads it ("15", not "15.0") when this Mac's
    macOS is older; "" otherwise."""
    if not older_macos(this_macos(), minimum):
        return ""
    return ".".join(str(part) for part in _macos_parts(minimum))


def needs_macos() -> str:
    """The macOS the downloaded new version needs when this Mac's is
    older ("15"); "" otherwise, also when nothing is downloaded."""
    release = available()
    downloaded = load_status().downloaded
    if release is None or downloaded.get("version") != release.version:
        return ""
    return too_old_for(downloaded.get("minimum_os", ""))


def needs_macos_label() -> str:
    """needs_macos as the overview and Updates show it: "15 (Sequoia)"."""
    needed = needs_macos()
    return macos_label(needed) if needed else ""


def start_hourly_thread() -> threading.Thread:
    """A look for a new version when Huismus starts and then once a day,
    if it's on; in the desktop app also downloaded ahead for the next start
    (prepare()). Started once, next to the backups (huismus.config.background)."""

    def look_if_due() -> None:
        check_if_due()
        prepare()

    return background.repeat(
        look_if_due,
        seconds=60 * 60,
        name="huismus-updates",
        logger=logger,
        failure="Zoeken naar een nieuwe versie mislukt",
    )


def turn_off() -> None:
    """The switch off: no more requests, and a waiting version goes."""
    _forget_download(update_status(enabled=False))


# -- Installing ---------------------------------------------------------------


# One download at a time, with its macOS check: prepare() runs in the
# background (the hourly look, "Nu zoeken") and "Bijwerken" may come while
# it's busy. Two downloads into the same file, or two mounts of it, left a
# .dmg that didn't open (BUGS-BY-HAND.md).
_one_download = threading.Lock()


def download(release: Release, folder: Path) -> Path:
    """Downloads the release's file to folder and checks its SHA-256.
    UpdateError, and no file left, when either fails."""
    if not release.sha256:
        raise UpdateError("no-digest")
    # Only HTTPS, also after GitHub's redirect to its file storage; a fake
    # list (tests, the demo server) may use file:// instead.
    https = release.asset_url.startswith("https://")
    if not https and not _test_list():
        raise UpdateError("not-https")
    target = folder / release.asset_name
    digest = hashlib.sha256()
    size = 0
    try:
        request = urllib.request.Request(release.asset_url, headers={"User-Agent": "Huismus"})
        # Checked above: https://, or a test list outside the packaged app.
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # nosec B310
            if https and not response.geturl().startswith("https://"):
                raise UpdateError("not-https")
            with target.open("wb") as file:
                while chunk := response.read(1 << 16):
                    size += len(chunk)
                    if size > MAX_DOWNLOAD_BYTES:
                        raise UpdateError("download")
                    digest.update(chunk)
                    file.write(chunk)
    except UpdateError:
        target.unlink(missing_ok=True)
        raise
    except OSError as error:
        target.unlink(missing_ok=True)
        raise UpdateError("download") from error
    if digest.hexdigest() != release.sha256.lower():
        target.unlink(missing_ok=True)
        raise UpdateError("digest")
    return target


def _downloaded(release: Release) -> Path | None:
    """The file prepare() downloaded for this release, if it still has the
    right SHA-256."""
    status = load_status()
    path = _waiting_file(status)
    if path is None or status.downloaded.get("version") != release.version:
        return None
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1 << 16):
            digest.update(chunk)
    if digest.hexdigest() != release.sha256.lower():
        path.unlink(missing_ok=True)
        return None
    return path


def release_page(version: str) -> str:
    """Where a version can be downloaded by hand (the previous one, after
    a failed update)."""
    return f"https://github.com/codebyarne/huismus/releases/tag/v{version}"


def install(release: Release) -> None:
    """ "Bijwerken": download and check, back up, then hand over to the
    desktop shell, which closes the app, replaces it and starts the new
    version. UpdateError when something stops it; until the hand-over
    nothing has changed."""
    from . import auto_backups

    if hooks.installer is None:
        raise UpdateError("no-installer")
    if hooks.precheck is not None:
        hooks.precheck()
    # After a download prepare() is busy with: that one, not a second
    # into the same file (BUGS-BY-HAND.md).
    with _one_download:
        waiting_file = _downloaded(release)
        package = waiting_file or download(release, _update_folder())
        # Read again, also for a file downloaded ahead: the last check before
        # anything changes. Recorded first, so Updates can say which macOS it
        # needs and the file is used once macOS is updated.
        minimum = _read_minimum_os(package)
        _record_download(release, package, minimum)
    if too_old_for(minimum):
        raise NeedsNewerMacOS
    try:
        backup = auto_backups.safety_backup()
    except auto_backups.SafetyBackupError as error:
        if waiting_file is None:
            package.unlink(missing_ok=True)
        raise UpdateError("backup") from error
    update_status(
        pending={
            "from_version": current_version(),
            "to_version": release.version,
            "backup": str(backup),
        }
    )
    try:
        hooks.installer(package, release.sha256)
    except Exception as error:
        # Nothing replaced: no update to look for at the next start.
        update_status(pending={})
        package.unlink(missing_ok=True)
        if isinstance(error, UpdateError):
            raise
        logger.exception("De installer kon niet beginnen")
        raise UpdateError("install") from error


def install_at_start() -> bool:
    """At the start of the app, before the window shows Huismus
    (desktop/app.py): installs the version that waits, if any. True when
    the shell took over and closes. A version that fails here isn't tried
    again at the next start; the overview says once that it didn't work.
    A failed backup is the exception: nothing was tried, so the next start
    tries again, and the overview's backup warning says what's wrong with
    the folder (huismus-intern/besluiten.md, 2026-11-04)."""
    release = ready_to_install()
    if release is None or hooks.installer is None or by_store():
        return False
    try:
        install(release)
    except NeedsNewerMacOS:
        # Not tried: Updates says so, and it's installed once macOS is
        # updated. ready_to_install() already leaves it out; this is a macOS updated
        # backwards or a minimum read only now.
        return False
    except UpdateError as error:
        logger.warning("Automatisch bijwerken naar %s lukte niet: %s", release.version, error)
        if str(error) == "backup":
            return False
        update_status(auto_failed=release.version, not_installed=release.version)
        return False
    return True


# -- The Microsoft Store version ------------------------------------------------


def start_from_store() -> None:
    """Before the migrations at every start of the Store version
    (desktop/server.py).

    Someone who moved from the installer may still have its update status:
    a downloaded installer, a version found or one that failed. None of it
    applies here, so it goes. Then the backup before the migrations, as at
    every start of the desktop app (backup_before_migrations): the Store
    replaced the app while Huismus was closed."""
    status = load_status()
    _forget_download(status)
    update_status(available={}, pending={}, not_installed="", auto_failed="", download_failed="")
    backup_before_migrations()


def backup_before_migrations() -> None:
    """Before the migrations at every start of the desktop app
    (desktop/server.py).

    A new version can come from outside Huismus: a downloaded installer or
    .dmg, a package manager, the Store (issue #315). When it brings
    migrations an existing administration lacks, the backup that install()
    makes before an update is made here, as on Docker (manage.py
    migrate_with_backup). Recorded as pending, so failing migrations get the
    screen that offers this backup back (desktop/app.py), and the first
    start that works clears it. Pending names this version when a backup of
    the state before it exists already: install() made one, or an earlier
    start of this version whose migrations failed. That one stays the way
    back, not a backup of a half-migrated database. SafetyBackupError when
    the backup can't be made: then nothing is migrated."""
    from . import auto_backups
    from .backup import sample_data_in_use
    from .management.commands.migrate_with_backup import has_administration, pending_migrations

    status = load_status()
    if status.pending.get("to_version") == current_version():
        return
    if not (pending_migrations() and has_administration() and not sample_data_in_use()):
        return
    logger.info("Nieuwe versie (%s): eerst een back-up", current_version())
    backup = auto_backups.safety_backup()
    update_status(
        pending={
            "from_version": status.seen_version,
            "to_version": current_version(),
            "backup": str(backup),
        }
    )
