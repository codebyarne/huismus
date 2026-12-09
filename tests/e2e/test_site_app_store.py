# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The App Store on the site in a real browser (issue #74, step 6d-3; design
docs/design/ronde-74-appstore/). Chromium, Firefox and Safari's engine on a
computer, and a phone that isn't an iPhone, get the line under the download
buttons and not the badge on top: only Safari of iOS knows
-webkit-touch-callout (site.css), which no engine here emulates."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.core.management import call_command
from playwright.sync_api import expect

from huismus.core import help
from huismus.website import pages

APP = "https://apps.apple.com/nl/app/huismus/id0000000000"


@pytest.fixture(scope="module")
def site_base(tmp_path_factory):
    badges = tmp_path_factory.mktemp("badges")
    for language in help.LANGUAGES:
        (badges / f"app-store.{language}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40"/>', encoding="utf-8"
        )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pages, "APP_STORE_URL", APP)
        patch.setattr(pages, "APP_STORE_BADGES", badges)
        out = tmp_path_factory.mktemp("site")
        call_command("build_site", str(out))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.parametrize("width", [1280, 390])
def test_off_ios_the_line_shows_and_the_badge_on_top_does_not(page, site_base, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(site_base + "/")
    hero = page.locator(".hero")
    expect(hero.locator(".downloads-ios")).to_be_hidden()
    line = hero.locator(".downloads-app")
    expect(line).to_be_visible()
    expect(line.get_by_role("link", name="Huismus in de App Store")).to_have_attribute("href", APP)
    foot = page.locator("footer")
    expect(foot.get_by_role("link", name="App voor iPhone en iPad")).to_be_visible()


def test_installeren_shows_the_badge_as_a_third_route(page, site_base):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(site_base + "/installeren/")
    route = page.locator(".downloads-app-badge")
    badge = route.get_by_role("link", name="Download in de App Store")
    expect(badge).to_be_visible()
    expect(badge).to_have_attribute("href", APP)
    box = badge.bounding_box()
    assert box is not None and box["height"] >= 40
