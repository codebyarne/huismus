# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every page as the app for iPhone and iPad sees it, on a full
administration that began on the phone (owner, 2026-12-18: three bugs in one
day that only the app showed, BUGS-BY-HAND.md).

What the app does that a browser doesn't, and these tests copy:

- A new window is Safari, which can't open Huismus. The `app` fixture fails
  any test in iOS mode that opens one; here every link and button on every
  page that would open one is tapped.
- iOS may reload the page while its camera or photo picker is open (memory).
  A file chosen on a page must still be there after a reload, or it is gone
  without a word when you save.
"""

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from huismus.contacts.models import Contact
from huismus.core import ios_downloads
from huismus.demo.receipts import receipt_photo
from huismus.devices import identity
from tests.devices.test_begun import _phone_draft
from tests.e2e.test_every_page import _pages

WIDTHS = [390, 1024]
# What opens a new window in a browser: a link or a button with a target.
NEW_WINDOW = "a[target=_blank], button[formtarget=_blank], a[data-view-receipt]"


@pytest.fixture
def ios_app(app, history, settings, monkeypatch, tmp_path):
    settings.IOS = True
    settings.HUISMUS_MAKES_FILES = False
    settings.HUISMUS_OWN_AGE = True
    monkeypatch.setattr(ios_downloads, "folder", lambda: tmp_path / "delen")
    shown = []
    monkeypatch.setattr(ios_downloads, "_preview", lambda path: shown.append(path.name))
    monkeypatch.setattr(ios_downloads, "_share", lambda path, after: shown.append(path.name))
    identity.begin_here()
    # A draft invoice and quote made here: the drafts of the history are
    # home's, and can't be changed in the app.
    contact = Contact.objects.first()
    app.drafts = []
    for kind, where in (("invoice", "facturen"), ("quote", "offertes")):
        draft = _phone_draft(contact, kind)
        app.drafts.append(f"/{where}/{draft.pk}/")
    app.shown = shown
    try:
        yield app
    finally:
        identity.become_unlinked()


def _app_pages(page):
    """The pages of _pages() the app has: the others answer 404 there, and
    a PDF page answers 204 (the viewer of iOS shows the PDF). Asked without
    the browser, so a 404 is no error in its console."""
    for path in [*_pages(), *page.drafts]:
        if page.request.get(page.base + path, max_redirects=0).status == 200:
            yield path


def _into_huismus(page, element) -> bool:
    """A link out (a source, the site) belongs in Safari; one into Huismus
    itself doesn't."""
    if element.evaluate("e => e.tagName") == "BUTTON":
        return True
    href = element.get_attribute("href") or ""
    return href.startswith("/") or href.startswith(page.base)


@pytest.mark.parametrize("width", WIDTHS)
def test_nothing_in_the_app_opens_a_window_of_its_own(ios_app, width):
    page = ios_app
    page.set_viewport_size({"width": width, "height": 844 if width < 600 else 1366})
    tapped = []
    for path in list(_app_pages(page)):
        page.goto(page.base + path)
        count = page.locator(NEW_WINDOW).count()
        for index in range(count):
            page.goto(page.base + path)
            element = page.locator(NEW_WINDOW).nth(index)
            if not _into_huismus(page, element):
                continue
            if not element.is_visible():
                menu = page.locator(".actionbar-more-toggle")
                if menu.count() and menu.first.is_visible():
                    menu.first.click()
            if not element.is_visible():
                continue
            action = element.get_attribute("formaction")
            if action:
                # The tap really sent the form somewhere (not stopped by a
                # field the browser found empty).
                with page.context.expect_event(
                    "request", lambda request, a=action: request.url.endswith(a)
                ):
                    element.click()
            else:
                element.click()
            expect(page.locator(".htmx-request")).to_have_count(0)
            # A new window comes a moment after the tap.
            page.wait_for_timeout(500)
            # A popup fails the test in the app fixture; the page itself
            # stays a page of Huismus.
            assert page.url.startswith(page.base), (path, page.url)
            tapped.append(path)
    # The check did tap something: a receipt and a draft's Voorbeeld-pdf.
    assert any(path.startswith("/uitgaven/") for path in tapped), tapped
    assert set(page.drafts) <= set(tapped), tapped


