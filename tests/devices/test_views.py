# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instellingen › Apparaten on the main device (issue #74, step 4; design
docs/design/ronde-74-onderweg/, H01 to H17)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.core import cloud_backups
from huismus.devices import pairing, sync
from huismus.devices import state as device_state
from huismus.devices.models import Device
from huismus.devices.store import FOLDER, FolderStore
from tests.business.test_views import _login
from tests.devices.conftest import RECOVERY_CODE

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_in(client, data_dir, quick_code, monkeypatch):
    _login(client)
    # The first copy and its rounds at once, not in a thread.
    monkeypatch.setattr(sync, "run_in_background", lambda work: work())
    return client


@pytest.fixture
def cloud(tmp_path):
    (tmp_path / "Dropbox").mkdir()
    return tmp_path / "Dropbox" / "Apparaten"


@pytest.fixture
def on(client_in, cloud, with_code):
    """Apparaten on with a folder, the first copy written."""
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)
    return FolderStore(cloud)


def test_the_card_is_off_until_a_device_is_linked(client_in):
    page = client_in.get(reverse("business:overview")).content.decode()

    assert "Apparaten" in page and "Je administratie ook op je iPad of telefoon" in page
    assert "Back-ups en apparaten" in page


def test_apparaten_explains_main_device_and_viewer_once(client_in):
    page = client_in.get(reverse("devices:index")).content.decode()

    assert "Nog geen apparaten gekoppeld" in page
    assert "Dit apparaat is je hoofdapparaat." in page
    assert "Een meekijker" in page


def test_adding_with_a_folder_the_code_and_the_first_copy(client_in, cloud):
    response = client_in.post(reverse("devices:add"), {"place": "folder", "other_path": str(cloud)})
    assert response.url == reverse("devices:add_code")

    page = client_in.get(reverse("devices:add_code")).content.decode()
    assert "Ik heb de code bewaard" in page
    code = cloud_backups.code()

    response = client_in.post(reverse("devices:add_code"), {"shown": cloud_backups.grouped(code)})

    assert response.url == reverse("devices:first_copy")
    state = device_state.load()
    assert state.is_on and state.first_done and state.place == FOLDER
    assert client_in.get(reverse("devices:first_copy")).url == reverse("devices:link_code")


def test_with_a_recovery_code_already_the_step_is_skipped(client_in, cloud, with_code):
    client_in.post(reverse("devices:add"), {"place": "folder", "other_path": str(cloud)})

    response = client_in.get(reverse("devices:add_code"))

    assert response.url == reverse("devices:first_copy")


def test_a_folder_that_isnt_one_is_refused(client_in, tmp_path):
    response = client_in.post(
        reverse("devices:add"), {"place": "folder", "other_path": str(tmp_path / "x" / "y")}
    )

    assert "bestaat niet" in response.content.decode()


def test_docker_refuses_a_folder_inside_the_container(client_in, settings, monkeypatch):
    from huismus.core import auto_backups

    settings.DESKTOP = False
    monkeypatch.setattr(auto_backups, "_inside_container", lambda folder: True)

    response = client_in.post(
        reverse("devices:add"), {"place": "folder", "other_path": "/tmp/kopie"}
    )

    assert "Deze map staat niet op een gekoppelde schijf" in response.content.decode()


def test_docker_suggests_the_folder_below_backups(client_in, settings):
    settings.DESKTOP = False

    page = client_in.get(reverse("devices:add")).content.decode()

    assert 'value="/backups/Apparaten"' in page


def test_dropbox_not_linked_yet_links_at_back_ups_and_comes_back(client_in):
    response = client_in.post(reverse("devices:add"), {"place": "dropbox"})

    assert response.url == reverse("business:backups_dropbox")
    assert client_in.session["after_cloud_link"] == "devices:add_code"


def test_the_link_code_with_its_qr_code(on, client_in):
    page = client_in.get(reverse("devices:link_code")).content.decode()

    waiting = pairing.pending()
    assert pairing.grouped(waiting.code) in page
    assert "<svg" in page and "Kijk of hij gekoppeld is" in page
    assert waiting.letter == "B"


def test_an_expired_code_says_so_and_a_new_one_replaces_it(on, client_in, monkeypatch):
    client_in.get(reverse("devices:link_code"))
    first = pairing.pending().code
    later = timezone.now() + pairing.LIFETIME + timedelta(seconds=5)
    monkeypatch.setattr(timezone, "now", lambda: later)

    page = client_in.get(reverse("devices:link_code")).content.decode()
    assert "Deze code is verlopen." in page

    client_in.post(reverse("devices:link_code"))
    assert pairing.pending().code != first
    assert not pairing.pending().expired


def test_look_whether_it_is_linked(on, client_in):
    client_in.get(reverse("devices:link_code"))
    code = pairing.pending().code

    assert client_in.get(reverse("devices:link_status")).url == reverse("devices:link_code")

    pairing.claim(on, code, RECOVERY_CODE, "iPad")
    response = client_in.get(reverse("devices:link_status"), follow=True)

    page = response.content.decode()
    assert "iPad is gekoppeld als meekijker B." in page
    assert "Meekijkers" in page and "iPad" in page


