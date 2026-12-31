# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Searching and finding your way in Hulp on the site, in a real browser
(docs/design/ronde-hulp-op-de-site/)."""

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.test_site_vragen import site_base  # noqa: F401  (the built site, served)

# What users asked, in their own words, and the part that answers it.
QUESTIONS = [
    ("/hulp/", "twee computers", "Apparaten"),
    ("/hulp/", "backup terugzetten", "Een back-up terugzetten"),
    ("/hulp/", "artikel vrijgesteld", "Een artikel dat vrijgesteld is van btw"),
    ("/hulp/", "aanmaning", "Een herinnering sturen"),
    ("/hulp/", "hoe verwijder ik mijn laatste factuur", "Je laatste factuur verwijderen"),
    ("/en/help/", "restore a backup", "Restoring a backup"),
    ("/en/help/", "two computers", "Devices"),
    ("/en/help/", "reminder", "Sending a reminder"),
]


def _search(page, text):
    page.get_by_role("combobox").fill(text)


@pytest.mark.parametrize(("address", "typed", "answer"), QUESTIONS)
def test_a_question_in_your_own_words_finds_the_answer_first(
    page,
    site_base,  # noqa: F811
    address,
    typed,
    answer,
):
    page.goto(site_base + address)
    _search(page, typed)
    first = page.get_by_role("option").first
    expect(first.locator(".hit-title")).to_have_text(answer)
    expect(first).to_have_attribute("aria-selected", "true")


def test_slash_arrows_and_enter_bring_you_to_the_heading(page, site_base):  # noqa: F811
    page.goto(site_base + "/hulp/")
    page.keyboard.press("/")
    field = page.get_by_role("combobox")
    expect(field).to_be_focused()
    page.keyboard.type("back-up terugzetten")
    options = page.get_by_role("option")
    expect(options.first).to_be_visible()
    page.keyboard.press("ArrowDown")
    expect(options.nth(1)).to_have_attribute("aria-selected", "true")
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"/hulp/back-ups/#een-back-up-terugzetten$"))
    expect(page.locator("#een-back-up-terugzetten")).to_be_in_viewport()


def test_nothing_found_leads_to_a_question_and_escape_closes(page, site_base):  # noqa: F811
    page.goto(site_base + "/hulp/")
    _search(page, "<b>salarisstrook</b>")
    expect(page.locator(".hit-count")).to_contain_text("Niets gevonden voor “<b>salarisstrook")
    expect(page.locator(".hit-none a")).to_have_attribute("href", "/vraag/")
    page.keyboard.press("Escape")
    expect(page.locator(".help-hits")).to_be_hidden()


def test_a_topic_shows_where_you_are(page, site_base):  # noqa: F811
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(site_base + "/hulp/apparaten/#een-apparaat-koppelen")
    here = page.locator(".help-contents a[aria-current]")
    expect(here).to_have_text("Een apparaat koppelen")
    expect(page.locator(".help-topics a[aria-current]")).to_be_visible()


def test_on_a_phone_the_groups_fold_and_results_are_on_the_page(page, site_base):  # noqa: F811
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(site_base + "/hulp/")
    topic = page.get_by_role("link", name="Offertes", exact=True)
    expect(topic).to_be_hidden()
    page.locator('label[for="help-open-3"]').click()
    expect(topic).to_be_visible()
    _search(page, "offerte")
    expect(page.get_by_role("option").first).to_be_visible()
    expect(page.locator(".help-groups")).to_be_hidden()
    page.get_by_role("button", name="Wissen").click()
    expect(page.locator(".help-groups")).to_be_visible()


@pytest.mark.parametrize("width", [320, 390, 768, 901, 1000, 1280])
@pytest.mark.parametrize(
    "address", ["/hulp/", "/en/help/", "/en/help/docker/", "/hulp/kor-en-btw/"]
)
def test_nothing_scrolls_sideways_at_any_width(page, site_base, width, address):  # noqa: F811
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(site_base + address)
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_without_javascript_every_topic_is_there(browser, site_base):  # noqa: F811
    context = browser.new_context(java_script_enabled=False, locale="nl-NL")
    page = context.new_page()
    page.goto(site_base + "/hulp/")
    expect(page.get_by_role("combobox")).to_be_hidden()
    expect(page.get_by_role("link", name="Offertes", exact=True)).to_be_visible()
    context.close()
