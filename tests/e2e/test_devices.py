# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Apparaten in the browser (issue #74, step 4; design
docs/design/ronde-74-onderweg/): adding a device on the main device until
the link code is claimed, linking as a viewer on an empty installation, a
viewer that only reads, and every new page in both languages and three
widths."""

import pytest
from django.conf import settings as django_settings
from playwright.sync_api import expect

from huismus.core import cloud_backups
from huismus.devices import identity, pairing, sync
from huismus.devices import state as device_state
from huismus.devices.models import Device
from huismus.devices.store import FOLDER, FolderStore
from huismus.documents.models import Document
from tests.e2e.test_every_page import WIDTHS, _data_texts, _dutch_ui_texts, _problems_on

RECOVERY_CODE = "K7QM8XWR3HTPV9CN4FJD2BYE"


@pytest.fixture
def cloud(tmp_path):
    (tmp_path / "Dropbox").mkdir()
    return tmp_path / "Dropbox" / "Apparaten"


@pytest.fixture(autouse=True)
def _no_recovery_code():
    yield
    for name in (cloud_backups.CODE_FILE_NAME, cloud_backups.CONFIG_FILE_NAME):
        (django_settings.DATA_DIR / name).unlink(missing_ok=True)


def test_adding_a_device_until_it_is_linked(app, cloud):
    page = app
    page.goto(page.base + "/instellingen/")
    page.get_by_role("link", name="Apparaten").click()
    expect(page.get_by_role("heading", name="Nog geen apparaten gekoppeld")).to_be_visible()

    page.get_by_role("link", name="Apparaat toevoegen").first.click()
    page.locator("input[name=place][value=folder]").check()
    page.fill("#other_path", str(cloud))
    page.get_by_role("button", name="Volgende").click()

    expect(page.get_by_text("Stap 2 van 3 · Je herstelcode")).to_be_visible()
    page.get_by_role("button", name="Ik heb de code bewaard").click()

    # The first copy goes in its own thread; the page goes on by itself.
    expect(page.get_by_text("Koppelcode", exact=True)).to_be_visible(timeout=60000)
    code = page.locator("#code").inner_text()
    expect(page.locator(".qr-code svg")).to_be_visible()
    expect(page.get_by_text("Wacht op je andere apparaat…")).to_be_visible()

    # The other device claims the code in the cloud.
    pairing.claim(FolderStore(cloud), code, cloud_backups.code(), "iPad")

    # htmx asks by itself every few seconds; the link does the same at once.
    expect(page.get_by_role("heading", name="Meekijkers")).to_be_visible(timeout=15000)
    expect(page.get_by_text("iPad is gekoppeld als meekijker B.")).to_be_visible()
    page.get_by_role("link", name="iPad").click()
    expect(page.get_by_text("Meekijker B")).to_be_visible()
    page.get_by_role("button", name="iPad ontkoppelen").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("iPad krijgt geen nieuwe kopie meer.")).to_be_visible()
    dialog.get_by_role("button", name="iPad ontkoppelen").click()
    # What lasts, not the toast (which goes away by itself on a busy machine).
    expect(page.get_by_text("Nog geen meekijkers.")).to_be_visible(timeout=15000)


def _main_copy_with_a_code(cloud) -> str:
    """A main device's copy and a link code in the folder, written from this
    database as if it were the main device; then this installation is a
    fresh one again."""
    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)
    code = pairing.new_code(FolderStore(cloud), "Huismus thuis").code
    device_state.forget()
    for name in (cloud_backups.CODE_FILE_NAME, cloud_backups.CONFIG_FILE_NAME):
        (django_settings.DATA_DIR / name).unlink(missing_ok=True)
    return code


def test_linking_as_a_viewer_on_an_empty_installation(app, cloud, monkeypatch):
    page = app
    code = _main_copy_with_a_code(cloud)
    # Putting the copy in place swaps the database file, the test's own
    # here: tests/devices/test_sync.py covers that. In the browser the
    # fetch is done when the test says so.
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)

    page.goto(page.base + "/")
    page.get_by_role("link", name="Koppelen met je hoofdapparaat").click()
    page.locator("input[name=place][value=folder]").check()
    page.fill("#other_path", str(cloud))
    page.get_by_role("button", name="Volgende").click()

    # A wrong code first: said under its field, everything stays filled in.
    page.fill("#koppelcode", "7KQ-M4B-29X")
    page.fill("#herstelcode", RECOVERY_CODE)
    page.get_by_role("button", name="Koppelen").click()
    expect(page.get_by_text("Deze code klopt niet of is verlopen.")).to_be_visible()
    expect(page.locator("#herstelcode")).to_have_value(RECOVERY_CODE)

    page.fill("#koppelcode", pairing.grouped(code))
    page.get_by_role("button", name="Koppelen").click()
    expect(page.get_by_role("heading", name="Kopie ophalen…")).to_be_visible()
    expect(page.get_by_text("Gekoppeld als B")).to_be_visible()
    assert identity.this_device_letter() == "B"

    # Nothing else until the copy is in.
    page.goto(page.base + "/facturen/")
    expect(page.get_by_role("heading", name="Kopie ophalen…")).to_be_visible()

    device_state.update(first_done=True, copy_at="2026-11-28T14:32:00+01:00")
    expect(page).to_have_url(page.base + "/", timeout=15000)
    expect(page.get_by_text("Stand van 28 nov, 14:32.")).to_be_visible()


@pytest.fixture
def as_viewer(app):
    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder="/nergens",
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
        )
    )
    yield app
    identity.become_unlinked()


def test_a_viewer_only_reads(history, as_viewer):
    page = as_viewer
    invoice = Document.objects.filter(kind="invoice", status="issued").first()

    page.goto(page.base + f"/facturen/{invoice.pk}/")

    expect(page.get_by_text("Stand van 28 nov, 14:32.")).to_be_visible()
    expect(
        page.get_by_text(
            "Bewerken, een creditnota of een betaling doe je op je hoofdapparaat, Huismus thuis."
        )
    ).to_be_visible()
    for name in ("Creditnota maken…", "Toch bewerken…", "Betaling registreren", "Mailen"):
        expect(page.get_by_role("button", name=name)).to_have_count(0)
        expect(page.get_by_role("link", name=name)).to_have_count(0)
    expect(page.locator(".sidebar").get_by_role("link", name="Importeren")).to_have_count(0)

    # Typed in by hand: the server says where to do it (a 403, on purpose).
    page.tolerate.append("status of 403")
    page.goto(page.base + "/facturen/nieuw/")
    expect(page.get_by_role("heading", name="Dit doe je op je hoofdapparaat")).to_be_visible()

    page.goto(page.base + "/instellingen/")
    page.get_by_role("button", name="Dit apparaat ontkoppelen…").click()
    page.get_by_role("dialog").get_by_role("button", name="Ontkoppelen").click()
    expect(page.get_by_role("heading", name="Dit apparaat is ontkoppeld.")).to_be_visible()


@pytest.mark.parametrize("width", WIDTHS)
def test_the_device_pages_have_no_known_kind_of_ui_bug(app, history, width, cloud):
    """The main device with Apparaten on, a code waiting and a viewer; then
    the same administration seen from a viewer."""
    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)
    pairing.new_code(FolderStore(cloud), "Huismus thuis")
    viewer = Device.objects.exclude(letter="A").filter(unlinked_at=None).first()
    invoice = Document.objects.filter(kind="invoice", status="issued").first()
    contact = invoice.contact
    main_pages = [
        "/instellingen/",
        "/instellingen/apparaten/",
        "/instellingen/apparaten/toevoegen/?plek",
        "/instellingen/apparaten/koppelcode/",
        "/instellingen/apparaten/dit-apparaat/",
        f"/instellingen/apparaten/{viewer.letter}/",
    ]
    viewer_pages = [
        "/",
        f"/facturen/{invoice.pk}/",
        f"/contacten/{contact.pk}/",
        "/instellingen/",
        "/facturen/nieuw/",
    ]
    app.set_viewport_size({"width": width, "height": 800})
    dutch = _dutch_ui_texts()
    # Device names are data; the folder is called Apparaten in every language.
    names = list(Device.objects.values_list("name", flat=True))
    folder = ["Apps › Huismus › Apparaten", "/backups/Apparaten"]
    data = sorted([*_data_texts(), *names, *folder, str(cloud)], key=len, reverse=True)
    found = []
    for language in ["nl", "en"]:
        app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
        for path in main_pages:
            check = dutch if language == "en" else []
            for problem in _problems_on(app, path, language, check, data):
                found.append(f"{language} {path} @ {width}px — {problem}")
    identity.become_viewer(viewer.letter)
    device_state.update(main_name="Huismus thuis", seq=1)
    app.tolerate.append("status of 403")  # /facturen/nieuw/, refused on purpose
    try:
        for language in ["nl", "en"]:
            app.context.add_cookies(
                [{"name": "django_language", "value": language, "url": app.base}]
            )
            for path in viewer_pages:
                check = dutch if language == "en" else []
                for problem in _problems_on(app, path, language, check, data):
                    if path == "/facturen/nieuw/" and problem == "HTTP 403":
                        continue  # refused on purpose, with its own page
                    found.append(f"viewer {language} {path} @ {width}px — {problem}")
    finally:
        identity.become_unlinked()
    assert found == [], "\n".join(found)


def test_a_change_on_the_main_device_reaches_the_viewer_and_unlinking_gives_k08(
    app, cloud, monkeypatch
):
    """verify-e2e, step 4: the copy goes round. The main device's rounds
    are run here by hand, with this database as the main device's; putting
    the copy in place (which swaps the database file) is left out, it has
    its own tests (tests/devices/test_sync.py)."""
    from huismus.contacts.models import Contact
    from huismus.devices import apply, copy

    page = app
    code = _main_copy_with_a_code(cloud)
    store = FolderStore(cloud)
    linked = pairing.claim(store, code, RECOVERY_CODE, "Tweede computer")
    cloud_backups.use_code(RECOVERY_CODE)
    identity.become_viewer(linked.letter)
    device_state.save(
        device_state.State(place=FOLDER, folder=str(cloud), identity=linked.manifest.identity)
    )
    monkeypatch.setattr(apply, "put_in_place", lambda fetched, **_: None)
    try:
        assert sync.viewer_round() is True
        page.goto(page.base + "/")
        expect(page.locator("#stand")).to_contain_text("Je kijkt mee met je hoofdapparaat.")

        # A change on the main device: a newer copy.
        Contact.objects.create(company_name="Nieuw op de laptop BV")
        main = linked.manifest
        copy.write(
            store,
            seq=copy.highest_number(store) + 1,
            recovery_code=RECOVERY_CODE,
            identity=main.identity,
            installation=main.installation,
            main_name="Huismus thuis",
            unlinked=[],
        )
        assert sync.viewer_round() is True
        assert device_state.load().seq == 2

        # The main device unlinks it: the next copy says so.
        copy.write(
            store,
            seq=3,
            recovery_code=RECOVERY_CODE,
            identity=main.identity,
            installation=main.installation,
            main_name="Huismus thuis",
            unlinked=[linked.letter],
        )
        sync.viewer_round()
        page.goto(page.base + "/facturen/")
        expect(page.get_by_role("heading", name="Dit apparaat is ontkoppeld.")).to_be_visible()
    finally:
        identity.become_unlinked()
