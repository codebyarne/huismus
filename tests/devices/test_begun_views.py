# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Beginning on your phone, the pages (issue #74, step 6e; design
docs/design/ronde-74-telefoon/, T01 to T09; product-owner agent
2026-12-06)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone, translation

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.devices import identity, intake, items, outbox
from huismus.devices.models import Device, RoadItem
from huismus.devices.places import PLACE
from huismus.devices.store import FOLDER
from tests.business.test_views import _login
from tests.devices.test_viewer import RECOVERY_CODE, cloud, main_copy  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db

ANSWERS = {"business_name": "Studio Mus", "vat": "kor", "shows": ["show_quotes", "show_hours"]}


@pytest.fixture
def app(client, data_dir, settings):
    """The app for iPhone and iPad at its first start."""
    settings.IOS = True
    settings.HUISMUS_MAKES_FILES = False
    settings.HUISMUS_OWN_AGE = True
    _login(client)
    return client


@pytest.fixture
def begun(app):
    response = app.post(reverse("devices:begin"), ANSWERS)
    assert response.url == reverse("home")
    return app


# -- T01, T02 -------------------------------------------------------------------------


def test_t02_the_questions_without_the_menu(app):
    page = app.get(reverse("devices:begin")).content.decode()

    assert "Eerst een paar vragen" in page
    assert (
        "Tot je je computer koppelt, staat alles alleen op dit apparaat en niet in iCloud." in page
    )
    assert 'class="tabbar"' not in page
    # Offertes and Uitgaven on, as at home.
    assert 'value="show_quotes" checked' in page and 'value="show_expenses" checked' in page
    assert 'value="show_hours" checked' not in page
    # Only the Opslaan of T02 begins.
    assert not identity.has_begun()


def test_t02_saves_the_answers_and_begins(begun):
    settings = Settings.load()
    assert identity.has_begun()
    assert settings.business_name == "Studio Mus"
    assert settings.kor_enabled and settings.kor_text.strip()
    assert (settings.show_quotes, settings.show_expenses, settings.show_hours) == (
        True,
        False,
        True,
    )


def test_t02_without_a_name(app):
    page = app.post(reverse("devices:begin"), {**ANSWERS, "business_name": ""}).content.decode()

    assert "Vul dit in." in page
    assert not identity.has_begun()


def test_weet_ik_nog_niet_is_kept(app):
    app.post(reverse("devices:begin"), {**ANSWERS, "vat": "later"})

    assert outbox.answered_later()
    page = app.get(reverse("devices:begin")).content.decode()
    import re

    assert re.search(r'value="later"[^>]*checked', page)


def test_not_outside_the_app(client, data_dir, settings):
    settings.HUISMUS_MAKES_FILES = False
    _login(client)

    assert client.get(reverse("devices:begin")).status_code == 404


def test_not_on_a_linked_viewer(app):
    identity.become_viewer("B")

    assert app.get(reverse("devices:begin")).status_code in (302, 403)
    assert not identity.has_begun()


# -- T03, T04, T05, T09 ---------------------------------------------------------------


def test_t03_the_overview_with_the_bar_also_empty(begun):
    page = begun.get(reverse("home")).content.decode()

    assert 'id="koppelen-app"' not in page
    assert "Welkom bij Huismus" not in page
    # A space before the link, also where .spacer is hidden on a phone.
    assert "Alles staat alleen op dit apparaat.</span> <span" in page
    assert reverse("devices:to_computer") in page
    assert "Je eerste factuur geef je uit op je computer" in page


def test_t03_what_you_add_is_only_here(begun):
    contact = Contact.objects.create(company_name="Bakkerij Zoet")
    outbox.add_contact(contact)

    page = begun.get(reverse("contacts:list")).content.decode()

    assert "Alleen op dit apparaat" in page


def test_what_needs_a_main_device_goes_to_t05(begun):
    response = begun.get(reverse("documents:article_list"))

    assert response.status_code == 302 and response.url == reverse("devices:to_computer")


