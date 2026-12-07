# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The copy going round (issue #74, step 4; huismus/devices/sync.py and
pairing.py): the main device writes after a change, a viewer links with a
code and puts the newest copy in place."""

import sqlite3
from datetime import timedelta

import pytest
from django.utils import timezone

from huismus.contacts.models import Contact
from huismus.core import cloud_backups
from huismus.devices import copy, identity, pairing, sync
from huismus.devices import state as device_state
from huismus.devices.apply import database_path
from huismus.devices.models import Device
from huismus.devices.store import FOLDER, FolderStore
from tests.devices.conftest import OTHER_CODE, RECOVERY_CODE

pytestmark = pytest.mark.django_db


@pytest.fixture
def cloud(tmp_path):
    (tmp_path / "Dropbox").mkdir()
    return tmp_path / "Dropbox" / "Apparaten"


@pytest.fixture
def main(data_dir, cloud, with_code, quick_code):
    """Apparaten on, the copy in a folder."""
    sync.turn_on(FOLDER, str(cloud))
    return FolderStore(cloud)


# -- The main device -------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_a_copy_after_a_change_and_none_without_one(main):
    assert sync.main_round() is True
    assert sync.main_round() is False  # nothing changed

    Contact.objects.create(company_name="Nieuw BV")

    assert sync.main_round() is True
    assert copy.copies(main) == [1, 2]
    state = device_state.load()
    assert state.seq == 2 and state.first_done and not state.failed


@pytest.mark.django_db(transaction=True)
def test_a_session_alone_is_no_change_and_a_copy_removed_by_hand_comes_back(main, monkeypatch):
    sync.main_round()
    # Something touched the database (a sign-in), not the administration;
    # the manifest isn't even opened to see that.
    device_state.update(fingerprint="anders")
    monkeypatch.setattr(copy, "read_manifest", None)

    assert sync.main_round() is False
    monkeypatch.undo()

    for name in main.names("kopie"):
        main.remove(f"kopie/{name}")
    device_state.update(fingerprint="anders")
    assert sync.main_round() is True
    assert copy.copies(main) == [2]


def test_off_means_no_copy_and_no_requests(data_dir, with_code, cloud):
    assert sync.main_round() is False
    assert not cloud.exists()


def test_the_sample_data_never_leaves_this_computer(main, data_dir):
    from huismus.core.backup import BEFORE_SAMPLE_DATA_FILE_NAME

    (data_dir / BEFORE_SAMPLE_DATA_FILE_NAME).write_bytes(b"")

    assert sync.main_round() is False
    assert copy.copies(main) == []


def test_turning_on_names_the_main_device(main):
    assert Device.objects.get(letter="A").name == "Huismus thuis"


def test_a_folder_that_is_gone_fails_with_the_sentence_of_back_ups(main, cloud):
    cloud.parent.rmdir()

    assert sync.main_round() is False

    state = device_state.load()
    assert state.failed and state.failure_reason == cloud_backups.UNREACHABLE
    assert str(cloud) in sync.failure_sentence(state)


def test_the_overview_says_it_after_a_day_without_a_copy(main, cloud):
    sync.main_round()
    cloud.parent.rename(cloud.parent.with_name("weg"))
    Contact.objects.create(company_name="Nieuw BV")
    device_state.update(fingerprint="anders")
    sync.main_round()

    assert sync.warning() is None  # red on Apparaten only, the first day
    later = timezone.now() + timedelta(hours=25)
    assert "niet bereikbaar" in sync.warning(later)["sentence"]


@pytest.mark.django_db(transaction=True)
def test_a_newer_copy_of_another_installation_stops_this_one(main):
    sync.main_round()
    # A backup restored on a new laptop, which writes copies now.
    copy.write(
        main,
        seq=2,
        recovery_code=RECOVERY_CODE,
        identity=copy.new_identity(),
        installation="nieuwe-laptop",
        main_name="Nieuwe laptop",
        unlinked=[],
    )
    Contact.objects.create(company_name="Nieuw BV")

    assert sync.main_round() is False

    assert sync.stopped()
    assert copy.copies(main) == [1, 2]
    assert device_state.load().moved["installation"] == "nieuwe-laptop"


@pytest.mark.django_db(transaction=True)
def test_copies_from_before_this_device_started_dont_stop_it(
    data_dir, cloud, with_code, quick_code
):
    store = FolderStore(cloud)
    copy.write(
        store,
        seq=4,
        recovery_code=RECOVERY_CODE,
        identity=copy.new_identity(),
        installation="oude-laptop",
        main_name="Oude laptop",
        unlinked=[],
    )
    # This is the restored backup: turned on after the old laptop wrote.
    sync.turn_on(FOLDER, str(cloud))

    assert sync.main_round() is True

    assert not sync.stopped()
    assert copy.copies(store)[-1] == 5


def test_issuing_stops_on_a_main_device_that_was_replaced(main):
    from huismus.documents.numbering import NumberingError, check_may_issue

    device_state.update(moved={"installation": "nieuwe-laptop", "at": "2026-11-28T14:32:00"})

    with pytest.raises(NumberingError):
        check_may_issue()


@pytest.mark.django_db(transaction=True)
def test_turning_off_unlinks_everyone_says_so_in_a_last_copy_and_stops(main):
    sync.main_round()
    Device.objects.create(letter="B", name="iPad")

    sync.turn_off()

    assert Device.objects.get(letter="B").unlinked_at is not None
    assert copy.newest(main, RECOVERY_CODE).unlinked == ["B"]
    assert not device_state.load().is_on
    assert sync.main_round() is False


# -- Linking ------------------------------------------------------------------------


@pytest.fixture
def written(main):
    sync.main_round(force=True)
    return main


def _pending_code(store) -> str:
    return pairing.new_code(store, "Huismus thuis").code


def test_a_viewer_claims_the_letter_with_both_codes(written):
    code = _pending_code(written)

    linked = pairing.claim(written, pairing.grouped(code).lower(), RECOVERY_CODE, "iPad")

    assert linked.letter == "B"
    device = pairing.settle_claim(written)
    assert (device.letter, device.name) == ("B", "iPad")
    assert pairing.pending() is None


def test_a_code_works_once(written):
    code = _pending_code(written)
    pairing.claim(written, code, RECOVERY_CODE, "iPad")

    with pytest.raises(pairing.LinkError) as caught:
        pairing.claim(written, code, RECOVERY_CODE, "iPhone")

    assert caught.value.kind == pairing.WRONG_LINK_CODE


def test_an_expired_code_is_refused(written, monkeypatch):
    code = _pending_code(written)
    later = timezone.now() + pairing.LIFETIME + timedelta(seconds=1)
    monkeypatch.setattr(timezone, "now", lambda: later)

    with pytest.raises(pairing.LinkError) as caught:
        pairing.claim(written, code, RECOVERY_CODE, "iPad")

    assert caught.value.kind == pairing.WRONG_LINK_CODE
    assert pairing.pending().expired


def test_a_wrong_code_is_refused(written):
    _pending_code(written)

    for typed in ("7KQ-M4P-29X", "", "1234"):
        with pytest.raises(pairing.LinkError) as caught:
            pairing.claim(written, typed, RECOVERY_CODE, "iPad")
        assert caught.value.kind == pairing.WRONG_LINK_CODE


def test_another_recovery_code_is_refused(written):
    code = _pending_code(written)

    with pytest.raises(pairing.LinkError) as caught:
        pairing.claim(written, code, OTHER_CODE, "iPad")

    assert caught.value.kind == pairing.WRONG_RECOVERY_CODE


def test_a_cloud_without_a_copy_says_so(data_dir, cloud, quick_code):
    with pytest.raises(pairing.LinkError) as caught:
        pairing.claim(FolderStore(cloud), "7KQM4P29X", RECOVERY_CODE, "iPad")

    assert caught.value.kind == pairing.NO_COPY


def test_a_new_code_offers_the_unused_letter_again_the_old_code_stops(written):
    first = _pending_code(written)
    second = _pending_code(written)

    assert pairing.pending().letter == "B"
    with pytest.raises(pairing.LinkError):
        pairing.claim(written, first, RECOVERY_CODE, "iPad")
    assert pairing.claim(written, second, RECOVERY_CODE, "iPad").letter == "B"


def test_a_letter_that_was_claimed_is_never_offered_again(written):
    pairing.claim(written, _pending_code(written), RECOVERY_CODE, "iPad")

    code = _pending_code(written)  # takes the claim in first

    assert Device.objects.filter(letter="B").exists()
    assert pairing.pending().letter == "C"
    assert pairing.claim(written, code, RECOVERY_CODE, "iPhone").letter == "C"


def test_the_main_device_sees_when_a_viewer_was_last_seen_and_left(written):
    state = device_state.load()
    Device.objects.create(letter="B", name="iPad")

    pairing.say_seen(written, "B", state.identity)
    sync.main_round(force=True)
    assert sync.last_seen("B") is not None

    pairing.say_left(written, "B", state.identity)
    sync.main_round(force=True)
    assert Device.objects.get(letter="B").unlinked_at is not None


def test_a_viewer_without_pdf_gets_the_pdfs_in_the_copy(written, settings, monkeypatch):
    """Step 6b: the app for iPhone and iPad says so when it was last seen;
    the main device then puts the PDF of each issued document in the copy."""
    from huismus.devices import copy_pdfs
    from huismus.documents import pdf
    from huismus.documents.models import Document

    monkeypatch.setattr(pdf, "render_pdf", lambda document: b"%PDF-1.7\n% thuis\n")
    state = device_state.load()
    Device.objects.create(letter="B", name="iPad")
    document = Document.objects.create(kind="invoice", status="issued", number="2026-001")
    settings.HUISMUS_MAKES_PDF = False
    pairing.say_seen(written, "B", state.identity)
    settings.HUISMUS_MAKES_PDF = True

    sync.main_round(force=True)

    assert copy_pdfs.viewers_without_pdf() == {"B"}
    state = device_state.load()
    manifest = copy.read_manifest(written, state.seq, RECOVERY_CODE)
    assert f"{copy_pdfs.FOLDER}/{copy_pdfs.name_for(document)}" in manifest.files
    # Never in a backup.
    from huismus.core.backup import administration_files

    assert not any(path.startswith(copy_pdfs.FOLDER) for path in administration_files())


def test_a_viewer_that_makes_pdfs_gets_none_in_the_copy(written, monkeypatch):
    """Step 6f: the app for iPhone and iPad makes its own PDFs and says so;
    the main device then puts none in the copy, devices-pdf/ stays empty
    (product-owner agent 2026-12-07, 3)."""
    from huismus.devices import copy_pdfs
    from huismus.documents import pdf
    from huismus.documents.models import Document

    monkeypatch.setattr(pdf, "render_pdf", lambda document: b"%PDF-1.7\n% thuis\n")
    state = device_state.load()
    Device.objects.create(letter="B", name="iPhone")
    Document.objects.create(kind="invoice", status="issued", number="2026-001")
    pairing.say_seen(written, "B", state.identity)

    sync.main_round(force=True)

    assert copy_pdfs.viewers_without_pdf() == set()
    assert copy_pdfs.files() == {}
    state = device_state.load()
    manifest = copy.read_manifest(written, state.seq, RECOVERY_CODE)
    assert not any(path.startswith(copy_pdfs.FOLDER) for path in manifest.files)


# -- A viewer ----------------------------------------------------------------------


@pytest.fixture
def viewer(written, data_dir, cloud):
    """This installation linked as B, reading the copy in the same folder."""
    linked = pairing.claim(written, _pending_code(written), RECOVERY_CODE, "iPad")
    identity.become_viewer(linked.letter)
    device_state.save(device_state.State(place=FOLDER, folder=str(cloud), installation="ipad"))
    return written


def _contacts_in_place() -> list:
    connection = sqlite3.connect(database_path())
    try:
        return connection.execute("SELECT company_name FROM contacts_contact").fetchall()
    finally:
        connection.close()


@pytest.mark.django_db(transaction=True)
def test_a_viewer_puts_the_newest_copy_in_place(data_dir, cloud, with_code, quick_code):
    store = FolderStore(cloud)
    sync.turn_on(FOLDER, str(cloud))
    Contact.objects.create(company_name="Café De Zwaluw")
    sync.main_round()
    code = pairing.new_code(store, "Huismus thuis").code
    pairing.claim(store, code, RECOVERY_CODE, "iPad")
    identity.become_viewer("B")
    device_state.save(device_state.State(place=FOLDER, folder=str(cloud), installation="ipad"))

    assert sync.viewer_round() is True

    assert _contacts_in_place() == [("Café De Zwaluw",)]
    state = device_state.load()
    assert state.seq == 1 and state.first_done and state.main_name == "Huismus thuis"
    assert sync.viewer_round() is False  # nothing newer


def test_a_copy_from_a_newer_huismus_waits_for_an_update(viewer, monkeypatch):
    monkeypatch.setattr(sync, "unknown_migrations", lambda migrations: True)

    assert sync.viewer_round() is False

    assert device_state.load().newer_version
    assert not database_path().exists()


def test_an_unlinked_viewer_gets_no_new_copy(viewer):
    identity.set_this_device_letter("A")  # the main device for a moment
    Device.objects.filter(letter="B").update(unlinked_at=timezone.now())
    main_state = device_state.load()
    device_state.save(device_state.State(**{**main_state.__dict__}))
    identity.become_viewer("B")
    copy.write(
        viewer,
        seq=copy.highest_number(viewer) + 1,
        recovery_code=RECOVERY_CODE,
        identity=copy.new_identity(),
        installation="laptop",
        main_name="Huismus thuis",
        unlinked=["B"],
    )

    assert sync.viewer_round() is False

    assert device_state.load().unlinked


def test_offline_keeps_the_copy_there_is(viewer, cloud):
    cloud.parent.rename(cloud.parent.with_name("weg"))

    assert sync.viewer_round() is False

    assert device_state.load().offline


# -- The review of step 4 ------------------------------------------------------------


def test_a_claim_with_an_old_code_is_refused_and_the_viewer_hears_it(written):
    old = _pending_code(written)
    # The other device read the offer of the old code just before it ended.
    offer = pairing._read(written, pairing.offer_path(old), device_state.load().identity)
    pairing.new_code(written, "Huismus thuis")
    claim = {"name": "iPad", "at": timezone.now().isoformat(), "code": pairing.code_hash(old)}
    identity_key = device_state.load().identity
    written.put(pairing.claim_path(offer["letter"]), pairing._json(claim, identity_key))

    assert pairing.settle_claim(written) is None

    assert not Device.objects.filter(letter=offer["letter"]).exists()
    assert pairing.refused(written, offer["letter"], identity_key)
    # That letter is never offered again: its folder holds files.
    assert pairing.new_code(written, "Huismus thuis").letter != offer["letter"]


def test_a_claim_made_after_the_code_expired_is_refused(written, monkeypatch):
    code = _pending_code(written)
    waiting = pairing.pending()
    late = (waiting.expires + timedelta(seconds=1)).isoformat()
    claim = {"name": "iPad", "at": late, "code": pairing.code_hash(code)}
    written.put(pairing.claim_path("B"), pairing._json(claim, device_state.load().identity))

    assert pairing.settle_claim(written) is None
    assert not Device.objects.filter(letter="B").exists()


def test_two_devices_with_one_code_the_first_wins(written):
    code = _pending_code(written)
    pairing.claim(written, code, RECOVERY_CODE, "iPad")

    with pytest.raises(pairing.LinkError):
        pairing.claim(written, code, RECOVERY_CODE, "iPhone")
    assert pairing.settle_claim(written).name == "iPad"


@pytest.mark.django_db(transaction=True)
def test_two_main_devices_writing_at_once_the_second_stops(main):
    sync.main_round()
    # Another installation took number 2 a moment before this one.
    copy.write(
        main,
        seq=2,
        recovery_code=RECOVERY_CODE,
        identity=copy.new_identity(),
        installation="tweede",
        main_name="Tweede",
        unlinked=[],
    )
    Contact.objects.create(company_name="Nieuw BV")

    assert sync.main_round() is False  # number 3 is free, but 2 is someone else's
    assert sync.stopped()


def test_an_unreadable_devices_json_stops_instead_of_starting_over(main, data_dir):
    (data_dir / device_state.FILE_NAME).write_text("{kapot")

    with pytest.raises(device_state.DeviceStateError):
        device_state.load()
    sync.round_()  # logs, writes nothing, raises nothing
    assert (data_dir / device_state.FILE_NAME).read_text() == "{kapot"


def test_turning_off_waits_for_its_last_copy(main, cloud):
    sync.main_round(force=True)
    Device.objects.create(letter="B", name="iPad")
    cloud.parent.rename(cloud.parent.with_name("weg"))

    with pytest.raises(sync.TurnOffError):
        sync.turn_off()

    assert device_state.load().is_on
    assert Device.objects.get(letter="B").unlinked_at is None


def test_a_viewer_never_issues_also_outside_a_request(data_dir):
    from huismus.documents.numbering import NumberingError, check_may_issue

    identity.become_viewer("B")

    with pytest.raises(NumberingError):
        check_may_issue()


def test_a_reopened_document_is_not_issued_again_on_a_stopped_main_device(main):
    from huismus.documents.issuing import IssueError, issue
    from huismus.documents.models import Document, DocumentLine

    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(kind="invoice", contact=contact, number="2026-0007")
    DocumentLine.objects.create(document=document, description="Werk", unit_price_cents=1000)
    device_state.update(moved={"installation": "ander", "at": "2026-11-28T14:32:00+01:00"})

    with pytest.raises(IssueError):
        issue(document)
    document.refresh_from_db()
    assert document.status == "draft"


def test_a_viewer_makes_no_recurring_drafts(data_dir, rf):
    from unittest.mock import patch

    from huismus.documents.recurring_views import make_drafts_and_say_so

    identity.become_viewer("B")
    with patch("huismus.documents.recurring_views.make_due_drafts") as make:
        make_drafts_and_say_so(rf.get("/"))
    make.assert_not_called()