def test_the_list_says_when_the_copy_was_written_and_the_card_counts_viewers(on, client_in):
    Device.objects.create(letter="B", name="iPad")
    Device.objects.create(letter="C", name="iPhone", unlinked_at=timezone.now())

    page = client_in.get(reverse("devices:index")).content.decode()
    card = client_in.get(reverse("business:overview")).content.decode()

    assert "Kopie bijgewerkt om" in page
    assert "Huismus thuis" in page and "iPad" in page and "iPhone" not in page
    assert "1 meekijker" in card and "kopie bijgewerkt om" in card


def test_a_failed_copy_with_the_sentence_of_back_ups(on, client_in, cloud):
    cloud.parent.rename(cloud.parent.with_name("weg"))
    device_state.update(fingerprint="anders")
    sync.main_round()

    page = client_in.get(reverse("devices:index")).content.decode()

    assert "is mislukt." in page and "niet bereikbaar" in page
    assert "Mislukt" in client_in.get(reverse("business:overview")).content.decode()


def test_refused_by_dropbox_offers_to_link_again(on, client_in):
    device_state.update(
        place="dropbox",
        last_failure=timezone.now().isoformat(),
        failure_reason=cloud_backups.REFUSED,
    )
    cloud_backups.link_dropbox("refresh-1")

    page = client_in.get(reverse("devices:index")).content.decode()

    assert "Dropbox weigert de toegang. Koppel Dropbox opnieuw." in page
    assert "Dropbox opnieuw koppelen" in page


def test_the_overview_says_it_after_a_day(on, client_in):
    a_day_ago = timezone.now() - timedelta(hours=25)
    device_state.update(
        last_success=a_day_ago.isoformat(),
        last_failure=timezone.now().isoformat(),
        failure_reason=cloud_backups.FULL,
    )
    from huismus.contacts.models import Contact

    Contact.objects.create(company_name="Klant BV")  # past the welcome

    page = client_in.get(reverse("home")).content.decode()

    assert "Je andere apparaten krijgen al een dag geen nieuwe kopie." in page
    assert reverse("devices:index") in page


def test_moved_turns_new_invoice_off_with_the_reason(on, client_in):
    from huismus.contacts.models import Contact

    Contact.objects.create(company_name="Klant BV")
    device_state.update(moved={"installation": "nieuwe-laptop", "at": "2026-11-28T14:32:00"})

    page = client_in.get(reverse("home")).content.decode()

    assert "Je administratie staat nu op een ander apparaat." in page
    assert 'disabled aria-describedby="nieuw-uit"' in page


def test_this_device_renames_the_main_device(on, client_in):
    client_in.post(reverse("devices:this"), {"name": "Pi in de meterkast"})

    assert Device.objects.get(letter="A").name == "Pi in de meterkast"
    page = client_in.get(reverse("devices:this")).content.decode()
    assert "Uitzetten…" in page and "Apparaten uitzetten?" in page


def test_turning_off_from_this_device(on, client_in):
    Device.objects.create(letter="B", name="iPad")

    client_in.post(reverse("devices:turn_off"))

    assert not device_state.load().is_on
    assert Device.objects.get(letter="B").unlinked_at is not None


def test_a_viewers_page_renames_and_unlinks(on, client_in):
    Device.objects.create(letter="B", name="iPad")
    page = client_in.get(reverse("devices:device", args=["B"])).content.decode()
    assert "Meekijker B" in page and "iPad ontkoppelen?" in page
    assert "Nummers van dit apparaat beginnen met B-" in page

    client_in.post(reverse("devices:device", args=["B"]), {"name": "iPad van Sanne"})
    client_in.post(reverse("devices:unlink", args=["B"]))

    device = Device.objects.get(letter="B")
    assert device.name == "iPad van Sanne" and device.unlinked_at is not None
    assert pairing.pending() is None


def test_the_main_device_has_no_page_for_itself_as_a_viewer(on, client_in):
    assert client_in.get(reverse("devices:device", args=["A"])).status_code == 404


# -- Terugzetten with a newer copy in the cloud (besluit 3b) ----------------------


@pytest.mark.django_db(transaction=True)
def test_restoring_an_older_backup_restores_the_newer_copy_instead(client_in, cloud, with_code):
    import sqlite3

    from huismus.contacts.models import Contact
    from huismus.core import auto_backups
    from huismus.devices.apply import database_path

    folder = cloud.parent / "back-ups"
    folder.mkdir()
    auto_backups.choose_folder(folder)
    old = auto_backups.make_backup()
    Contact.objects.create(company_name="Na de back-up BV")
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)

    page = client_in.post(reverse("business:backups_restore"), {"archive": old.name})
    text = page.content.decode()
    assert "nieuwer dan deze back-up" in text and 'name="kopie" value="1"' in text

    client_in.post(
        reverse("business:backups_restore"),
        {"archive": old.name, "step": "confirm", "kopie": "1"},
    )

    connection = sqlite3.connect(database_path())
    names = connection.execute("SELECT company_name FROM contacts_contact").fetchall()
    connection.close()
    assert names == [("Na de back-up BV",)]