def test_t04_a_draft_says_why_it_isnt_issued(begun):
    from huismus.documents.models import Document

    contact = Contact.objects.create(company_name="Bakkerij Zoet")
    draft = Document.objects.create(
        kind="invoice",
        status="draft",
        contact=contact,
        onderweg_id="9d3c1f43-0e8f-4c9d-8a43-1d1f6f0f8c21",
    )

    page = begun.get(reverse("documents:edit", args=[draft.pk])).content.decode()

    assert "Uitgeven kan zodra je computer je hoofdapparaat is." in page
    response = begun.post(reverse("documents:issue", args=[draft.pk]))
    draft.refresh_from_db()
    assert draft.status == "draft" and not draft.number
    assert response.status_code in (200, 302)


def test_t05_the_link_to_the_install_page(begun):
    page = begun.get(reverse("devices:to_computer")).content.decode()

    assert 'data-share-link="https://mijnhuismus.nl/installeren/"' in page
    assert 'href="https://mijnhuismus.nl/installeren/"' in page
    assert "Kies daar bij de eerste start “Ik ben op mijn iPhone of iPad begonnen”." in page
    assert reverse("devices:pair") in page
    with translation.override("en"):
        page = begun.get(reverse("devices:to_computer"), HTTP_ACCEPT_LANGUAGE="en").content.decode()
    assert "https://mijnhuismus.nl/en/install/" in page


def test_t09_settings_before_linking(begun):
    page = begun.get(reverse("business:overview")).content.decode()

    assert "Alleen op dit apparaat" in page and reverse("devices:to_computer") in page
    assert "Je antwoorden" in page and "Studio Mus" in page
    assert "Nee, ik gebruik de KOR" in page
    assert reverse("devices:begin") in page
    assert "Dit apparaat ontkoppelen" not in page


@pytest.mark.parametrize("name", ["devices:unlink_self", "devices:relink"])
def test_nothing_to_unlink_or_empty_on_a_phone_that_began(begun, name):
    contact = Contact.objects.create(company_name="Bakkerij Zoet")

    assert begun.post(reverse(name)).url == reverse("home")
    assert identity.has_begun() and Contact.objects.filter(pk=contact.pk).exists()


def test_linking_is_open_with_what_it_added(begun):
    Contact.objects.create(company_name="Bakkerij Zoet")

    assert begun.get(reverse("devices:pair")).status_code == 200


# -- Linking the phone ----------------------------------------------------------------


def _link(client, cloud):  # noqa: F811
    session = client.session
    session[PLACE] = {"place": FOLDER, "folder": str(cloud)}
    session.save()


def test_linking_gives_the_letter_and_the_answers_go_first(cloud, main_copy, begun):  # noqa: F811
    contact = Contact.objects.create(company_name="Bakkerij Zoet")
    outbox.add_contact(contact)
    _link(begun, cloud)

    response = begun.post(
        reverse("devices:pair_code"), {"link_code": main_copy, "recovery_code": RECOVERY_CODE}
    )

    assert response.status_code == 302, response.content.decode()[-3000:]
    assert response.url == reverse("devices:pair_fetch")
    assert identity.this_device_letter() == "B" and identity.was_begun()
    found = [outbox.load(entry) for entry in outbox.entries()]
    assert [item["kind"] for item in found] == [items.WELCOME, items.CONTACT]
    assert {item["letter"] for item in found} == {"B"}


def test_after_linking_with_an_empty_computer_no_welcome(begun):
    identity.become_viewer("B", begun=True)
    from huismus.devices import state as device_state

    device_state.update(first_done=True, main_name="Huismus thuis", place=FOLDER)

    page = begun.get(reverse("home")).content.decode()

    assert "Welkom bij Huismus" not in page
    assert reverse("onboarding_start") not in page


# -- T06 to T08, on the computer ------------------------------------------------------


