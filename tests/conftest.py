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
    prints the ones that aren't empty at the end of the run. A library in C
    that ends the process itself writes nothing: that was saxonche
    (tests/documents/ubl_validator.py)."""
    config.addinivalue_line(
        "markers",
        "worker_data_dir: the test works on the database file itself (a backup, "
        "restoring one, the sample data), so it keeps the worker's DATA_DIR, "
        "where that file is, instead of an empty one of its own",
    )
    if os.environ.get("PYTEST_XDIST_WORKER") is None:
        # The main process, before it starts the workers: they inherit it.
        os.environ["HUISMUS_CRASH_DIR"] = tempfile.mkdtemp(prefix="huismus-crash-")


def pytest_collection_modifyitems(config, items):
    """On CI, one runner's part of the tests (tests/shards.py)."""
    value = os.environ.get("HUISMUS_SHARD")
    if not value:
        return
    from tests.shards import in_shard, parse

    shard, shards = parse(value)
    keep = [item for item in items if in_shard(item.nodeid, shard, shards)]
    config.hook.pytest_deselected(items=[item for item in items if item not in keep])
    items[:] = keep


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
def _own_data_dir(request, settings, tmp_path_factory):
    """Every test its own empty DATA_DIR, which is MEDIA_ROOT too: the mail
    password, the AI keys, a cloud link, the status files, uploaded
    receipts and kept bank statements of one test never reach the next,
    nor any file Huismus starts to keep there later. The test database
    stays in the worker's folder (config.settings_test); its rows are
    emptied after every test as usual; a test that works on that file
    itself is marked worker_data_dir and keeps the worker's folder."""
    if request.node.get_closest_marker("worker_data_dir"):
        return Path(settings.DATA_DIR)
    folder = tmp_path_factory.mktemp("data")
    settings.DATA_DIR = folder
    settings.MEDIA_ROOT = folder
    return folder


@pytest.fixture(autouse=True)
def _empty_home(tmp_path_factory, monkeypatch):
    """An empty home folder instead of the real one. The desktop app looks
    there for iCloud Drive, OneDrive and the like (core.auto_backups); on a
    Mac with iCloud Drive the browser tests otherwise chose it, wrote their
    backups into it and restored the newest one found there."""
    monkeypatch.setenv("HOME", str(tmp_path_factory.mktemp("home")))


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
