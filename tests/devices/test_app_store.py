# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where you get the app for iPhone and iPad, in Huismus on a computer (issue
#539; design docs/design/ronde-539-app-store/): nothing until
core.app_store.URL is filled in, then a block under the empty Apparaten and a
line on step 1 of Apparaat toevoegen. Never in the app itself."""

import pytest
import segno
from django.conf import settings
from django.urls import reverse

from huismus.core import app_store
from huismus.devices import begin_views, sync
from huismus.devices.store import FOLDER
from tests.devices.test_views import client_in, cloud, on

__all__ = ["client_in", "cloud", "on"]

pytestmark = pytest.mark.django_db

APP = "https://apps.apple.com/nl/app/huismus/id0000000000"


@pytest.fixture
def with_link(monkeypatch):
    monkeypatch.setattr(app_store, "URL", APP)


def _page(client, name) -> str:
    return client.get(reverse(name)).content.decode()


def test_without_a_link_apparaten_and_step_one_are_as_they_were(client_in):
    assert app_store.URL == ""
    for name in ("devices:index", "devices:add"):
        page = _page(client_in, name)
        assert "app-store" not in page and "apps.apple.com" not in page
        assert "iPhone en iPad" not in page


def test_the_empty_apparaten_shows_the_badge_and_a_qr_code_with_the_link(client_in, with_link):
    page = _page(client_in, "devices:index")

    assert 'id="app-store"' in page
    assert "Huismus voor iPhone en iPad" in page
    assert "Scan met de camera van je iPhone of iPad." in page
    assert f'href="{APP}" target="_blank" rel="noopener"' in page
    assert 'src="/static/core/app-store/app-store.en.svg" alt="Download in de App Store"' in page
    # The QR code is the same link, made here: no service outside Huismus.
    assert (
        segno.make(APP, error="m").svg_inline(
            scale=5, border=0, omitsize=True, dark="#0b2b2b", light="#fff"
        )
        in page
    )
    # Apparaat toevoegen stays the main button, above the block.
    assert page.index("btn btn-primary") < page.index('id="app-store"')


def test_in_english(client_in, with_link):
    client_in.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
    page = _page(client_in, "devices:index")

    assert "Huismus for iPhone and iPad" in page
    assert "Scan with the camera on your iPhone or iPad." in page
    assert 'alt="Download on the App Store"' in page
    page = _page(client_in, "devices:add")
    assert "No app on your iPhone or iPad yet?" in page and "Huismus on the App Store" in page


def test_nothing_once_a_device_is_linked(client_in, with_link, on):
    assert 'id="app-store"' not in _page(client_in, "devices:index")


def test_step_one_of_adding_a_device_has_the_line(client_in, with_link):
    page = _page(client_in, "devices:add")

    assert 'id="app-store-regel"' in page
    assert "Nog geen app op je iPhone of iPad?" in page
    assert f'<a href="{APP}" target="_blank" rel="noopener">Huismus in de App Store →</a>' in page


def test_not_for_a_computer_that_links_a_phone_that_began(client_in, with_link):
    session = client_in.session
    session[begin_views.FROM_PHONE] = True
    session.save()

    assert 'id="app-store-regel"' not in _page(client_in, "devices:add")


def test_not_on_the_link_code_page(client_in, with_link, cloud):
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round(force=True)

    assert "apps.apple.com" not in _page(client_in, "devices:link_code")


def test_never_in_the_app_for_iphone_and_ipad(settings, with_link):
    settings.IOS = True

    assert app_store.link_on_this_device() == ""
    settings.IOS = False
    assert app_store.link_on_this_device() == APP


def test_the_site_and_the_app_read_the_same_link(with_link):
    from huismus.website import pages

    assert pages._links("nl")["app_store_url"] == APP


def test_the_badge_is_a_static_file_of_the_app():
    # docs/site/ is not in the Docker image: the badge is with the app's own files.
    assert app_store.badge("en").is_file()
    # A language without its own badge gets the English one.
    assert app_store.badge("xx") == app_store.badge("en")
