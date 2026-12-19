# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The notice "Huismus is er ook voor iPhone en iPad" on the overview (issue
#539; product-owner agent 2026-12-19; design docs/design/ronde-539-app-store/
B01 to B06): only once Apple approved the app, on a main device with nothing
linked, not with the sample data, never in the app itself, and gone for good
once closed."""

from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from huismus.contacts.models import Contact
from huismus.core import app_store
from huismus.core.models import UserPreferences
from huismus.devices import state as device_state

pytestmark = pytest.mark.django_db

APP = "https://apps.apple.com/nl/app/huismus/id0000000000"
NOTICE = "Huismus is er ook voor iPhone en iPad."


@pytest.fixture
def client_in(client, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user(username="pi", password="s3cret-pass")
    client.login(username="pi", password="s3cret-pass")
    return client


@pytest.fixture
def with_link(monkeypatch):
    monkeypatch.setattr(app_store, "URL", APP)


def _overview(client) -> str:
    # One customer: the overview, not the welcome of a new administration.
    Contact.objects.get_or_create(company_name="Klant BV")
    return client.get("/").content.decode()


def test_with_the_link_and_nothing_linked_the_overview_says_so(client_in, with_link):
    page = _overview(client_in)

    assert 'id="app-store-melding"' in page and NOTICE in page
    # Bekijken goes to Apparaten, where the badge and the QR code are.
    assert f'href="{reverse("devices:index")}">Bekijken →</a>' in page
    assert 'aria-label="Sluiten"' in page


def test_without_the_link_nothing(client_in):
    assert app_store.URL == ""
    assert NOTICE not in _overview(client_in)


def test_not_once_apparaten_is_on(client_in, with_link):
    device_state.update(place="folder")

    assert NOTICE not in _overview(client_in)


def test_not_on_a_viewer(client_in, with_link):
    with patch("huismus.devices.identity.is_viewer", return_value=True):
        assert NOTICE not in _overview(client_in)


def test_never_in_the_app_for_iphone_and_ipad(client_in, with_link, settings):
    settings.IOS = True
    try:
        page = _overview(client_in)
    finally:
        settings.IOS = False
    assert NOTICE not in page


def test_not_with_the_sample_data(client_in, with_link):
    with patch("huismus.overview.sample_data.in_use", return_value=True):
        assert NOTICE not in _overview(client_in)


def test_not_on_the_welcome_of_a_new_administration(client_in, with_link):
    page = client_in.get("/").content.decode()

    assert "Welkom bij Huismus" in page and NOTICE not in page


def test_closing_it_is_for_good(client_in, with_link):
    response = client_in.post(reverse("app_store_notice_closed"))

    assert response.status_code == 302 and response.url == reverse("home")
    assert NOTICE not in _overview(client_in)
    assert UserPreferences.objects.get().app_store_notice_closed


def test_closing_with_htmx_removes_only_the_notice(client_in, with_link):
    response = client_in.post(reverse("app_store_notice_closed"), headers={"HX-Request": "true"})

    assert response.status_code == 200 and response.content == b""
    assert NOTICE not in _overview(client_in)


def test_closing_keeps_the_other_preferences(client_in, with_link):
    UserPreferences.objects.create(user=get_user_model().objects.get(), theme="dark")
    client_in.post(reverse("app_store_notice_closed"))

    assert UserPreferences.objects.get().theme == "dark"


def test_closing_needs_a_post(client_in):
    assert client_in.get(reverse("app_store_notice_closed")).status_code == 405


def test_in_english(client_in, with_link, settings):
    client_in.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
    page = _overview(client_in)

    assert "Huismus is also on iPhone and iPad." in page and "Take a look →" in page
