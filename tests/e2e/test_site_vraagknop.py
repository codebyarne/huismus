# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The button Stel een vraag on the site in a real browser: it opens the form
in a panel, as the feedback button of the app does, and sends it to the form
on arnekrijnsen.com (website.question). Nothing leaves this computer."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import pytest
from django.core.management import call_command
from playwright.sync_api import expect

from huismus.website import question


@pytest.fixture(scope="module")
def site_base(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.parametrize("width", [390, 1440])
@pytest.mark.parametrize(
    ("address", "language", "button", "message", "email", "send"),
    [
        ("/", "nl", "Stel een vraag", "Je vraag", "Je e-mailadres", "Versturen"),
        ("/en/", "en", "Ask a question", "Your question", "Your email address", "Send"),
    ],
)
def test_a_question_from_the_button_goes_to_the_form(
    page, site_base, width, address, language, button, message, email, send
):
    sent = []

    def answer(route):
        sent.append(parse_qs(route.request.post_data))
        route.fulfill(status=200, content_type="text/html", body="ok")

    page.route(question.ACTION_URL, answer)
    page.set_viewport_size({"width": width, "height": 844})
    page.goto(site_base + address)
    panel = page.get_by_role("dialog", name=button)
    expect(panel).to_be_hidden()
    page.get_by_role("button", name=button, exact=True).click()
    expect(panel).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    panel.get_by_label(message, exact=True).fill("Werkt het op een oude Mac?")
    panel.get_by_label(email, exact=True).fill("bezoeker@example.com")
    with page.expect_navigation(url=question.ACTION_URL):
        panel.get_by_role("button", name=send, exact=True).click()
    assert sent[0]["vraag"] == ["Werkt het op een oude Mac?"]
    assert sent[0]["email"] == ["bezoeker@example.com"]
    assert sent[0]["taal"] == [language]
    assert sent[0]["_wpcf7"] == [str(question.FORM_ID)]


def test_the_panel_closes_with_the_cross_and_with_escape(page, site_base):
    page.goto(site_base + "/")
    knop = page.get_by_role("button", name="Stel een vraag", exact=True)
    panel = page.get_by_role("dialog", name="Stel een vraag")
    knop.click()
    panel.get_by_role("button", name="Sluiten").click()
    expect(panel).to_be_hidden()
    knop.click()
    expect(panel).to_be_visible()
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()


def test_on_a_phone_the_button_leaves_the_foot_readable(page, site_base):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(site_base + "/")
    page.evaluate("window.scrollTo({top: document.body.scrollHeight, behavior: 'instant'})")
    text = page.locator(".foot-small").bounding_box()
    knop = page.locator(".site > .fb-knop").bounding_box()
    assert text["y"] + text["height"] <= knop["y"]
