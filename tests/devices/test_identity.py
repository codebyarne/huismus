# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which device this installation is (issue #74): a file in DATA_DIR, not
the database, which later goes to the other devices as a copy."""

import pytest

from huismus.core.backup import create_backup
from huismus.devices.identity import (
    FILE_NAME,
    DeviceIdentityError,
    set_this_device_letter,
    this_device_letter,
    this_series,
)
from huismus.devices.models import Device, DeviceRowKept

pytestmark = pytest.mark.django_db


@pytest.fixture
def data_dir(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    return tmp_path


def test_without_the_file_this_is_the_main_device(data_dir):
    assert this_device_letter() == "A"
    assert this_series() == ""


def test_a_linked_device_reads_its_letter(data_dir):
    set_this_device_letter("B")
    assert this_device_letter() == "B"
    assert this_series() == "B"


@pytest.mark.parametrize("text", ["", "{}", '{"letter": "b"}', '{"letter": "BB"}', "[1]"])
def test_an_unreadable_file_is_never_taken_for_the_main_device(data_dir, text):
    # A linked device numbering as the main device would give numbers the
    # main device gives too (invariant 3).
    (data_dir / FILE_NAME).write_text(text)
    with pytest.raises(DeviceIdentityError):
        this_device_letter()


def test_a_backup_leaves_the_file_out(data_dir, tmp_path):
    import tarfile

    set_this_device_letter("B")
    archive = create_backup(tmp_path / "out")
    with tarfile.open(archive) as tar:
        assert FILE_NAME not in tar.getnames()


def test_a_device_row_is_never_deleted():
    device = Device.objects.create(letter="B", name="iPad")
    with pytest.raises(DeviceRowKept):
        device.delete()
    assert Device.objects.filter(letter="B").exists()


def test_the_main_device_has_no_series():
    assert Device(letter="A", name="Huismus thuis").series == ""
    assert Device(letter="C", name="iPhone").series == "C"
