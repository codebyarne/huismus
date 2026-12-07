# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Veelgestelde vragen on the site in a real browser: a question opens and
closes without a script, and a link to one question (/vragen/#faq-gratis)
opens that answer, so the owner can answer with one link (website.faq)."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.core.management import call_command
from playwright.sync_api import expect


@pytest.fixture(scope="module")
def site_base(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_a_question_opens_and_closes_without_a_script(page, site_base):
    page.goto(site_base + "/vragen/")
    answer = page.locator("#faq-bank")
    expect(answer).to_be_hidden()
    page.get_by_text("Is er een bankkoppeling?", exact=True).click()
    expect(answer).to_be_visible()
    page.get_by_text("Is er een bankkoppeling?", exact=True).click()
    expect(answer).to_be_hidden()


@pytest.mark.parametrize("address", ["/vragen/#faq-stoppen", "/en/questions/#faq-stoppen"])
def test_a_link_to_one_question_opens_its_answer_and_only_that(page, site_base, address):
    page.goto(site_base + address)
    expect(page.locator("#faq-stoppen")).to_be_visible()
    expect(page.locator("#faq-gratis")).to_be_hidden()
    expect(page.locator("#faq-stoppen")).to_be_in_viewport()


def test_on_a_phone_the_questions_and_the_foot_fit_the_screen(page, site_base):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(site_base + "/vragen/")
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    expect(page.locator(".foot-nav").get_by_text("Uitleg", exact=True)).to_be_visible()
