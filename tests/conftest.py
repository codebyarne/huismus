# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
import faulthandler
import os
import signal
import sys
import tempfile
from pathlib import Path

import pytest
from django.core.cache import cache
from django.core.management import call_command


def pytest_configure(config):
    """A worker of pytest-xdist that dies takes its traceback with it: CI
    only says "node down: Not properly terminated". Each worker writes to a
    file of its own what it knows about how it ended, and the main process
    prints the ones that aren't empty at the end of the run."""
    if os.environ.get("PYTEST_XDIST_WORKER") is None:
        # The main process, before it starts the workers: they inherit it.
        os.environ["HUISMUS_CRASH_DIR"] = tempfile.mkdtemp(prefix="huismus-crash-")


def pytest_sessionstart(session):
    """In a worker, after pytest's own faulthandler plugin (which points it
    at stderr, lost when the worker dies): a crash in C code (faulthandler),
    a SIGTERM (its traceback, then the signal goes on as before) and anything
    that stops or starts a process (an audit hook) go to the worker's file."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker is None or "HUISMUS_CRASH_DIR" not in os.environ:
        return
    report = open(Path(os.environ["HUISMUS_CRASH_DIR"]) / f"{worker}.log", "w")  # noqa: SIM115
    session.config._huismus_crash_report = report
    faulthandler.enable(file=report, all_threads=True)
    faulthandler.register(signal.SIGTERM, file=report, all_threads=True, chain=True)

    def audit(event, args):
        if event in ("os.kill", "os.killpg", "os.system", "os.exec", "os.posix_spawn"):
            report.write(f"{event} {args!r}\n")
            report.flush()

    sys.addaudithook(audit)


def pytest_terminal_summary(terminalreporter):
    if os.environ.get("PYTEST_XDIST_WORKER") or "HUISMUS_CRASH_DIR" not in os.environ:
        return
    for report in sorted(Path(os.environ["HUISMUS_CRASH_DIR"]).glob("*.log")):
        text = report.read_text(errors="replace").strip()
        if report.name.endswith(".lines.log"):
            # A test that traces its lines (test_desktop_app.py) removes the
            # file when it ends; one that's left is from a stopped worker.
            text = "\n".join(text.splitlines()[-40:])
        if text:
            terminalreporter.section(f"crash in {report.stem}")
            terminalreporter.write_line(text)


@pytest.fixture(autouse=True)
def _empty_cache():
    """The cache lives as long as the test process, so without this one
    test's failed logins (core.login_throttle) would lock out the next."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(scope="session", autouse=True)
def _compiled_translations():
    """The compiled catalogs (.mo files are generated, not in git), before
    the first test: Django caches a language's catalog the first time it is
    activated, so compiling later — only once a browser test needs English —
    left a fresh checkout (CI) with the empty catalog cached."""
    call_command("compilemessages", "--ignore=.venv", verbosity=0)


@pytest.fixture(autouse=True)
def _default_language():
    """Every test starts in the default language. Django keeps the active
    language per thread, and a request in English (cookie, Accept-Language)
    leaves it active for whatever test that worker runs next."""
    from django.utils import translation

    translation.deactivate()
    yield
    translation.deactivate()


@pytest.fixture(autouse=True)
def _no_smtp_password():
    """The mail password is a file in DATA_DIR (business.smtp), which every
    test of one worker shares; without this one test's password would let
    the next one mail."""
    from huismus.business import smtp

    smtp.set_password("")
    yield
    smtp.set_password("")


@pytest.fixture(autouse=True)
def _no_assistant_key():
    """The AI connection's key is a file in DATA_DIR too (assistants.key)."""
    from huismus.assistants import key

    key.remove()
    yield
    key.remove()


@pytest.fixture(autouse=True)
def _empty_home(tmp_path_factory, monkeypatch):
    """An empty home folder instead of the real one. The desktop app looks
    there for iCloud Drive, OneDrive and the like (core.auto_backups); on a
    Mac with iCloud Drive the browser tests otherwise chose it, wrote their
    backups into it and restored the newest one found there."""
    monkeypatch.setenv("HOME", str(tmp_path_factory.mktemp("home")))


@pytest.fixture(autouse=True)
def _no_cloud_link():
    """The link to a cloud service and the recovery code are files in
    DATA_DIR too (core.cloud_backups): no test may upload for the next."""
    from django.conf import settings

    from huismus.core import cloud_backups

    def forget():
        for name in (cloud_backups.CONFIG_FILE_NAME, cloud_backups.CODE_FILE_NAME):
            (Path(settings.DATA_DIR) / name).unlink(missing_ok=True)

    forget()
    yield
    forget()


@pytest.fixture(autouse=True)
def _main_device_without_copy():
    """Which device this is and how its copy goes are files in DATA_DIR too
    (devices.identity, devices.state): every test starts as a main device
    with Apparaten off."""
    from django.conf import settings

    def forget():
        data = Path(settings.DATA_DIR)
        for name in ("this-device.json", "devices.json", "devices-seen.json"):
            (data / name).unlink(missing_ok=True)

    forget()
    yield
    forget()


@pytest.fixture(autouse=True)
def _no_uploaded_files():
    """Receipts and other attachments are files in DATA_DIR too
    (core.models.attachment_upload_to), and the database that names them is
    emptied after every test. A file left behind made the next test with
    the same receipt store its own under another name
    ("bouwmarkt_8zJBnCA.png"): seen with two browser engines in one run."""
    import shutil

    from django.conf import settings

    yield
    shutil.rmtree(Path(settings.DATA_DIR) / "attachments", ignore_errors=True)
    # Bank statements read in are kept there as well (bank.reading).
    shutil.rmtree(Path(settings.DATA_DIR) / "bankafschriften", ignore_errors=True)


@pytest.fixture(autouse=True)
def _no_receipts_folder():
    """Which receipts folder Huismus looks in is a file in DATA_DIR too
    (expenses.inbox)."""
    from django.conf import settings

    status = Path(settings.DATA_DIR) / "receipts-folder.json"
    status.unlink(missing_ok=True)
    yield
    status.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def _no_ai_service():
    """The AI service that reads receipts, with its key, is a file in
    DATA_DIR too (expenses.ai_service): no test may read for the next."""
    from django.conf import settings

    from huismus.expenses import ai_service

    def forget():
        for path in Path(settings.DATA_DIR).glob(ai_service.FILE_PREFIX + "*"):
            path.unlink(missing_ok=True)

    forget()
    yield
    forget()


@pytest.fixture
def ai_fake():
    """A stand-in AI service on this computer (tests/ai_fakes.py)."""
    from tests.ai_fakes import FakeAIService

    fake = FakeAIService()
    yield fake
    fake.close()


@pytest.fixture
def newest_migrations_after(transactional_db):
    """For a test that migrates the test database back and forth: afterwards,
    pass or fail, the database is at the newest migrations again. Without it
    the next test on the same worker can miss a column added later (a
    migration test that stopped at expenses 0002 hid needs_review, 0003)."""
    yield
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
