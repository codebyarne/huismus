# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The copy going round (issue #74, step 4; plan "Tijdlijn").

One thread, every minute, on the desktop app (while it is open) and on
Docker (always):

- On the main device: has the administration changed since the last copy?
  Then a new one (devices.copy). So at most one a minute, and on opening
  the app catches up by itself. A copy of another installation that is
  newer than ours means the administration moved: this device stops
  writing and issuing (design H13). The round also adds a device that
  claimed a link code, and reads when each viewer was last seen.
- On a viewer: is there a newer copy? Then fetch it and put it in place
  (devices.apply). A copy from a newer Huismus waits for an update (K07);
  one that says this device was unlinked stops it (K08). Unreachable:
  offline, keep the copy there is (K06).

Off (no place chosen): nothing at all, no requests. The sample data never
leaves this computer, as with the backups. Each round passes the gate of a
restore (core.maintenance) on the main device; a viewer closes it itself to
put a copy in place.
"""

import contextlib
import contextvars
import hashlib
import json
import logging
import shutil
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.db import connections
from django.utils import timezone

from huismus.core import cloud_backups, maintenance
from huismus.core.backup import administration_files, sample_data_in_use
from huismus.core.private_files import write_owner_only

from . import apply, copy, copy_pdfs, drafts, identity, intake, outbox, pairing
from . import state as device_state
from .models import MAIN_LETTER, Device
from .store import CloudError, store_for

SECONDS = 60
# The overview says it after a day without a copy that worked (design H12).
WARN_AFTER = timedelta(hours=24)
# A viewer says it was seen every round, so at opening and then each
# minute (design H07, "Laatst gezien"); not twice within one round.
SEEN_EVERY = timedelta(seconds=SECONDS - 10)

_round_lock = threading.Lock()
logger = logging.getLogger("huismus.devices")


def is_main_device() -> bool:
    return not identity.is_viewer()


def busy() -> bool:
    """A round is writing or fetching a copy now (design H09)."""
    return _round_lock.locked()


def _now() -> datetime:
    return timezone.now()


def _failed(reason: str, error: Exception) -> None:
    logger.warning("Kopie voor je apparaten mislukt: %s", error)
    device_state.update(last_failure=_now().isoformat(), failure_reason=reason)


# -- The main device ---------------------------------------------------------


def fingerprint() -> str:
    """What changes when the administration does: the database file and its
    write-ahead log, and every file next to it. Cheap: sizes and times only.
    A change here makes a snapshot, which is compared by content."""
    database = Path(connections["default"].settings_dict["NAME"])
    parts = []
    for path in (database, Path(f"{database}-wal")):
        try:
            info = path.stat()
            parts.append(f"{path.name}:{info.st_size}:{info.st_mtime_ns}")
        except OSError:
            parts.append(f"{path.name}:-")
    for name, path in sorted((administration_files() | copy_pdfs.files()).items()):
        try:
            info = path.stat()
        except OSError:
            continue
        parts.append(f"{name}:{info.st_size}:{info.st_mtime_ns}")
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def main_name() -> str:
    from .series import main_device_name

    return main_device_name()


def default_main_name() -> str:
    """Design: the computer's name in the desktop app, "Huismus thuis" in
    Docker (a container's own name is a number)."""
    from django.utils.translation import gettext as _

    if settings.DESKTOP:
        import socket

        name = socket.gethostname().removesuffix(".local").strip()
        if name:
            return name[:100]
    return _("Huismus thuis")


def turn_on(place: str, folder: str = "") -> None:
    """The main device starts writing copies to place: its key and id are
    made once and kept when the place changes later. The main device gets
    its row with its name, for "je hoofdapparaat, Huismus thuis"."""
    device_state.installation()
    state = device_state.load()
    device_state.update(
        place=place,
        folder=folder,
        identity=state.identity or copy.new_identity(),
        first_done=False,
        fingerprint="",
        db_sha256="",
        files={},
        progress=[],
        last_failure="",
        failure_reason="",
        moved={},
        copy_at="",
    )
    Device.objects.get_or_create(letter=MAIN_LETTER, defaults={"name": default_main_name()})


# Why a round couldn't start: the cloud link of Back-ups is gone, or there
# is no recovery code here. Not "offline": the user has to link again.
NOT_LINKED = "not_linked"


def main_round(*, force: bool = False, wait: bool = False) -> bool:
    """One round on the main device. True when a copy was written. wait:
    for the round that is running now to finish first (Uitzetten)."""
    state = device_state.load()
    if not state.is_on or not is_main_device() or sample_data_in_use() or state.moved:
        return False
    recovery_code = cloud_backups.code()
    store = store_for(state.place, state.folder)
    if store is None or not recovery_code:
        _failed(NOT_LINKED, Exception("geen koppeling of herstelcode"))
        return False
    if not _round_lock.acquire(blocking=wait):
        return False
    try:
        with maintenance.gate.request() as open_:
            if not open_:
                return False
            return _main_round(store, state, recovery_code, force=force)
    except CloudError as error:
        _failed(error.reason, error)
        return False
    except (OSError, copy.CopyError) as error:
        _failed(cloud_backups.OTHER, error)
        return False
    finally:
        _round_lock.release()


def _main_round(store, state, recovery_code: str, *, force: bool) -> bool:
    highest = copy.highest_number(store)
    if highest > state.seq and _moved(store, state, recovery_code):
        return False
    _devices_news(store, state)
    # What the viewers added on the road, before the copy: the copy then
    # tells them it was taken over (step 5).
    intake.take_in_store(store, state.identity)
    # For a viewer that makes no PDFs (step 6b), before the fingerprint: a
    # new PDF makes a new copy.
    copy_pdfs.make_missing()
    now_print = fingerprint()
    if state.first_done and not force and now_print == state.fingerprint:
        return False
    seq = max(highest, state.seq) + 1

    def progress(done, total):
        if not state.first_done:
            device_state.update(progress=[done, total])

    unlinked = list(
        Device.objects.exclude(letter=MAIN_LETTER)
        .exclude(unlinked_at=None)
        .values_list("letter", flat=True)
    )
    # Our last copy gone from the store (removed by hand): write it again.
    complete = state.seq in copy.copies(store) if state.seq else False
    try:
        written = copy.write(
            store,
            seq=seq,
            recovery_code=recovery_code,
            identity=state.identity,
            installation=state.installation,
            main_name=main_name(),
            unlinked=unlinked,
            progress=progress,
            previous_db_sha256=state.db_sha256 if complete else "",
            previous_files=state.files if complete else None,
        )
    except copy.Taken:
        # Another device wrote this number at the same moment: not a
        # failure of ours. The next round reads whose it is (_moved).
        logger.info("Kopie %s bestond al; de volgende ronde kijkt van wie", seq)
        return False
    now = _now().isoformat()
    if written is None:
        device_state.update(fingerprint=now_print, last_success=now, first_done=True, progress=[])
        return False
    device_state.update(
        seq=seq,
        copy_at=written.manifest.written_at,
        db_sha256=written.db_sha256,
        files=written.manifest.files,
        fingerprint=now_print,
        last_success=now,
        first_done=True,
        progress=[],
    )
    try:
        copy.prune(store, recovery_code)
    except (CloudError, copy.CopyError) as error:
        # The copy is there; an old one more is no reason for red.
        logger.warning("Oude kopieën opruimen mislukt: %s", error)
    return True


def _moved(store, state, recovery_code: str) -> bool:
    """Whether the administration moved to another device (product-owner
    agent 2026-12-01, "nooit twee hoofdapparaten"). Only asked when the
    store holds a number above this device's last copy. Per case:

    | newest copy in the store         | this device       | result              |
    |----------------------------------|-------------------|---------------------|
    | none                             | any               | goes on             |
    | this installation's              | any               | goes on             |
    | another installation's           | never wrote here  | goes on after it    |
    | another installation's           | wrote here before | stops: moved (H13)  |

    The third row is a restored backup on a new computer that turned
    Apparaten on: it takes over, and the old one hits the fourth row.

    Two main devices writing at the same moment: both take the next number;
    the store refuses the second (Taken, store.put without replace), and its
    next round finds the other's copy newer than its own and stops.
    tests/devices/test_sync.py has a test per row."""
    found = copy.copies(store)
    if not found or found[-1] <= state.seq:
        return False
    manifest = copy.read_manifest(store, found[-1], recovery_code)
    if manifest.installation == state.installation:
        return False
    if not state.seq:
        # Never wrote here yet: what is there is from before, ours goes on
        # after it.
        device_state.update(seq=found[-1])
        return False
    device_state.update(moved={"installation": manifest.installation, "at": manifest.written_at})
    logger.warning("Een ander apparaat schrijft nu de kopie: Huismus stopt hier")
    return True


def _devices_news(store, state) -> None:
    """A device that claimed the code, and when each viewer was last seen or
    unlinked itself."""
    pairing.settle_claim(store)
    seen = dict(state_seen())
    without_pdf = set()
    for device in Device.objects.exclude(letter=MAIN_LETTER).filter(unlinked_at=None):
        at = pairing.seen_at(store, device.letter, state.identity)
        if at:
            seen[device.letter] = at.isoformat()
        if pairing.makes_no_pdf(store, device.letter, state.identity):
            without_pdf.add(device.letter)
        if pairing.left(store, device.letter, state.identity):
            device.unlinked_at = _now()
            device.save(update_fields=["unlinked_at", "updated_at"])
    _save_seen(seen)
    copy_pdfs.remember_viewers(without_pdf)


# "Laatst gezien" per viewer, on the main device: a small file of its own,
# not the database, which goes to the devices as the copy.
SEEN_FILE_NAME = "devices-seen.json"


def state_seen() -> dict:
    try:
        data = json.loads((Path(settings.DATA_DIR) / SEEN_FILE_NAME).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_seen(seen: dict) -> None:
    write_owner_only(Path(settings.DATA_DIR) / SEEN_FILE_NAME, json.dumps(seen))


def _moment(value) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def last_seen(letter: str) -> datetime | None:
    return _moment(state_seen().get(letter))


class TurnOffError(Exception):
    """Uitzetten didn't happen: the last copy that tells the viewers could
    not be written. The message is for the page."""


def turn_off() -> None:
    """Uitzetten (design H16, H17): every viewer is unlinked, one last copy
    tells them, and then this device stops: no copy, no requests. When that
    last copy can't be written, nothing changes and TurnOffError says why;
    only without a link to the store at all (unlinked at Back-ups) does it
    turn off anyway, as no viewer can be reached then."""
    state = device_state.load()
    store = store_for(state.place, state.folder)
    if store is not None and not state.moved:
        linked = list(
            Device.objects.exclude(letter=MAIN_LETTER)
            .filter(unlinked_at=None)
            .values_list("letter", flat=True)
        )
        Device.objects.filter(letter__in=linked).update(unlinked_at=_now())
        try:
            pairing.cancel(store)
            main_round(force=True, wait=True)
            # Written, or nothing to write: either way the store has it.
            done = not device_state.load().failed
        except CloudError as error:
            _failed(error.reason, error)
            done = False
        if not done:
            Device.objects.filter(letter__in=linked).update(unlinked_at=None)
            raise TurnOffError(failure_sentence(device_state.load()))
    else:
        Device.objects.exclude(letter=MAIN_LETTER).filter(unlinked_at=None).update(
            unlinked_at=_now()
        )
    device_state.update(place="", folder="", pending={}, progress=[], first_done=False)


def warning(now: datetime | None = None) -> dict | None:
    """The overview (design H12): a day without a copy that worked."""
    state = device_state.load()
    if not state.is_on or not is_main_device() or state.moved or not state.failed:
        return None
    since = state.last_success_at
    now = now or _now()
    if since is not None and now - since < WARN_AFTER:
        return None
    if since is None and state.last_failure_at and now - state.last_failure_at < WARN_AFTER:
        # Never worked yet: Apparaten says so already for the first day.
        return None
    return {"sentence": failure_sentence(state)}


def failure_sentence(state) -> str:
    """The sentences of Back-ups (design H10, H11)."""
    if state.place == "folder":
        if state.failure_reason == cloud_backups.FULL:
            return _t("De map %(folder)s is vol.") % {"folder": state.folder}
        return _t("De map %(folder)s is niet bereikbaar.") % {"folder": state.folder}
    config = cloud_backups.load()
    if config.service != state.place or state.failure_reason == NOT_LINKED:
        return _t("Koppel %(service)s opnieuw bij Back-ups.") % {
            "service": {"dropbox": "Dropbox", "webdav": "WebDAV"}.get(state.place, "")
        }
    probe = cloud_backups.Config(
        service=state.place, failure_reason=state.failure_reason, last_failure="x"
    )
    return cloud_backups.failure_sentence(probe)


def _t(text):
    from django.utils.translation import gettext

    return gettext(text)


_issuing_on_the_road = contextvars.ContextVar("issuing_on_the_road", default=False)


def viewer_may_issue() -> bool:
    """A viewer gives a number only while it issues or sends a draft of its
    own on the road (issue #74, step 5c; devices.road_documents): never
    through issue() alone, a command or the AI connection. The tests of the
    series per device (step 3) issue as a viewer through this."""
    return _issuing_on_the_road.get()


@contextlib.contextmanager
def issuing_on_the_road():
    token = _issuing_on_the_road.set(True)
    try:
        yield
    finally:
        _issuing_on_the_road.reset(token)


def stopped() -> bool:
    """Design H13: the administration is on another device now. Raises
    DeviceStateError when devices.json can't be read."""
    return bool(device_state.load().moved) and is_main_device()


# -- A viewer ------------------------------------------------------------------


def viewer_round(*, progress=None) -> bool:
    """One round on a viewer. True when a newer copy was put in place."""
    state = device_state.load()
    if not state.is_on or not identity.is_viewer():
        return False
    store = store_for(state.place, state.folder)
    recovery_code = cloud_backups.code()
    if store is None or not recovery_code:
        # The link of Back-ups is gone here: link it again (K10), not offline.
        _failed(NOT_LINKED, Exception("geen koppeling of herstelcode"))
        return False
    if not _round_lock.acquire(blocking=False):
        return False
    try:
        return _viewer_round(store, state, recovery_code, progress)
    except CloudError as error:
        if error.reason == cloud_backups.UNREACHABLE:
            device_state.update(offline=True)
        else:
            _failed(error.reason, error)
        return False
    except (copy.CopyError, apply.ApplyError, maintenance.Busy, OSError) as error:
        _failed(cloud_backups.OTHER, error)
        return False
    finally:
        _round_lock.release()
        device_state.update(progress=[])


def _viewer_round(store, state, recovery_code: str, progress) -> bool:
    letter = identity.this_device_letter()
    if state.identity:
        # What was added here goes first; also once unlinked (design K08):
        # the main device still takes it over.
        outbox.upload(store, state.identity, letter)
    if state.unlinked:
        device_state.update(offline=False)
        return False
    found = copy.copies(store)
    device_state.update(offline=False)
    if not state.first_done and state.identity and pairing.refused(store, letter, state.identity):
        # The main device refused the claim (an old or late code): K03.
        device_state.update(refused=True)
        return False
    newest = found[-1] if found else 0
    if newest <= state.seq:
        _say_seen(store, state, letter)
        return False
    manifest = copy.read_manifest(store, newest, recovery_code)
    if letter in manifest.unlinked:
        device_state.update(unlinked=True)
        return False
    if unknown_migrations(manifest.migrations):
        device_state.update(newer_version=True)
        return False

    def report(done, total):
        device_state.update(progress=[done, total])
        if progress:
            progress(done, total)

    scratch = apply.scratch_dir()
    try:
        fetched = copy.fetch(store, manifest, scratch, copy.local_files(), report)
        # The drafts made here kept, and what was added here and isn't in
        # this copy yet put back, behind the same gate as the copy.
        apply.put_in_place(fetched, before=drafts.keep_drafts, then=outbox.after_copy)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    device_state.update(
        seq=manifest.seq,
        copy_at=manifest.written_at,
        main_name=manifest.main_name,
        newer_version=False,
        first_done=True,
        last_success=_now().isoformat(),
        last_failure="",
        failure_reason="",
        identity=manifest.identity,
    )
    _say_seen(store, device_state.load(), letter, force=True)
    return True


def _say_seen(store, state, letter: str, *, force: bool = False) -> None:
    """At most every SEEN_EVERY; when it last did is in devices.json."""
    last = _moment(state.seen_said)
    if not force and last is not None and _now() - last < SEEN_EVERY:
        return
    if not state.identity:
        return
    pairing.say_seen(store, letter, state.identity)
    device_state.update(seen_said=_now().isoformat())


def unknown_migrations(migrations: dict) -> bool:
    """The copy was written by a newer Huismus: it has a migration this one
    doesn't know (design K07)."""
    from django.db.migrations.loader import MigrationLoader

    known = MigrationLoader(None, ignore_no_migrations=True).disk_migrations
    return any((app, name) not in known for app, name in migrations.items())


# -- The thread ----------------------------------------------------------------


def round_() -> None:
    try:
        if is_main_device():
            main_round()
        else:
            viewer_round()
    except device_state.DeviceStateError:
        # Logged by devices.state; nothing goes round until it is readable.
        pass


def run_in_background(work) -> None:
    """work in its own thread; tests replace this to run it at once."""

    def run():
        try:
            work()
        except Exception:
            logger.exception("Kopie voor je apparaten mislukt")
        finally:
            connections.close_all()

    threading.Thread(target=run, name="huismus-devices-now", daemon=True).start()


def start_thread() -> threading.Thread:
    """Started by the desktop app and gunicorn's one worker, next to the
    backups (gunicorn.conf.py, desktop/app.py)."""

    def run():
        while True:
            try:
                round_()
            except Exception:
                logger.exception("Kopie voor je apparaten mislukt")
            finally:
                connections.close_all()
            time.sleep(SECONDS)

    thread = threading.Thread(target=run, name="huismus-devices", daemon=True)
    thread.start()
    return thread
