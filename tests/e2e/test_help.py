# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hulp in a real browser (huismus-intern/besluiten.md 2026-10-31): reaching it from
the sidebar and the phone's Meer menu, and a link from a screen landing on
the right heading. The pages in both languages and at every width:
test_every_page.py."""

import re

import pytest
from playwright.sync_api import expect

from huismus.core import auto_backups

pytestmark = pytest.mark.django_db(transaction=True)


def test_help_from_the_sidebar(app):
    app.goto(app.base + "/")
    app.locator(".sidebar").get_by_role("link", name="Hulp").click()

    expect(app.locator("h1")).to_have_text("Hulp")
    group = app.locator(".help-group", has=app.get_by_role("heading", name="Factureren"))
    group.get_by_role("link", name="Mailen", exact=True).click()
    expect(app.locator("h1")).to_have_text("Mailen")
    expect(app.get_by_role("heading", name="Gmail")).to_be_visible()


def test_help_from_the_meer_menu_on_a_phone(app):
    app.set_viewport_size({"width": 390, "height": 844})
    app.goto(app.base + "/")
    app.locator(".tabbar").get_by_role("button", name="Meer").click()
    app.locator("#meer-menu").get_by_role("link", name="Hulp").click()

    expect(app.locator("h1")).to_have_text("Hulp")
    # A wide code block scrolls by itself, not the page.
    app.locator('label[for="help-open-6"]').click()
    app.locator("main").get_by_role("link", name="Back-ups", exact=True).click()
    expect(app.locator("pre").first).to_be_visible()
    assert app.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_how_to_link_a_folder_lands_on_its_heading(app, settings, tmp_path, monkeypatch):
    settings.DESKTOP = False
    monkeypatch.setattr(auto_backups, "LINKED_FOLDER", tmp_path / "niet-gekoppeld")
    monkeypatch.setattr(auto_backups, "MOUNTINFO", tmp_path / "geen-proc")

    app.goto(app.base + "/instellingen/back-ups/map/")
    app.locator("#map-koppelen").get_by_role("link", name="Zo werkt het →").click()

    expect(app).to_have_url(app.base + "/hulp/back-ups/#een-map-koppelen")
    heading = app.get_by_role("heading", name="Een map koppelen")
    expect(heading).to_be_in_viewport()


def test_searching_after_a_link_and_after_going_back(app):
    """The app swaps pages without loading them again (hx-boost): the search
    field has to work on each of them, and on one you return to."""
    app.goto(app.base + "/")
    app.locator(".sidebar").get_by_role("link", name="Hulp").click()
    expect(app.locator("h1")).to_have_text("Hulp")
    field = app.get_by_role("combobox")
    expect(field).to_be_visible()
    app.keyboard.press("/")
    expect(field).to_be_focused()
    app.keyboard.type("twee computers")
    expect(app.get_by_role("option").first.locator(".hit-title")).to_have_text("Apparaten")
    app.keyboard.press("Escape")

    app.locator("main").get_by_role("link", name="Mailen", exact=True).click()
    expect(app.locator("h1")).to_have_text("Mailen")
    field.fill("koppelcode")
    expect(app.get_by_role("option").first).to_be_visible()

    app.go_back()
    expect(app.locator("h1")).to_have_text("Hulp")
    expect(app.locator(".help-hits")).to_be_hidden()
    field.fill("back-up terugzetten")
    app.keyboard.press("Enter")
    expect(app).to_have_url(re.compile(r"/hulp/back-ups/#een-back-up-terugzetten$"))
    expect(app.locator("#een-back-up-terugzetten")).to_be_in_viewport()
    here = app.locator(".help-contents a[aria-current]")
    expect(here).to_have_text("Een back-up terugzetten")


def test_enter_before_the_search_file_is_there_still_brings_you_to_the_answer(app):
    held = []
    app.route("**/hulp/zoeken.json", lambda route: held.append(route))
    app.goto(app.base + "/hulp/")
    app.get_by_role("combobox").fill("back-up terugzetten")
    app.keyboard.press("Enter")
    expect(app.locator(".help-hits")).to_be_hidden()
    held[0].continue_()
    expect(app).to_have_url(re.compile(r"/hulp/back-ups/#een-back-up-terugzetten$"))


def test_nothing_found_leads_to_feedback(app):
    app.goto(app.base + "/hulp/back-ups/")
    app.get_by_role("combobox").fill("salarisstrook")
    expect(app.locator(".hit-count")).to_have_text("Niets gevonden voor “salarisstrook”.")
    app.get_by_role("link", name="Naar Feedback geven").click()
    expect(app.locator("h1")).to_have_text("Feedback geven")
    expect(app.locator("#vertel")).to_be_visible()


def test_results_on_a_phone_push_the_list_away(app):
    app.set_viewport_size({"width": 390, "height": 844})
    app.goto(app.base + "/hulp/")
    app.get_by_role("combobox").fill("bonnetje")
    expect(app.get_by_role("option").first).to_be_visible()
    expect(app.locator(".help-groups")).to_be_hidden()
    app.get_by_role("button", name="Wissen").click()
    expect(app.locator(".help-groups")).to_be_visible()


def test_results_beside_a_topic_stay_inside_the_window(app):
    for width in (761, 901, 1024, 1181, 1280, 1700):
        app.set_viewport_size({"width": width, "height": 800})
        app.goto(app.base + "/hulp/apparaten/")
        app.get_by_role("combobox").fill("koppelcode")
        expect(app.get_by_role("option").first).to_be_visible()
        box = app.locator(".help-hits").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width, width
        assert app.evaluate("document.documentElement.scrollWidth") <= width, width


def test_on_a_phone_a_heading_you_jump_to_is_below_the_bar(app):
    app.set_viewport_size({"width": 390, "height": 844})
    app.goto(app.base + "/hulp/apparaten/")
    app.locator(".help-fold summary").click()
    app.locator(".help-fold").get_by_role("link", name="Een apparaat koppelen").click()
    heading = app.locator("#een-apparaat-koppelen")
    expect(heading).to_be_in_viewport()
    bar = app.locator(".mtop").bounding_box()
    assert heading.bounding_box()["y"] >= bar["y"] + bar["height"]


def test_the_last_heading_is_marked_when_you_jump_to_it(app):
    app.set_viewport_size({"width": 1280, "height": 900})
    app.goto(app.base + "/hulp/apparaten/")
    contents = app.locator(".help-contents")
    contents.get_by_role("link").last.click()
    expect(contents.get_by_role("link").last).to_have_attribute("aria-current", "true")
