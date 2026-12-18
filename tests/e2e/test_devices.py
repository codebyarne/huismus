# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Apparaten in the browser (issue #74, step 4; design
docs/design/ronde-74-onderweg/): adding a device on the main device until
the link code is claimed, linking as a viewer on an empty installation, a
viewer that only reads, and every new page in both languages and three
widths."""

import re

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


# A regular expression, because get_by_text with a string ignores case and
# didn't see "28 Nov" (BUGS-BY-HAND.md, 2026-12-18). From 2027 with the year.
STAND_28_NOV = re.compile(r"Stand van 28 nov (2026 )?14:32\.")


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
    expect(
        dialog.get_by_text(
            "iPad krijgt geen nieuwe kopie meer en kan daarna niets meer toevoegen.", exact=False
        )
    ).to_be_visible()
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
    expect(page.get_by_text(STAND_28_NOV)).to_be_visible()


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

    expect(page.get_by_text(STAND_28_NOV)).to_be_visible()
    expect(
        page.get_by_text(
            "Bewerken, een creditnota of een betaling doe je op je hoofdapparaat, Huismus thuis."
        )
    ).to_be_visible()
    for name in ("Creditnota maken…", "Toch bewerken…", "Betaling registreren"):
        expect(page.get_by_role("button", name=name)).to_have_count(0)
        expect(page.get_by_role("link", name=name)).to_have_count(0)
    # Mailen goes to the main device as an item (step 5c).
    expect(page.get_by_role("link", name="Mailen")).to_be_visible()
    expect(page.locator(".sidebar").get_by_role("link", name="Importeren")).to_have_count(0)

    # Typed in by hand: the server says where to do it (a 403, on purpose).
    page.tolerate.append("status of 403")
    page.goto(page.base + f"/facturen/{invoice.pk}/creditnota/")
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
    waiting = _waiting_item(viewer.letter)
    main_pages = [
        "/",
        f"/instellingen/apparaten/onderweg/{waiting.item_id}/",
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
        "/uitgaven/",
        "/uitgaven/nieuw/",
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


def _waiting_item(letter: str):
    """Something of the road that waits on the main device (O07, O08)."""
    import uuid

    from huismus.devices import intake, items

    return intake.take_in(
        {
            "format": items.FORMAT,
            "id": str(uuid.uuid4()),
            "kind": items.EXPENSE,
            "letter": letter,
            "seq": 1,
            "made_at": "2026-11-30T14:05:00+01:00",
            "migrations": items._migrations(),
            items.EXPENSE: {
                "date": "2026-11-30",
                "supplier": "Shell Utrecht",
                "description": "",
                "paid_privately": False,
                "lines": [
                    {
                        "description": "",
                        "amount_cents": 8460,
                        "vat_info_cents": 1468,
                        "vat_rate": "21",
                        "category": "Brandstof die er niet is",
                        "new_category": False,
                    }
                ],
            },
            "files": [],
        }
    )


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


def test_on_the_road_an_expense_reaches_the_main_device_or_waits_there(app, cloud, tmp_path):
    """Step 5a (design O01, O04, O07, O08, H15): a viewer adds an expense
    with its receipt, it goes to the cloud, the main device takes it over;
    one that doesn't fit waits on the main device until Overnemen. The
    main device's rounds are run by hand, with this database as each in
    turn (as the test above)."""
    from io import BytesIO

    from PIL import Image

    from huismus.contacts.models import Contact
    from huismus.devices import intake, items, outbox
    from huismus.devices.models import RoadItem
    from huismus.expenses.models import Expense, ExpenseCategory

    page = app
    Contact.objects.create(company_name="Café De Zwaluw")
    ExpenseCategory.objects.create(name="Reiskosten")
    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    key = device_state.load().identity
    main_state = device_state.load()
    Device.objects.create(letter="B", name="iPad")
    store = FolderStore(cloud)
    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buffer, format="PNG")
    receipt = tmp_path / "bon-ns.png"
    receipt.write_bytes(buffer.getvalue())

    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(cloud),
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
            identity=key,
        )
    )
    try:
        page.goto(page.base + "/uitgaven/")
        page.get_by_role("link", name="Nieuwe uitgave").first.click()
        page.get_by_label("Datum").fill("2026-12-01")
        page.get_by_label("Leverancier").fill("NS")
        page.locator("[name=lines-0-amount_cents]").fill("23,40")
        page.locator("[name=lines-0-vat_info_cents]").fill("1,93")
        page.locator("[name=lines-0-vat_rate]").select_option("9")
        page.locator("input[role=combobox]").first.fill("reis")
        page.get_by_role("option", name="Reiskosten").click()
        page.set_input_files("input[name=receipt-file]", str(receipt))
        page.get_by_role("button", name="Opslaan").click()

        expect(page.get_by_role("heading", name="Uitgaven")).to_be_visible()
        row = page.locator("tr", has_text="NS")
        expect(row.locator(".onderweg")).to_be_visible()  # in the cloud or not yet
        outbox.upload(store, key, "B")
        page.reload()
        expect(row.get_by_text("Nog niet op je hoofdapparaat")).to_be_visible()
    finally:
        identity.become_unlinked()

    # The main device, with its own database: without the viewer's expense.
    device_state.save(main_state)
    for expense in Expense.objects.exclude(onderweg_id=None):
        expense.attachments.all().delete()
        expense.delete()
    assert intake.take_in_store(store, key) == 1
    page.goto(page.base + "/instellingen/apparaten/B/")
    deze_week = page.locator("#deze-week")
    expect(deze_week).to_contain_text("Uitgave NS · € 23,40")

    # One that doesn't fit: its category is gone here.
    item = items.decode(items.encode(outbox_item(store, key)))
    item["id"] = "11111111-2222-4333-8444-555555555555"
    item[items.EXPENSE]["supplier"] = "Shell Utrecht"
    item[items.EXPENSE]["lines"][0]["category"] = "Brandstof"
    item[items.EXPENSE]["lines"][0]["new_category"] = False
    assert intake.take_in(item).state == RoadItem.WAITING
    page.goto(page.base + "/")
    banner = page.locator("#niet-overgenomen-B")
    expect(banner).to_contain_text("1 ding van je iPad is niet overgenomen.")
    banner.click()
    waiting = page.locator("#niet-overgenomen + ul")
    expect(waiting).to_contain_text("De categorie Brandstof bestaat hier niet meer.")
    waiting.get_by_role("link").first.click()
    expect(page.get_by_text("bon-ns.png gaat mee.")).to_be_visible()
    page.locator("input[role=combobox]").first.fill("reis")
    page.get_by_role("option", name="Reiskosten").click()
    page.get_by_role("button", name="Opslaan").click()
    expect(page.get_by_text("Uitgave overgenomen.")).to_be_visible()
    expect(page.locator(".receipt .r-name")).to_have_text("bon-ns.png")
    page.goto(page.base + "/")
    expect(page.get_by_text("niet overgenomen")).to_have_count(0)


def outbox_item(store, key) -> dict:
    """The item the viewer put in the store."""
    from huismus.devices import items

    name = items.parse_name(store.names("B/uit")[0])
    return items.open_sealed(key, store.get(name.path("B"), items.MAX_ITEM))


def test_on_the_road_a_customer_with_hours_and_a_trip_reach_the_main_device(app, cloud):
    """Step 5b: a viewer adds a customer, hours for him and a trip with the
    ordinary forms; the main device takes them over, the customer first,
    and its page shows each. As the test above, the main device's round
    by hand with this database."""
    from huismus.contacts.models import Contact
    from huismus.devices import intake
    from huismus.hours.models import TimeEntry
    from huismus.mileage.models import Trip

    page = app
    Contact.objects.create(company_name="Café De Zwaluw")
    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    key = device_state.load().identity
    main_state = device_state.load()
    Device.objects.create(letter="B", name="iPad")
    store = FolderStore(cloud)
    from huismus.devices import outbox

    outbox.clear()  # the data folder is shared with earlier tests on this worker

    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(cloud),
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
            identity=key,
        )
    )
    try:
        page.goto(page.base + "/contacten/")
        page.get_by_role("link", name="Nieuwe klant").first.click()
        expect(page.get_by_text("Laat je het leeg, dan krijgt deze klant")).to_be_visible()
        page.get_by_label("Bedrijfsnaam").fill("Bakkerij Jansen")
        page.get_by_role("button", name="Opslaan").click()
        expect(page.get_by_role("heading", name="Klanten")).to_be_visible()
        expect(page.locator("tr", has_text="Bakkerij Jansen").locator(".onderweg")).to_be_visible()

        page.goto(page.base + "/uren/")
        page.locator("#id_contact").select_option(label="Bakkerij Jansen")
        page.get_by_label("Uren", exact=True).fill("1,5")
        page.get_by_label("Tarief per uur").fill("90")
        page.get_by_role("button", name="Toevoegen").click()
        expect(page.locator("tr", has_text="Bakkerij Jansen").locator(".onderweg")).to_be_visible()
        expect(page.get_by_text("Factuur maken…")).to_have_count(0)

        page.goto(page.base + "/kilometers/")
        page.get_by_label("Van", exact=True).fill("Utrecht")
        page.get_by_label("Naar", exact=True).fill("Amersfoort")
        page.get_by_label("Doel").fill("Brood proeven")
        page.get_by_label("Kilometers").fill("23")
        page.get_by_role("button", name="Toevoegen").click()
        expect(page.locator("tr", has_text="Utrecht").locator(".onderweg")).to_be_visible()
        outbox.upload(store, key, "B")  # if the round in the background didn't yet
        assert [entry["in_cloud"] for entry in outbox.entries()] == [True, True, True]
    finally:
        identity.become_unlinked()

    # The main device, with its own database: without what the viewer added.
    device_state.save(main_state)
    TimeEntry.objects.all().delete()
    Trip.objects.all().delete()
    Contact.objects.exclude(onderweg_id=None).delete()
    assert intake.take_in_store(store, key) == 3
    entry = TimeEntry.objects.get()
    assert (entry.contact.company_name, entry.amount_cents) == ("Bakkerij Jansen", 13500)
    page.goto(page.base + "/instellingen/apparaten/B/")
    deze_week = page.locator("#deze-week")
    expect(deze_week).to_contain_text("Klant Bakkerij Jansen")
    expect(deze_week).to_contain_text("Uren Bakkerij Jansen · 1,5 uur")
    expect(deze_week).to_contain_text("Rit Utrecht")
    expect(deze_week).to_contain_text("Amersfoort · 23 km")
    deze_week.get_by_role("link", name="Klant Bakkerij Jansen").click()
    expect(page.get_by_role("heading", name="Bakkerij Jansen")).to_be_visible()


def test_on_the_road_an_invoice_is_issued_as_b_and_taken_in_as_it_was(app, cloud):
    """Step 5c: on a viewer a new invoice is a draft "Alleen op dit
    apparaat"; Uitgeven gives it the number of this device's series (O02),
    and the page shows it with its state and Mailen. The main device takes
    it in with that number, as it was; its page H15 says so."""
    from datetime import date

    from huismus.contacts.models import Contact
    from huismus.devices import intake, outbox
    from tests.support import clean_up_issued_documents_for_flush

    page = app
    year = date.today().year
    Contact.objects.create(company_name="Café De Zwaluw", customer_number="7")
    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    key = device_state.load().identity
    main_state = device_state.load()
    Device.objects.create(letter="B", name="iPad")
    store = FolderStore(cloud)
    outbox.clear()  # the data folder is shared with earlier tests on this worker

    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(cloud),
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
            identity=key,
        )
    )
    try:
        page.goto(page.base + "/facturen/")
        page.get_by_role("link", name="Nieuwe factuur").first.click()
        picker = page.locator("input[role=combobox]")
        picker.fill("Zwaluw")
        picker.press("Enter")
        line = page.locator("[data-formset-forms=lines] .line").first
        line.locator("textarea[name$=-description]").fill("Fotografie interieur")
        line.locator("input[name$=-unit_price_cents]").fill("400")
        page.get_by_role("button", name="Concept opslaan").click()
        expect(page.locator(".page-head .onderweg")).to_have_text("Alleen op dit apparaat")

        expect(page.locator(".htmx-request")).to_have_count(0)
        page.get_by_role("button", name="Uitgeven…").click()
        dialog = page.locator("#uitgeven")
        expect(dialog).to_contain_text("Nummer uit de reeks van dit apparaat (B)")
        dialog.get_by_role("button", name=f"Uitgeven als B-{year}-").click()
        expect(page.get_by_role("heading", name=f"Factuur B-{year}-")).to_be_visible()
        expect(page.locator(".page-head .onderweg")).to_be_visible()
        expect(page.get_by_role("link", name="Mailen")).to_be_visible()
        outbox.upload(store, key, "B")  # if the round in the background didn't yet
        assert [entry["in_cloud"] for entry in outbox.entries()] == [True]
    finally:
        identity.become_unlinked()

    # The main device, with its own database: without what the viewer made.
    device_state.save(main_state)
    clean_up_issued_documents_for_flush()
    assert intake.take_in_store(store, key) == 1
    taken = Document.objects.get()
    assert (taken.status, taken.total_cents) == ("issued", 48400)
    assert taken.number.startswith(f"B-{year}-")
    assert taken.primary_original_pdf() is not None
    page.goto(page.base + "/instellingen/apparaten/B/")
    deze_week = page.locator("#deze-week")
    expect(deze_week).to_contain_text(f"Factuur {taken.number} · Café De Zwaluw")
    deze_week.get_by_role("link", name=f"Factuur {taken.number}").click()
    expect(page.get_by_role("heading", name=f"Factuur {taken.number}")).to_be_visible()


def test_without_files_the_main_device_makes_the_pdf_and_mails(app, cloud, settings):
    """Step 6b (design ronde-74-ipad): on a viewer that makes no files (the
    app for iPhone and iPad) Uitgeven says who makes the PDF (P01), the page
    has no PDF button but the sentence (P02), and Mailen becomes a request
    (P03, P04). The main device takes in both, mails with the PDF from the
    snapshots, and puts that PDF in the copy."""
    from datetime import date

    from django.core import mail

    from huismus.business import smtp
    from huismus.business.models import Settings
    from huismus.contacts.models import Contact
    from huismus.devices import copy_pdfs, intake, outbox
    from tests.support import clean_up_issued_documents_for_flush

    page = app
    year = date.today().year
    Contact.objects.create(
        company_name="Café De Zwaluw", customer_number="7", email="sanne@example.invalid"
    )
    business = Settings.load()
    business.business_name = "Studio Mus"
    business.smtp_provider, business.smtp_host = "gmail", "smtp.gmail.com"
    business.smtp_username = "mus@example.invalid"
    business.save()
    smtp.set_password("geheim")
    cloud_backups.use_code(RECOVERY_CODE)
    sync.turn_on(FOLDER, str(cloud))
    key = device_state.load().identity
    main_state = device_state.load()
    Device.objects.create(letter="B", name="iPad")
    store = FolderStore(cloud)
    outbox.clear()

    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(cloud),
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
            identity=key,
        )
    )
    settings.HUISMUS_MAKES_PDF = False
    settings.HUISMUS_MAKES_FILES = False
    try:
        page.goto(page.base + "/facturen/")
        page.get_by_role("link", name="Nieuwe factuur").first.click()
        picker = page.locator("input[role=combobox]")
        picker.fill("Zwaluw")
        picker.press("Enter")
        line = page.locator("[data-formset-forms=lines] .line").first
        line.locator("textarea[name$=-description]").fill("Fotografie interieur")
        line.locator("input[name$=-unit_price_cents]").fill("400")
        page.get_by_role("button", name="Concept opslaan").click()
        # The saved draft's page, before Uitgeven (CI: clicked during the
        # navigation, the dialog of the page before opened).
        expect(page.locator(".page-head .onderweg")).to_have_text("Alleen op dit apparaat")
        expect(page.locator(".htmx-request")).to_have_count(0)
        page.get_by_role("button", name="Uitgeven…").click()
        dialog = page.locator("#uitgeven")
        expect(dialog).to_contain_text(
            "De pdf maakt je hoofdapparaat, Huismus thuis. Mailen kan daarna."
        )
        dialog.get_by_role("button", name=f"Uitgeven als B-{year}-").click()
        expect(page.get_by_role("heading", name=f"Factuur B-{year}-")).to_be_visible()
        expect(page.locator("#pdf-thuis")).to_have_text(
            "De pdf maakt je hoofdapparaat, Huismus thuis."
        )
        expect(page.get_by_role("link", name="PDF")).to_have_count(0)

        page.get_by_role("link", name="Mailen").click()
        expect(page.locator(".hint-banner").last).to_contain_text(
            "Je hoofdapparaat, Huismus thuis, maakt de pdf en verstuurt deze mail."
        )
        page.get_by_role("button", name="Versturen").click()
        expect(page.locator("#mail-gevraagd")).to_be_visible()
        expect(page.get_by_role("link", name="Mailen")).to_have_count(0)
        # On a phone the icon stays beside its sentence, not above it (it wrapped).
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator(".tabbar")).to_be_visible()
        for line in ("#mail-gevraagd", "#pdf-thuis"):
            beside = page.locator(line).evaluate(
                """p => {
                    const icon = p.querySelector("svg").getBoundingClientRect();
                    const text = p.querySelector("span").getBoundingClientRect();
                    return [icon.bottom > text.top, icon.top, icon.bottom, text.top];
                }"""
            )
            assert beside[0], (line, beside)
        assert mail.outbox == []
        outbox.upload(store, key, "B")
    finally:
        identity.become_unlinked()
        settings.HUISMUS_MAKES_PDF = True
        settings.HUISMUS_MAKES_FILES = True

    # The main device, with its own database: it takes both in, and mails.
    device_state.save(main_state)
    copy_pdfs.remember_viewers({"B"})
    clean_up_issued_documents_for_flush()
    assert intake.take_in_store(store, key) == 2
    taken = Document.objects.get()
    assert taken.number.startswith(f"B-{year}-") and not taken.attachments.exists()
    [log] = taken.emails.all()
    assert log.succeeded and log.to == "sanne@example.invalid"
    [sent] = mail.outbox
    assert sent.attachments[0][1].startswith(b"%PDF")
    assert copy_pdfs.make_missing() == 1
    assert list(copy_pdfs.files()) == [f"{copy_pdfs.FOLDER}/{copy_pdfs.name_for(taken)}"]
