# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad in the browser, with its settings (issue #74,
step 6c; design docs/design/ronde-74-ios/, product-owner agent 2026-12-06):
K00 and K01 at the first start, K10 with the version above the tab bar, in
both languages, at phone and iPad width. The app itself runs in the
simulator (.github/workflows/ios.yml); this is the same pages in a browser."""

import pytest
from playwright.sync_api import expect

from huismus.devices import identity
from huismus.devices import state as device_state
from tests.e2e.test_every_page import _data_texts, _dutch_ui_texts, _problems_on


def _data():
    """What the administration itself holds: may be any language."""
    return sorted(_data_texts(), key=len, reverse=True)


@pytest.fixture
def ios(settings):
    settings.IOS = True
    settings.HUISMUS_MAKES_FILES = False
    settings.HUISMUS_OWN_AGE = True


@pytest.mark.parametrize("width", [375, 1024])
def test_the_first_start_links_or_begins_here(app, ios, width):
    page = app
    page.set_viewport_size({"width": width, "height": 800})
    for language in ("en", "nl"):
        page.context.add_cookies([{"name": "django_language", "value": language, "url": page.base}])
        assert (
            _problems_on(page, "/", language, _dutch_ui_texts() if language == "en" else None, [])
            == []
        )
    page.goto(page.base + "/")
    expect(page.get_by_role("heading", name="Welkom bij Huismus")).to_be_visible()
    expect(page.locator(".tabbar")).to_have_count(0)
    expect(page.get_by_role("link", name="Hier beginnen")).to_be_visible()
    page.get_by_role("link", name="Koppelen met je hoofdapparaat").click()
    expect(page.get_by_role("heading", name="Koppelen met je hoofdapparaat")).to_be_visible()
    expect(page.locator("input[name=place]")).to_have_count(2)
    expect(page.locator("input[name=place][value=dropbox]")).to_be_checked()
    expect(page.get_by_text("Een map van je computer kan de app niet zien.")).to_be_visible()


def test_the_version_in_settings_is_above_the_tab_bar(app, ios, settings, tmp_path):
    """K10 at 375 px (product-owner agent 2026-12-06): the line with the
    version can be read, not behind the tab bar, also in English."""
    page = app
    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place="folder",
            folder=str(tmp_path / "Apparaten"),
            first_done=True,
            seq=1,
            copy_at="2026-11-28T14:32:00+01:00",
            main_name="Huismus thuis",
        )
    )
    try:
        page.set_viewport_size({"width": 375, "height": 700})
        for language, text in (
            ("nl", "voor iPhone en iPad. Bijwerken gaat via de App Store."),
            ("en", "for iPhone and iPad. Updates come through the App Store."),
        ):
            cookie = {"name": "django_language", "value": language, "url": page.base}
            page.context.add_cookies([cookie])
            path = "/instellingen/"
            page.goto(page.base + path)
            line = page.locator("#app-versie")
            expect(line).to_contain_text(text)
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            bottom = line.bounding_box()["y"] + line.bounding_box()["height"]
            tab_bar = page.locator(".tabbar").bounding_box()["y"]
            assert bottom <= tab_bar, (language, bottom, tab_bar)
            expect(page.locator("a[href='/instellingen/updates/']")).to_have_count(0)
        # Logbestand bewaren (owner, 2026-12-18): hidden in a browser,
        # shown where the app's bridge is, and it asks the app for the log.
        expect(page.locator("#logbestand")).to_be_hidden()
        page.add_init_script(
            "window.pywebview = {api: {save_log: () => { window.logAsked = true; }}};"
        )
        page.goto(page.base + "/instellingen/")
        page.get_by_role("button", name="Save log file").click()
        assert page.evaluate("window.logAsked") is True
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        row = page.locator("#logbestand").bounding_box()
        assert row["y"] + row["height"] <= page.locator(".tabbar").bounding_box()["y"]
    finally:
        identity.become_unlinked()


@pytest.mark.parametrize("width", [375, 1024])
def test_beginning_in_the_app_without_a_main_device(app, ios, width):
    """Step 6e (design T01 to T05, T09): Hier beginnen, the questions, an
    expense that stays on this device, a draft that can't be issued yet,
    and Zet Huismus op je computer. Every page in both languages without a
    known kind of UI bug; nothing behind the tab bar."""
    page = app
    page.set_viewport_size({"width": width, "height": 800})
    page.context.add_cookies([{"name": "django_language", "value": "nl", "url": page.base}])
    try:
        page.goto(page.base + "/")
        page.get_by_role("link", name="Hier beginnen").click()
        expect(page.get_by_role("heading", name="Eerst een paar vragen")).to_be_visible()
        page.get_by_label("Naam van je bedrijf").fill("")
        page.get_by_role("button", name="Beginnen").click()
        expect(page.get_by_text("Vul dit in.")).to_be_visible()
        page.get_by_label("Naam van je bedrijf").fill("Studio Mus")
        page.get_by_text("Nee, ik gebruik de KOR").click()
        page.get_by_role("button", name="Beginnen").click()

        bar = page.locator("#stand")
        expect(bar).to_contain_text(
            "Alles staat alleen op dit apparaat. Zet Huismus op je computer"
        )
        expect(page.get_by_text("Je eerste factuur geef je uit op je computer")).to_be_visible()

        from huismus.devices import outbox
        from tests.devices.test_onderweg import _expense_here

        outbox.add_expense(_expense_here())
        page.goto(page.base + "/uitgaven/")
        expect(page.get_by_text("Alleen op dit apparaat").first).to_be_visible()

        from datetime import date

        from huismus.contacts.models import Contact
        from tests.devices.test_begun import _phone_draft

        contact = Contact.objects.create(company_name="Bakkerij Zoet")
        outbox.add_contact(contact)
        draft = _phone_draft(contact)
        draft.issue_date = date.today()
        draft.save()

        page.goto(page.base + "/instellingen/")
        expect(page.get_by_text("Je antwoorden")).to_be_visible()
        # Nothing behind the tab bar on a phone (T04, T05, T09).
        for path, last in (
            ("/instellingen/", "#app-versie"),
            ("/beginnen/computer/", "main .card >> nth=-1"),
            (f"/facturen/{draft.pk}/", "#uitgeven-waarom"),
        ):
            page.goto(page.base + path)
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            if width < 600:
                box = page.locator(last).bounding_box()
                assert box["y"] + box["height"] <= page.locator(".tabbar").bounding_box()["y"], path
        expect(page.locator("#uitgeven-waarom")).to_contain_text(
            "Uitgeven kan zodra je computer je hoofdapparaat is."
        )
        page.goto(page.base + "/instellingen/")

        page.get_by_role("link", name="Zet Huismus op je computer").first.click()
        expect(page.get_by_role("heading", name="Zet Huismus op je computer")).to_be_visible()
        expect(page.get_by_role("link", name="https://mijnhuismus.nl/installeren/")).to_be_visible()

        for language in ("en", "nl"):
            cookie = {"name": "django_language", "value": language, "url": page.base}
            page.context.add_cookies([cookie])
            for path in (
                "/",
                "/beginnen/",
                "/beginnen/computer/",
                "/instellingen/",
                "/uitgaven/",
                f"/facturen/{draft.pk}/",
            ):
                dutch = _dutch_ui_texts() if language == "en" else None
                assert _problems_on(page, path, language, dutch, _data()) == [], (language, path)
    finally:
        identity.become_unlinked()


@pytest.mark.parametrize("width", [360, 1440])
def test_the_computer_begun_on_the_phone_has_no_known_kind_of_ui_bug(app, width):
    """Design T06 and T07 on the computer, in both languages."""
    page = app
    page.set_viewport_size({"width": width, "height": 800})
    for language in ("en", "nl"):
        page.context.add_cookies([{"name": "django_language", "value": language, "url": page.base}])
        dutch = _dutch_ui_texts() if language == "en" else None
        assert _problems_on(page, "/", language, dutch, _data()) == [], language
    page.goto(page.base + "/")
    page.get_by_role("link", name="Ik ben op mijn iPhone of iPad begonnen").click()
    expect(page.get_by_text("Deze computer wordt je hoofdapparaat.")).to_be_visible()
    expect(page.locator("input[name=place]")).to_have_count(2)
    assert _problems_on(page, "/instellingen/apparaten/toevoegen/", "nl", None, _data()) == []


@pytest.mark.parametrize("width", [360, 1440])
def test_t08_waits_and_fills_in_without_a_known_kind_of_ui_bug(app, width, monkeypatch):
    """Design T08 on the computer: waiting, after two minutes, and the
    welcome questions filled in, in both languages."""
    from datetime import timedelta

    from django.utils import timezone

    from huismus.devices import intake, sync
    from huismus.devices.models import Device
    from tests.devices.test_begun import _welcome

    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    page = app
    page.set_viewport_size({"width": width, "height": 800})
    phone = Device.objects.create(letter="B", name="iPhone")
    path = "/instellingen/apparaten/van-je-telefoon/"

    def check(language):
        page.context.add_cookies([{"name": "django_language", "value": language, "url": page.base}])
        dutch = _dutch_ui_texts() if language == "en" else None
        assert _problems_on(page, path, language, dutch, _data()) == [], (language, path)

    for language in ("en", "nl"):
        check(language)
    expect(page.get_by_text("Je antwoorden komen binnen…")).to_be_visible()
    Device.objects.filter(pk=phone.pk).update(linked_at=timezone.now() - timedelta(minutes=3))
    for language in ("en", "nl"):
        check(language)
    expect(page.get_by_role("link", name="Zonder antwoorden verder")).to_be_visible()

    from huismus.business.models import Settings

    Settings.objects.update(business_name="")  # a new administration
    intake.take_in(_welcome(vat="later"))
    page.goto(page.base + path)
    expect(page.get_by_text("Ingevuld met je antwoorden uit de app.")).to_be_visible()
    expect(page.get_by_label("Bedrijfsnaam")).to_have_value("Studio Mus")
    for language in ("en", "nl"):
        page.context.add_cookies([{"name": "django_language", "value": language, "url": page.base}])
        dutch = _dutch_ui_texts() if language == "en" else None
        for step in ("/welkom/bedrijf/?kor=later", "/welkom/werk/?kor=later"):
            assert _problems_on(page, step, language, dutch, _data()) == [], (language, step)


def test_a_chosen_receipt_comes_back_when_ios_reloads_the_page(app, ios, tmp_path):
    """TestFlight build 102 (#74 step 6d-3): right after the photo chooser
    iOS reloaded the app's page, the name of the photo went away and
    Opslaan saved the expense without it. Now the chosen file comes back
    after such a reload, and Opslaan saves it; once sent it is forgotten."""
    from io import BytesIO

    from PIL import Image

    from huismus.expenses.models import Expense

    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buffer, format="JPEG")
    photo = tmp_path / "IMG_0001.jpg"
    photo.write_bytes(buffer.getvalue())

    page = app
    page.set_viewport_size({"width": 375, "height": 800})
    page.context.add_cookies([{"name": "django_language", "value": "nl", "url": page.base}])
    try:
        page.goto(page.base + "/")
        page.get_by_role("link", name="Hier beginnen").click()
        page.get_by_label("Naam van je bedrijf").fill("Studio Mus")
        page.get_by_text("Nee, ik gebruik de KOR").click()
        page.get_by_role("button", name="Beginnen").click()
        expect(page.locator("#stand")).to_be_visible()

        page.goto(page.base + "/uitgaven/nieuw/")
        page.set_input_files("input[name=receipt-file]", str(photo))
        expect(page.locator("#gekozen-bonnetje")).to_have_text("IMG_0001.jpg")
        # What iOS did: the same page again, empty.
        page.wait_for_timeout(300)
        page.reload()
        expect(page.locator("#gekozen-bonnetje")).to_have_text("IMG_0001.jpg")
        page.get_by_label("Datum").fill("2026-03-01")
        page.get_by_label("Leverancier").fill("Bakkerij Zoet")
        page.locator("[name=lines-0-amount_cents]").fill("12,10")
        page.get_by_role("button", name="Opslaan").click()
        expect(page).to_have_url(page.base + "/uitgaven/")
        assert Expense.objects.get().attachments.count() == 1

        # Sent: a new expense starts without it.
        page.goto(page.base + "/uitgaven/nieuw/")
        page.wait_for_timeout(500)
        expect(page.locator("#gekozen-bonnetje")).to_have_text("")
    finally:
        identity.become_unlinked()
