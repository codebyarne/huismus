# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The comparison on the site's page Functies in a real browser: "Alleen de
verschillen" and, on a phone, picking one package to show next to Huismus.
The site has no script; both are radio buttons that CSS reads with :has()
(huismus/templates/site/site.css, "Functies")."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.core.management import call_command
from playwright.sync_api import expect

from huismus.core import site_compare


@pytest.fixture(scope="module")
def site_base(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def _same_rows():
    return [row for _section, rows in site_compare.SECTIONS for row in rows if row.same]


def test_only_the_differences_hides_what_every_package_does(page, site_base):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(site_base + "/functies/")
    compare = page.locator("#vergelijken")
    same = compare.locator("tr.is-same")
    expect(same).to_have_count(len(_same_rows()))
    expect(same.first).to_be_visible()
    expect(compare.locator(".fx-same")).to_be_hidden()

    compare.get_by_text("Alleen de verschillen", exact=True).click()
    for index in range(same.count()):
        expect(same.nth(index)).to_be_hidden()
    expect(compare.locator(".fx-same")).to_be_visible()
    expect(compare.locator(".fx-row-tag").first).to_be_visible()

    compare.get_by_text("Alles", exact=True).click()
    expect(same.first).to_be_visible()


def test_on_a_phone_you_pick_one_package_next_to_huismus(page, site_base):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(site_base + "/functies/")
    compare = page.locator("#vergelijken")
    head = compare.locator("thead")
    expect(head.get_by_text("Huismus", exact=True)).to_be_visible()
    expect(head.get_by_text("Moneybird", exact=True)).to_be_visible()
    expect(head.get_by_text("Jortt", exact=True)).to_be_hidden()

    compare.locator("label[for=pakket-3]").click()
    expect(head.get_by_text("Jortt", exact=True)).to_be_visible()
    expect(head.get_by_text("Moneybird", exact=True)).to_be_hidden()
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= 390
