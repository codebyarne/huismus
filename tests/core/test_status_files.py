# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The JSON status files of the background jobs (huismus/core/status_files.py)."""

import threading
from dataclasses import dataclass

from huismus.core import status_files


@dataclass
class _Status(status_files.Attempts):
    folder: str = ""
    count: int = 0


def test_no_file_yet_gives_the_defaults(tmp_path):
    assert status_files.read(tmp_path / "status.json", _Status) == _Status()


def test_a_damaged_file_gives_what_the_caller_chose(tmp_path):
    path = tmp_path / "status.json"
    path.write_text("{not json", encoding="utf-8")
    assert status_files.read(path, _Status) == _Status()
    assert status_files.read(path, _Status, damaged=_Status(count=-1)) == _Status(count=-1)

    # Valid JSON, but not an object.
    path.write_text("[1, 2]", encoding="utf-8")
    assert status_files.read(path, _Status, damaged=_Status(count=-1)) == _Status(count=-1)


def test_keys_of_another_version_are_left_out_and_missing_ones_get_defaults(tmp_path):
    path = tmp_path / "status.json"
    path.write_text('{"folder": "/bonnen", "from_the_future": 1}', encoding="utf-8")
    assert status_files.read(path, _Status) == _Status(folder="/bonnen")


def test_update_writes_the_change_and_leaves_no_temporary_file(tmp_path):
    path = tmp_path / "status.json"

    def load():
        return status_files.read(path, _Status)

    status = status_files.update(threading.Lock(), load, path, {"count": 3})

    assert status.count == 3
    assert load() == _Status(count=3)
    assert [p.name for p in tmp_path.iterdir()] == ["status.json"]


def test_failed_compares_moments_not_text():
    # The success at 10:00 UTC, written in another time zone; the failure
    # half an hour later. As text the failure sorts first.
    status = _Status(
        last_success="2026-11-30T11:00:00+01:00",
        last_failure="2026-11-30T10:30:00+00:00",
    )
    assert status.failed
    assert _Status(last_failure="2026-11-30T10:00:00+00:00").failed
    assert not _Status().failed