def test_a_chosen_file_is_still_there_after_ios_reloads_the_page(ios_app, tmp_path):
    page = ios_app
    page.set_viewport_size({"width": 390, "height": 844})
    photo = tmp_path / "IMG_0001.jpg"
    photo.write_bytes(receipt_photo(["KASSABON", "TOTAAL 12,10"], "JPEG"))
    lost = []
    checked = []
    for path in list(_app_pages(page)):
        page.goto(page.base + path)
        inputs = page.locator("input[type=file]")
        for index in range(inputs.count()):
            page.goto(page.base + path)
            field = page.locator("input[type=file]").nth(index)
            # A field the page sends at once (a dropzone, the camera) leaves
            # the page itself: nothing to lose.
            if field.evaluate("e => e.matches('[data-autosubmit], [data-camera]')"):
                continue
            field.set_input_files(str(photo))
            page.wait_for_timeout(300)
            page.reload()
            field = page.locator("input[type=file]").nth(index)
            expect(page.locator(".htmx-request")).to_have_count(0)
            page.wait_for_timeout(300)
            checked.append(path)
            if field.evaluate("e => e.files.length") == 0:
                lost.append(f"{path} {field.get_attribute('name')}")
    assert "/uitgaven/nieuw/" in checked, checked
    assert lost == []


# An iPhone with a home indicator: 34px under the screen (viewport-fit=cover).
# Chromium has none, so the page gets it through --safe-bottom (huismus.css).
HOME_INDICATOR = """
document.addEventListener("DOMContentLoaded", () => {
  const style = document.createElement("style");
  style.textContent = ":root { --safe-bottom: 34px !important; }";
  document.head.append(style);
});
"""


# What sits lowest on the page: the footer's line, or the last thing in the
# content when there is no footer. True once the page is at its end, twice in
# a row at the same height, with none of them behind the tab bar.
NOTHING_BEHIND_THE_TAB_BAR = """() => {
    window.scrollTo(0, document.documentElement.scrollHeight);
    const bottom = window.scrollY + window.innerHeight;
    const reached = bottom >= document.documentElement.scrollHeight - 1;
    const same = window.lastBottom === bottom;
    window.lastBottom = bottom;
    const bar = document.querySelector(".tabbar").getBoundingClientRect().top;
    const lowest = [".app-footer > span:first-child", "main > :last-child"];
    window.behindTheTabBar = lowest.filter((last) => {
        const element = document.querySelector(last);
        return element?.checkVisibility() && element.getBoundingClientRect().bottom > bar + 1;
    });
    return reached && same && window.behindTheTabBar.length === 0;
}"""


def test_nothing_ends_up_behind_the_tab_bar_on_an_iphone(ios_app):
    """The last line of a page fell behind the tab bar on an iPhone (owner,
    TestFlight 2026-12-18): the tab bar grows by the home indicator, the room
    under the page didn't."""
    page = ios_app
    page.add_init_script(HOME_INDICATOR)
    page.set_viewport_size({"width": 390, "height": 844})
    behind = []
    for path in list(_app_pages(page)):
        page.goto(page.base + path)
        expect(page.locator(".htmx-request")).to_have_count(0)
        # To the very bottom, again until the page stops growing (parts that
        # load themselves, pictures, text fields), and measured in the same
        # moment: the page can still grow between two questions from here.
        try:
            page.wait_for_function(NOTHING_BEHIND_THE_TAB_BAR, polling=200, timeout=5000)
        except PlaywrightTimeoutError:
            behind.append(f"{path} {page.evaluate('window.behindTheTabBar')}")
    assert behind == [], "\n".join(behind)
