# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A viewer (issue #74, step 4; design K00 to K10): linking on an empty
installation, the bar "Stand van", and only reading: the server refuses
what changes something, per address (huismus/devices/viewer_routes.py)."""

import itertools
from datetime import datetime, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.contacts.models import Contact
from huismus.devices import copy, identity, pairing, sync, viewer_routes
from huismus.devices import state as device_state
from huismus.devices.store import FOLDER, FolderStore
from huismus.documents.models import Document
from tests.business.test_views import _login
from tests.devices.conftest import OTHER_CODE, RECOVERY_CODE

pytestmark = pytest.mark.django_db


# -- Every address has a choice --------------------------------------------------


def _app_routes() -> set[str]:
    from tests.core.test_design_per_scherm import _app_routes as named_and_unnamed

    return named_and_unnamed()


def test_begun_edit_names_real_models():
    from django.apps import apps

    for label in viewer_routes.BEGUN_EDIT.values():
        apps.get_model(label)


def test_every_address_says_what_a_viewer_may_do_there():
    lists = (
        viewer_routes.OWN,
        viewer_routes.READ,
        viewer_routes.MAIN_ONLY,
        viewer_routes.ROAD,
        viewer_routes.ROAD_OWN,
        viewer_routes.BEGUN_OWN,
    )
    routes = _app_routes()
    # BEGUN_EDIT (issue #515) is on top of these lists: what a phone that
    # began also changes, if it is its own. Deleting a customer is only there.
    missing = sorted(routes - set().union(*lists, viewer_routes.BEGUN_EDIT))
    assert not missing, (
        f"Geen keuze voor een meekijker: {missing}. Zet elk adres in precies één lijst van "
        "huismus/devices/viewer_routes.py: OWN, READ, ROAD, ROAD_OWN, BEGUN_OWN of MAIN_ONLY "
        "(of alleen BEGUN_EDIT, voor een begonnen telefoon)."
    )
    for first, second in itertools.combinations(range(len(lists)), 2):
        assert not lists[first] & lists[second]
    gone = sorted(
        set().union(*lists, viewer_routes.WHILE_LINKING, viewer_routes.BEGUN_EDIT) - routes
    )
    assert not gone, f"Staat in viewer_routes.py maar bestaat niet: {gone}"


# -- A linked viewer ---------------------------------------------------------------


@pytest.fixture
def viewer(client, data_dir, quick_code):
    """This installation is viewer B with a copy in place."""
    _login(client)
    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(data_dir.parent / "cloud"),
            first_done=True,
            seq=3,
            copy_at=timezone.now().isoformat(),
            main_name="Huismus thuis",
        )
    )
    return client


def _invoice() -> Document:
    contact = Contact.objects.create(company_name="Studio Noordwind")
    return Document.objects.create(
        kind="invoice",
        status="issued",
        number="2026-014",
        contact=contact,
        issue_date=timezone.localdate(),
        contact_snapshot={"display_name": "Studio Noordwind"},
        business_snapshot={"business_name": "Atelier"},
    )


def test_a_post_to_a_page_that_only_reads_is_refused(viewer):
    contact = Contact.objects.create(company_name="Studio Noordwind")

    response = viewer.post(reverse("contacts:edit", args=[contact.pk]), {"company_name": "X"})

    assert response.status_code == 403
    assert "Dit doe je op je hoofdapparaat" in response.content.decode()
    contact.refresh_from_db()
    assert contact.company_name == "Studio Noordwind"


@pytest.mark.parametrize(
    "name",
    ["imports:upload", "bank:statement", "business:backups", "devices:index"],
)
def test_what_changes_the_administration_is_refused_also_as_a_page(viewer, name):
    assert viewer.get(reverse(name)).status_code == 403


def test_credit_note_payment_and_reopening_are_refused(viewer):
    invoice = _invoice()

    for name in ("documents:credit_note_create", "documents:payment_create", "documents:reopen"):
        assert viewer.post(reverse(name, args=[invoice.pk])).status_code == 403
    assert Document.objects.count() == 1


def test_what_is_this_installations_own_stays(viewer):
    response = viewer.post(reverse("set_language"), {"language": "en", "next": "/"})

    assert response.status_code == 302


def test_the_main_device_is_never_held_back(client, data_dir):
    _login(client)

    assert client.get(reverse("imports:upload")).status_code == 200


def test_an_invoice_on_a_viewer_has_no_button_that_changes_it(viewer):
    invoice = _invoice()

    page = viewer.get(reverse("documents:edit", args=[invoice.pk])).content.decode()

    assert (
        "Bewerken, een creditnota of een betaling doe je op je hoofdapparaat, Huismus thuis."
        in (page)
    )
    for text in ("Creditnota maken", "Toch bewerken", "Betaling registreren", "Herinnering"):
        assert text not in page
    assert reverse("documents:pdf_page", args=[invoice.pk]) in page


def test_the_menu_of_a_viewer_has_no_bank_or_import(viewer):
    page = viewer.get(reverse("contacts:list")).content.decode()

    assert reverse("imports:upload") not in page
    assert reverse("bank:statement") not in page
    # What it adds on the road (step 5b and 5c), as an item.
    assert reverse("contacts:create") in page
    assert reverse("documents:create") in page


def test_the_bar_says_the_time_of_the_copy(viewer):
    page = viewer.get(reverse("contacts:list")).content.decode()

    assert "Stand van" in page and "Je kijkt mee met je hoofdapparaat." in page


@pytest.mark.parametrize("name", ["documents:list", "home"])
def test_the_footer_of_a_viewer_says_its_shortcuts_once_without_n(viewer, name):
    """A viewer adds nothing with N (_shortcut_search.html); the footer said
    "Sneltoetsen: N nieuwSneltoetsen: / zoeken" (App Store pictures, 2026-12-09)."""
    page = viewer.get(reverse(name)).content.decode()
    footer = page[page.index('<footer class="app-footer">') :]
    footer = footer[: footer.index("</footer>")]

    assert footer.count("Sneltoetsen:") <= 1
    assert '<span class="kbd">N</span>' not in footer


def test_offline_and_not_today_the_bar_has_the_date(viewer):
    two_days = timezone.now() - timedelta(days=2)
    device_state.update(offline=True, copy_at=two_days.isoformat())

    page = viewer.get(reverse("contacts:list")).content.decode()

    assert "Je bent offline; wat je toevoegt, gaat later mee." in page
    assert timezone.localtime(two_days).strftime("%H:%M") in page


@pytest.mark.parametrize(
    ("language", "expected"),
    [("nl", "Stand van 9 dec {year} 09:38."), ("en", "As of 9 Dec {year} 09:38.")],
)
def test_a_copy_from_another_day_writes_the_month_as_the_rest_of_the_app(
    viewer, language, expected
):
    """The bar said "Stand van 9 Dec, 09:38": `date:"j M"` writes the month
    with a capital in Dutch too (iPhone pictures of promo_koppelen.py,
    2026-12-18). It names the moment as Back-ups does (`moment`)."""
    year = timezone.localdate().year - 1
    at = timezone.make_aware(datetime(year, 12, 9, 9, 38))
    device_state.update(copy_at=at.isoformat())

    page = viewer.get(reverse("contacts:list"), HTTP_ACCEPT_LANGUAGE=language)

    assert expected.format(year=year) in page.content.decode()


def test_a_copy_from_a_newer_huismus_says_update(viewer):
    device_state.update(newer_version=True)

    page = viewer.get(reverse("contacts:list")).content.decode()

    assert "Werk Huismus bij om de nieuwste stand te zien." in page


def test_settings_on_a_viewer_are_this_device_and_the_language(viewer):
    page = viewer.get(reverse("business:overview")).content.decode()

    assert "Dit apparaat" in page and "Naam wijzig je op je hoofdapparaat" in page
    assert "Meekijker van" in page and "Huismus thuis" in page
    assert "Dit apparaat ontkoppelen…" in page and "Dit apparaat ontkoppelen?" in page
    assert "Je andere instellingen wijzig je op je hoofdapparaat, Huismus thuis." in page
    assert reverse("business:topic", args=["bedrijf"]) not in page


def test_unlinking_this_device_shows_unlinked(viewer):
    response = viewer.post(reverse("devices:unlink_self"), follow=True)

    page = response.content.decode()
    assert "Dit apparaat is ontkoppeld." in page
    assert "Dit apparaat opnieuw koppelen?" in page
    assert reverse("business:backups_restore") in page
    # Nothing else any more.
    assert viewer.get(reverse("home")).url == reverse("devices:unlinked")


def test_until_the_first_copy_is_in_only_fetching(viewer):
    device_state.update(first_done=False)

    assert viewer.get(reverse("home")).url == reverse("devices:pair_fetch")
    page = viewer.get(reverse("devices:pair_fetch")).content.decode()
    assert "Kopie ophalen…" in page and "Houd Huismus open." in page


# -- Linking -----------------------------------------------------------------------


@pytest.fixture
def cloud(tmp_path):
    (tmp_path / "Dropbox").mkdir()
    return tmp_path / "Dropbox" / "Apparaten"


@pytest.fixture
def main_copy(cloud, data_dir, quick_code, monkeypatch):
    """A main device's copy and a waiting link code in the folder, written
    from this database (the main device for a moment)."""
    from huismus.core import cloud_backups

    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)
    store = FolderStore(cloud)
    code = pairing.new_code(store, "Huismus thuis").code
    # Back to a fresh installation: no copy of its own, no code.
    device_state.forget()
    from django.conf import settings

    from huismus.core.cloud_backups import CODE_FILE_NAME, CONFIG_FILE_NAME

    for name in (CODE_FILE_NAME, CONFIG_FILE_NAME):
        (settings.DATA_DIR / name).unlink(missing_ok=True)
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    return code


@pytest.fixture
def fresh(client, data_dir):
    _login(client)
    return client


def test_the_welcome_offers_linking_next_to_restoring(fresh):
    page = fresh.get(reverse("home")).content.decode()

    assert "Koppelen met je hoofdapparaat" in page
    assert reverse("devices:pair") in page and reverse("business:backups_restore") in page


def test_linking_only_starts_on_an_empty_installation(fresh):
    Contact.objects.create(company_name="Mijn klant")

    assert fresh.get(reverse("devices:pair")).url == reverse("home")


def _choose_folder(client, cloud):
    return client.post(reverse("devices:pair"), {"place": "folder", "other_path": str(cloud)})


def test_linking_with_both_codes(fresh, cloud, main_copy):
    assert _choose_folder(fresh, cloud).url == reverse("devices:pair_code")

    response = fresh.post(
        reverse("devices:pair_code"),
        {"link_code": pairing.grouped(main_copy), "recovery_code": RECOVERY_CODE},
    )

    assert response.url == reverse("devices:pair_fetch")
    assert identity.is_viewer() and identity.this_device_letter() == "B"
    state = device_state.load()
    assert state.place == FOLDER and state.main_name == "Huismus thuis"


@pytest.mark.parametrize(
    ("typed", "text"),
    [
        ({"link_code": "7KQ-M4B-29X"}, "Deze code klopt niet of is verlopen."),
        (
            {"recovery_code": OTHER_CODE},
            "Deze herstelcode past niet bij de kopie in je cloud. Gebruik dezelfde als voor je"
            " back-ups.",
        ),
    ],
)
def test_a_wrong_code_says_which_and_keeps_what_was_typed(fresh, cloud, main_copy, typed, text):
    _choose_folder(fresh, cloud)
    data = {"link_code": main_copy, "recovery_code": RECOVERY_CODE, **typed}

    page = fresh.post(reverse("devices:pair_code"), data).content.decode()

    assert text in page
    assert f'value="{data["link_code"]}"' in page
    assert not identity.is_viewer()


def test_a_cloud_without_a_copy_says_so(fresh, tmp_path, quick_code):
    (tmp_path / "Leeg").mkdir()
    _choose_folder(fresh, tmp_path / "Leeg" / "Apparaten")

    page = fresh.post(
        reverse("devices:pair_code"), {"link_code": "7KQM4P29X", "recovery_code": RECOVERY_CODE}
    ).content.decode()

    assert "In deze cloud staat geen kopie van Huismus." in page


@pytest.mark.django_db(transaction=True)
def test_after_linking_the_copy_comes_in_and_the_viewer_reads_it(
    client, data_dir, cloud, quick_code, monkeypatch
):
    from huismus.core import cloud_backups

    _login(client)
    cloud_backups.use_code(RECOVERY_CODE)
    Contact.objects.create(company_name="Café De Zwaluw")
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)
    code = pairing.new_code(FolderStore(cloud), "Huismus thuis").code
    linked = pairing.claim(FolderStore(cloud), code, RECOVERY_CODE, "iPad")
    identity.become_viewer(linked.letter)
    device_state.save(device_state.State(place=FOLDER, folder=str(cloud), main_name="Huismus"))

    assert sync.viewer_round() is True

    assert device_state.load().first_done
    assert copy.copies(FolderStore(cloud)) == [1]


# -- Choosing the cloud again (TestFlight, #74 step 6d) ------------------------------


def test_linking_asks_dropbox_again_also_when_it_is_linked(fresh):
    """A viewer that linked the wrong Dropbox account before must be able to
    choose another: choosing Dropbox again links again, not the old token."""
    from huismus.core import cloud_backups

    cloud_backups.link_dropbox("token-van-het-verkeerde-account")

    response = fresh.post(reverse("devices:pair"), {"place": "dropbox"})

    assert response.url == reverse("business:backups_dropbox")


def test_linking_lets_dropbox_ask_which_account(fresh):
    fresh.post(reverse("devices:pair"), {"place": "dropbox"})

    page = fresh.get(reverse("business:backups_dropbox")).content.decode()

    assert "force_reauthentication=true" in page


def test_backups_on_a_main_device_do_not_force_a_new_login(fresh):
    page = fresh.get(reverse("business:backups_dropbox")).content.decode()

    assert "oauth2/authorize" in page and "force_reauthentication" not in page
