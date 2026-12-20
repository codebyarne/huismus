# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where you get the app for iPhone and iPad, in the browser (issue #539;
design docs/design/ronde-539-app-store/): the QR code only on a wide screen
with a mouse, the badge everywhere, nothing to scroll sideways, a visible
focus ring in light and dark."""

import pytest
from playwright.sync_api import expect

from huismus.core import app_store
from tests.e2e.test_every_page import _data_texts, _dutch_ui_texts, _problems_on

APP = "https://apps.apple.com/nl/app/huismus/id0000000000"
FOLDER = ["Apps › Huismus › Apparaten", "/backups/Apparaten"]


@pytest.fixture
def with_link(app, monkeypatch):
    # The live server runs in this process: it reads the same module.
    monkeypatch.setattr(app_store, "URL", APP)
    return app


def _focus_ring(page, locator) -> str:
    """Tab until the locator has the focus; its outline as the browser draws it."""
    for _ in range(60):
        page.keyboard.press("Tab")
        if locator.evaluate("element => element === document.activeElement"):
            return locator.evaluate("element => getComputedStyle(element).outlineStyle")
    raise AssertionError("never reached with Tab")


def test_wide_with_a_mouse_the_qr_code_and_the_badge(with_link):
    page = with_link
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(page.base + "/instellingen/apparaten/")

    block = page.locator("#app-store")
    expect(block.get_by_role("heading", name="Huismus voor iPhone en iPad")).to_be_visible()
    expect(block.locator(".qr-code svg")).to_be_visible()
    expect(block.get_by_text("Scan met de camera van je iPhone of iPad.")).to_be_visible()
    badge = block.get_by_role("link", name="Download in de App Store")
    expect(badge).to_be_visible()
    expect(badge).to_have_attribute("href", APP)
    expect(badge).to_have_attribute("target", "_blank")
    assert badge.locator("img").bounding_box()["height"] >= 40
    assert _focus_ring(page, badge) != "none"


def test_on_a_phone_only_the_badge(with_link):
    page = with_link
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto(page.base + "/instellingen/apparaten/")

    block = page.locator("#app-store")
    expect(block.get_by_role("link", name="Download in de App Store")).to_be_visible()
    expect(block.locator(".qr-code")).to_be_hidden()
    expect(block.get_by_text("Scan met de camera van je iPhone of iPad.")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_on_an_ipad_in_the_browser_only_the_badge(browser, live_server, with_link):
    # A wide touch screen can't scan itself: no QR code there either.
    context = browser.new_context(
        viewport={"width": 1180, "height": 820},
        has_touch=True,
        is_mobile=True,
        locale="nl-NL",
        storage_state=with_link.context.storage_state(),
    )
    page = context.new_page()
    page.goto(with_link.base + "/instellingen/apparaten/")
    expect(page.locator("#app-store").get_by_role("link")).to_be_visible()
    expect(page.locator("#app-store .qr-code")).to_be_hidden()
    context.close()


def test_in_dark_the_qr_code_stays_on_white_and_the_focus_shows(with_link):
    page = with_link
    page.emulate_media(color_scheme="dark")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(page.base + "/instellingen/apparaten/")

    code = page.locator("#app-store .qr-code")
    assert code.evaluate("element => getComputedStyle(element).backgroundColor") == (
        "rgb(255, 255, 255)"
    )
    assert _focus_ring(page, page.locator("#app-store .app-store-badge")) != "none"


def test_step_one_has_the_line_and_its_link_shows_the_focus(with_link):
    page = with_link
    page.goto(page.base + "/instellingen/apparaten/toevoegen/")

    line = page.locator("#app-store-regel")
    expect(line).to_contain_text("Nog geen app op je iPhone of iPad?")
    link = line.get_by_role("link", name="Huismus in de App Store →")
    expect(link).to_have_attribute("href", APP)
    assert _focus_ring(page, link) != "none"


@pytest.mark.parametrize("width", [360, 1024, 1440])
def test_both_pages_in_both_languages_and_three_widths(with_link, width):
    page = with_link
    page.set_viewport_size({"width": width, "height": 800})
    dutch = _dutch_ui_texts()
    data = sorted([*_data_texts(), *FOLDER], key=len, reverse=True)
    found = []
    for language in ["nl", "en"]:
        page.context.add_cookies([{"name": "django_language", "value": language, "url": page.base}])
        for path in ["/instellingen/apparaten/", "/instellingen/apparaten/toevoegen/"]:
            check = dutch if language == "en" else []
            for problem in _problems_on(page, path, language, check, data):
                found.append(f"{language} {path} @ {width}px — {problem}")
    assert not found, "\n".join(found)


# The notice on the overview (B01 to B06, product-owner agent 2026-12-19).
NOTICE = "Huismus is er ook voor iPhone en iPad."


@pytest.fixture
def overview(with_link, contact):
    # A customer: the overview, not the welcome of a new administration.
    return with_link


def test_the_notice_goes_to_apparaten_and_closes_for_good(overview):
    page = overview
    page.goto(page.base + "/")
    notice = page.locator("#app-store-melding")
    expect(notice).to_contain_text(NOTICE)

    notice.get_by_role("link", name="Bekijken →").click()
    expect(page.get_by_role("heading", name="Apparaten", exact=True)).to_be_visible()
    # Opening Apparaten doesn't close it: only the button and linking do.
    page.goto(page.base + "/")
    expect(page.locator("#app-store-melding")).to_be_visible()

    page.locator("#app-store-melding").get_by_role("button", name="Sluiten").click()
    expect(page.locator("#app-store-melding")).to_have_count(0)
    page.reload()
    expect(page.get_by_text(NOTICE)).to_have_count(0)


def test_the_notice_closes_without_javascript(browser, overview):
    context = browser.new_context(
        java_script_enabled=False,
        locale="nl-NL",
        storage_state=overview.context.storage_state(),
    )
    page = context.new_page()
    page.goto(overview.base + "/")
    page.locator("#app-store-melding").get_by_role("button", name="Sluiten").click()
    page.wait_for_url(overview.base + "/")
    expect(page.get_by_text(NOTICE)).to_have_count(0)
    context.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_notice_on_a_phone_and_its_focus(overview, scheme):
    page = overview
    page.emulate_media(color_scheme=scheme)
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto(page.base + "/")

    notice = page.locator("#app-store-melding")
    expect(notice).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    button = notice.get_by_role("button", name="Sluiten")
    box = button.bounding_box()
    assert box["width"] >= 44 and box["height"] >= 44
    assert _focus_ring(page, notice.get_by_role("link", name="Bekijken →")) != "none"
    page.keyboard.press("Tab")
    assert button.evaluate("element => element === document.activeElement")
    assert button.evaluate("element => getComputedStyle(element).boxShadow") != "none" or (
        button.evaluate("element => getComputedStyle(element).outlineStyle") != "none"
    )


def test_the_notice_in_english(overview):
    page = overview
    page.context.add_cookies([{"name": "django_language", "value": "en", "url": page.base}])
    page.goto(page.base + "/")
    notice = page.locator("#app-store-melding")
    expect(notice).to_contain_text("Huismus is also on iPhone and iPad.")
    expect(notice.get_by_role("link", name="Take a look →")).to_be_visible()
    expect(notice.get_by_role("button", name="Close")).to_be_visible()