@pytest.fixture
def computer(client, data_dir):
    _login(client)
    return client


def test_t06_the_third_way(computer):
    page = computer.get(reverse("home")).content.decode()

    assert "Ik ben op mijn iPhone of iPad begonnen" in page
    assert reverse("devices:from_phone") in page


def test_t07_the_computer_becomes_the_main_device_without_a_folder(computer):
    response = computer.get(reverse("devices:from_phone"))
    assert response.url == reverse("devices:add")

    page = computer.get(reverse("devices:add")).content.decode()

    assert "Deze computer wordt je hoofdapparaat." in page
    assert 'value="folder"' not in page
    assert "Kies Dropbox of WebDAV: de app kan niet in een map op je computer kijken." in page
    response = computer.post(reverse("devices:add"), {"place": "folder", "other_path": "/tmp"})
    assert response.status_code == 200


def test_t08_waits_for_the_answers(computer, monkeypatch):
    from huismus.devices import sync

    rounds = []
    monkeypatch.setattr(sync, "run_in_background", lambda work: rounds.append(work))
    Device.objects.create(letter="B", name="iPhone")

    page = computer.get(reverse("devices:from_phone")).content.decode()

    assert "Je antwoorden komen binnen…" in page
    assert page.count("De app is gekoppeld") == 2  # the title, and the tab's title
    assert "Zonder antwoorden verder" not in page
    assert 'hx-trigger="every 5s"' in page
    assert rounds == [sync.main_round]


def test_t08_after_two_minutes_it_keeps_looking(computer, monkeypatch):
    from huismus.devices import sync

    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    Device.objects.create(
        letter="B", name="iPhone", linked_at=timezone.now() - timedelta(minutes=3)
    )

    page = computer.get(reverse("devices:from_phone")).content.decode()

    assert "Je antwoorden zijn er nog niet. Open Huismus op je iPhone of iPad." in page
    assert "Zonder antwoorden verder" in page
    assert 'hx-trigger="every 5s"' in page


def _welcome(vat="kor"):
    from tests.devices.test_begun import _welcome as welcome

    return welcome(vat=vat)


def test_t08_then_the_welcome_questions_filled_in(computer):
    Device.objects.create(letter="B", name="iPhone")
    intake.take_in(_welcome(vat="later"))

    response = computer.get(reverse("devices:from_phone"))

    assert response.url == reverse("onboarding", args=["bedrijf"]) + "?kor=later"
    page = computer.get(response.url).content.decode()
    assert "Ingevuld met je antwoorden uit de app." in page
    assert 'value="Studio Mus"' in page


def test_t08_a_computer_with_a_business_keeps_it_and_says_nothing(computer):
    settings = Settings.load()
    settings.business_name = "Huismus thuis"
    settings.save()
    Device.objects.create(letter="B", name="iPhone")
    intake.take_in(_welcome())

    response = computer.get(reverse("devices:from_phone"))
    page = computer.get(response.url).content.decode()

    assert "Ingevuld met je antwoorden uit de app." not in page
    assert RoadItem.objects.get(kind=items.WELCOME).detail == ""


def test_a_kor_phone_on_a_computer_with_vat_waits_never_booked_without_vat(data_dir):
    # Product-owner agent 2026-12-06: an expense that doesn't fit the
    # computer's choice goes to O08, never silently without VAT.
    from tests.devices.test_onderweg import _item

    settings = Settings.load()
    settings.business_name = "Huismus thuis"
    settings.save()
    from huismus.expenses.models import ExpenseCategory

    ExpenseCategory.objects.get_or_create(name="Reiskosten")
    item = _item(
        lines=[
            {
                "description": "Trein",
                "amount_cents": 2340,
                "vat_info_cents": None,
                "vat_rate": "",
                "category": "Reiskosten",
                "new_category": False,
            }
        ]
    )

    row = intake.take_in(item)

    assert row.state == RoadItem.WAITING
