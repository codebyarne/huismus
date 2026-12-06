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
from tests.e2e.test_every_page import _dutch_ui_texts, _problems_on


@pytest.fixture
def ios(settings):
    settings.IOS = True
    settings.HUISMUS_MAKES_FILES = False
    settings.HUISMUS_OWN_AGE = True


@pytest.mark.parametrize("width", [375, 1024])
def test_the_first_start_only_links(app, ios, width):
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
    expect(page.get_by_role("link", name="Zo begin je →")).to_have_attribute("target", "_blank")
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
    finally:
        identity.become_unlinked()
