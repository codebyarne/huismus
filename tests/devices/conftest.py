# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fixtures for the copy of issue #74 (huismus/devices/)."""

import hashlib

import pytest

from huismus.core import cloud_backups
from tests.cloud_fakes import ADDRESS, PASSWORD, USERNAME, FakeDropbox, FakeWebDAV

RECOVERY_CODE = "K7QM8XWR3HTPV9CN4FJD2BYE"
OTHER_CODE = "ABCDEFGHJKMNPQRSTUVWXYZ2"


@pytest.fixture
def data_dir(settings, tmp_path):
    data = tmp_path / "Huismus"
    data.mkdir()
    settings.DATA_DIR = data
    return data


@pytest.fixture
def quick_code(monkeypatch, request):
    """The recovery code's scrypt takes a second or two by design; most
    tests here are about something else. A stand-in that still refuses
    another code. test_copy.py tests the real age encryption."""

    def encrypt(data, code):
        return b"TEST-AGE " + hashlib.sha256(code.encode()).digest()[:8] + data

    def decrypt(data, code):
        tag = b"TEST-AGE " + hashlib.sha256(code.encode()).digest()[:8]
        if not data.startswith(tag):
            raise cloud_backups.CodeError("andere code")
        return data[len(tag) :]

    monkeypatch.setattr(cloud_backups, "encrypt", encrypt)
    monkeypatch.setattr(cloud_backups, "decrypt", decrypt)


@pytest.fixture
def dav(monkeypatch):
    fake = FakeWebDAV()
    fake.install(monkeypatch)
    yield fake
    fake.close()


@pytest.fixture
def dropbox(monkeypatch):
    fake = FakeDropbox()
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def with_code(data_dir):
    cloud_backups.use_code(RECOVERY_CODE)
    return RECOVERY_CODE


@pytest.fixture
def linked_dav(data_dir, dav):
    cloud_backups.link_webdav(ADDRESS, USERNAME, PASSWORD)
    return dav


@pytest.fixture
def linked_dropbox(data_dir, dropbox):
    cloud_backups.link_dropbox("refresh-1")
    return dropbox
