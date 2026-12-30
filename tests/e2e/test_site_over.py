# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Over Huismus on the site in a real browser, at every kind of width. Between
a phone and a wide screen the menu once ran off the page (one item more), and
the cut-out photo of the maker hung above the edge it should stand on."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.core.management import call_command
from playwright.sync_api import expect

WIDTHS = (390, 768, 861, 900, 981, 1024, 1061, 1100, 1121, 1280, 1440)


@pytest.fixture(scope="module")
def site_base(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(out))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.parametrize("address", ["/", "/waarom/", "/en/", "/en/why/"])
def test_no_width_makes_the_page_scroll_sideways(page, site_base, address):
    page.goto(site_base + address)
    for width in WIDTHS:
        page.set_viewport_size({"width": width, "height": 900})
        page.wait_for_function(
            "width => document.documentElement.scrollWidth <= width", arg=width, timeout=5000
        )


def test_the_menu_in_a_row_has_room_to_spare(page, site_base):
    """It fitted by 10 pixels on one computer and not on another: a scrollbar
    or a slightly wider letter must fit too."""
    page.set_viewport_size({"width": 1121, "height": 900})
    page.goto(site_base + "/waarom/")
    expect(page.locator(".site-nav")).to_be_visible()
    room = page.evaluate(
        """() => document.querySelector(".site-nav").getBoundingClientRect().left
            - document.querySelector(".site-logo").getBoundingClientRect().right"""
    )
    assert room >= 50


@pytest.mark.parametrize(
    ("address", "card", "photo"),
    [("/waarom/", ".over-hero", ".over-portret-in img"), ("/", ".over-vlak", ".over-foto img")],
)
def test_the_maker_stands_on_the_edge_of_the_card(page, site_base, address, card, photo):
    page.goto(site_base + address)
    page.locator(photo).scroll_into_view_if_needed()
    for width in WIDTHS:
        page.set_viewport_size({"width": width, "height": 900})
        # The first frame after a resize still has half the old layout: wait
        # for it to settle. A photo that really hangs above the edge times out.
        page.wait_for_function(
            """([card, photo]) => document.querySelector(card).getBoundingClientRect().bottom
                - document.querySelector(photo).getBoundingClientRect().bottom <= 1""",
            arg=[card, photo],
            timeout=5000,
        )


def test_from_the_home_page_to_over_and_on_to_a_question(page, site_base):
    page.goto(site_base + "/")
    page.get_by_role("link", name="Lees waarom ik Huismus maak").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Hoi, ik ben Arne.")
    page.get_by_role("link", name="Stel me een vraag").click()
    expect(page).to_have_url(site_base + "/vraag/")
