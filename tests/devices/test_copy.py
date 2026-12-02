# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The copy for the other devices (issue #74, step 4; huismus/devices/copy.py):
written by the main device, read by a viewer, never changed in the store."""

import gzip
import json
import sqlite3
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model

from huismus.business import smtp
from huismus.contacts.models import Contact
from huismus.core import cloud_backups
from huismus.devices import copy
from huismus.devices.store import CloudStore, FolderStore, Missing, Taken
from tests.devices.conftest import OTHER_CODE, RECOVERY_CODE

pytestmark = pytest.mark.django_db

IDENTITY = copy.new_identity()


def _write(store, seq=1, **extra):
    arguments = {
        "seq": seq,
        "recovery_code": RECOVERY_CODE,
        "identity": IDENTITY,
        "installation": "laptop",
        "main_name": "Huismus thuis",
        "unlinked": [],
    }
    arguments.update(extra)
    return copy.write(store, **arguments)


@pytest.fixture
def receipt(data_dir):
    path = data_dir / "attachments" / "2026" / "11" / "bon.jpg"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xff\xd8 een bonnetje " + bytes(range(256)) * 300)
    return path


@pytest.fixture
def store(tmp_path):
    (tmp_path / "Dropbox").mkdir()
    return FolderStore(tmp_path / "Dropbox" / "Apparaten")


# -- Writing and reading, to the byte -----------------------------------------


@pytest.mark.django_db(transaction=True)
def test_a_viewer_gets_the_database_and_files_byte_for_byte(store, receipt, quick_code, tmp_path):
    Contact.objects.create(company_name="Café De Zwaluw")

    written = _write(store)
    manifest = copy.newest(store, RECOVERY_CODE)
    fetched = copy.fetch(store, manifest, tmp_path / "binnen", have={})

    assert manifest == written.manifest
    connection = sqlite3.connect(fetched.database)
    names = connection.execute("SELECT company_name FROM contacts_contact").fetchall()
    connection.close()
    assert names == [("Café De Zwaluw",)]
    assert fetched.files["attachments/2026/11/bon.jpg"].read_bytes() == receipt.read_bytes()


def test_the_manifest_says_who_wrote_it_and_with_which_huismus(store, receipt, quick_code):
    from huismus.core.updates import current_version

    manifest = _write(store).manifest

    assert manifest.installation == "laptop"
    assert manifest.letter == "A"
    assert manifest.main_name == "Huismus thuis"
    assert manifest.version == current_version()
    assert manifest.migrations["devices"] == "0001_initial"
    assert manifest.migrations["documents"]  # the last one per app
    assert set(manifest.files) == {"attachments/2026/11/bon.jpg"}
    assert len(manifest.files["attachments/2026/11/bon.jpg"]) == 64  # sha256


@pytest.mark.django_db(transaction=True)
def test_accounts_and_sessions_stay_on_the_main_device(store, quick_code, tmp_path):
    get_user_model().objects.create_user("sanne", password="geheim-wachtwoord-1")

    manifest = _write(store).manifest
    fetched = copy.fetch(store, manifest, tmp_path / "binnen", have={})

    connection = sqlite3.connect(fetched.database)
    for table in copy.LOCAL_TABLES:
        assert connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone() == (0,)
    connection.close()


def test_the_mail_password_goes_along_in_the_manifest_only(store, quick_code):
    smtp.set_password("mail-wachtwoord-123")

    manifest = _write(store).manifest

    assert manifest.mail_password == "mail-wachtwoord-123"
    database = store.get(copy.copy_name(1, "db"))
    assert b"mail-wachtwoord-123" not in database


def test_other_secrets_never_go_along(store, data_dir, quick_code):
    # Files of this installation, as core.backup leaves them out.
    for name in ("cloud-backup.json", "secret-key", "this-device.json", "devices.json"):
        (data_dir / name).write_text("geheim")

    manifest = _write(store).manifest

    assert manifest.files == {}


# -- Encryption -----------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_everything_in_the_store_is_encrypted_with_age(store, receipt):
    Contact.objects.create(company_name="Café De Zwaluw")

    _write(store)

    for folder in ("kopie", "bestanden"):
        for name in store.names(folder):
            data = store.get(f"{folder}/{name}")
            assert data.startswith(b"age-encryption.org/v1")  # the open format
            assert b"Zwaluw" not in data and b"een bonnetje" not in data
    # The manifest opens with the recovery code, and with no other.
    assert copy.newest(store, RECOVERY_CODE).seq == 1
    with pytest.raises(copy.WrongCode):
        copy.newest(store, OTHER_CODE)


def test_a_files_name_says_nothing_without_the_key(store, receipt, quick_code):
    import hashlib

    manifest = _write(store).manifest

    sha = hashlib.sha256(receipt.read_bytes()).hexdigest()
    (name,) = store.names("bestanden")
    assert sha not in name
    assert f"bestanden/{name}" == copy.blob_name(manifest.identity, sha)


def test_a_copy_that_doesnt_match_its_manifest_is_refused(store, receipt, quick_code, tmp_path):
    manifest = _write(store).manifest
    other = copy.encrypt_for(IDENTITY, gzip.compress(b"iets anders"))
    store.put(copy.copy_name(1, "db"), other, replace=True)

    with pytest.raises(copy.CopyError):
        copy.fetch(store, manifest, tmp_path / "binnen", have={})


# -- Names that never change ----------------------------------------------------


def test_a_number_is_never_written_twice(store, quick_code):
    _write(store, seq=1)
    Contact.objects.create(company_name="Nieuw BV")

    with pytest.raises(Taken):
        _write(store, seq=1)


def test_a_folder_never_replaces_a_file_unasked(store):
    store.put("kopie/x.age", b"een")

    with pytest.raises(Taken):
        store.put("kopie/x.age", b"twee")
    assert store.get("kopie/x.age") == b"een"
    store.put("kopie/x.age", b"twee", replace=True)
    assert store.get("kopie/x.age") == b"twee"
    with pytest.raises(Missing):
        store.get("kopie/y.age")


def test_a_new_copy_only_sends_new_files(store, receipt, quick_code):
    first = _write(store, seq=1)
    second_receipt = receipt.with_name("bon-2.jpg")
    second_receipt.write_bytes(b"nog een bonnetje")

    second = _write(store, seq=2)

    assert first.uploaded == 1
    assert second.uploaded == 1
    assert len(store.names("bestanden")) == 2


def test_nothing_is_written_when_nothing_changed(store, receipt, quick_code):
    first = _write(store, seq=1)
    get_user_model().objects.create_user("sanne")  # an account: not in the copy

    again = _write(
        store,
        seq=2,
        previous_db_sha256=first.db_sha256,
        previous_files=first.manifest.files,
    )

    assert again is None
    assert copy.copies(store) == [1]


def test_old_copies_and_their_files_are_removed_a_few_stay(store, receipt, quick_code):
    for seq in range(1, 6):
        receipt.write_bytes(f"bonnetje versie {seq}".encode())
        _write(store, seq=seq)

    removed = copy.prune(store, RECOVERY_CODE)

    assert copy.copies(store) == [3, 4, 5]
    assert "kopie/000001.manifest.age" in removed
    assert len(store.names("bestanden")) == 3  # one per kept copy
    # Not Huismus's own: never removed.
    store.put("kopie/notities.txt", b"van mij")
    copy.prune(store, RECOVERY_CODE)
    assert "notities.txt" in store.names("kopie")


def test_a_copy_without_its_manifest_is_not_there_yet(store, quick_code):
    _write(store, seq=1)
    store.put(copy.copy_name(2, "db"), b"half")

    assert copy.copies(store) == [1]
    assert copy.highest_number(store) == 2


# -- Dropbox and WebDAV ------------------------------------------------------------


@pytest.mark.parametrize("service", ["dav", "dropbox"])
def test_the_copy_goes_through_the_link_of_back_ups(service, request, data_dir, quick_code):
    from tests.cloud_fakes import ADDRESS, PASSWORD, USERNAME

    fake = request.getfixturevalue(service)
    if service == "dav":
        remote = cloud_backups.WebDAV(ADDRESS, USERNAME, PASSWORD)
    else:
        remote = cloud_backups.Dropbox("refresh-1")
    store = CloudStore(remote)
    Contact.objects.create(company_name="Café De Zwaluw")

    _write(store)

    names = [name.removeprefix("Huismus/") for name in fake.files]
    assert "Apparaten/kopie/000001.manifest.age" in names
    assert copy.newest(store, RECOVERY_CODE).seq == 1
    with pytest.raises(Taken):
        store.put("kopie/000001.db.age", b"anders")
    with pytest.raises(Missing):
        store.get("kopie/000009.db.age")
    assert store.names("bestaat-niet") == []


def test_a_full_dropbox_says_so(dropbox, data_dir, quick_code):
    dropbox.full = True
    store = CloudStore(cloud_backups.Dropbox("refresh-1"))

    with pytest.raises(cloud_backups.CloudError) as caught:
        _write(store)

    assert caught.value.reason == cloud_backups.FULL


def test_a_manifest_that_isnt_one_is_refused(store, quick_code):
    store.put(copy.copy_name(1, "db"), b"x")
    store.put(copy.copy_name(1, "manifest"), cloud_backups.encrypt(b"[1]", RECOVERY_CODE))

    with pytest.raises(copy.CopyError):
        copy.newest(store, RECOVERY_CODE)
    bad = json.dumps({"seq": 1}).encode()
    store.put(
        copy.copy_name(1, "manifest"), cloud_backups.encrypt(bad, RECOVERY_CODE), replace=True
    )
    with pytest.raises(copy.CopyError):
        copy.newest(store, RECOVERY_CODE)


def test_a_path_outside_the_administration_is_refused(store, quick_code, tmp_path):
    manifest = _write(store).manifest
    manifest.files = {"../buiten.txt": "0" * 64}

    with pytest.raises(copy.CopyError):
        copy.fetch(store, manifest, tmp_path / "binnen", have={})
    assert not (Path(tmp_path) / "buiten.txt").exists()
