# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The site in a real browser. On the page Functies: "Alleen de verschillen",
on a phone picking one package to show next to Huismus, and on a phone each
group of features that folds. The site has no script; all of it is radio
buttons and check boxes that CSS reads with :has() (huismus/templates/site/
site.css, "Functies"). And on every page: text on the petrol bands is readable."""

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.core.management import call_command
from playwright.sync_api import expect

from huismus.core import site_compare


@pytest.fixture(scope="module")
def site_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    return out


@pytest.fixture(scope="module")
def site_base(site_dir):
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(site_dir))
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


def test_on_a_phone_each_group_of_features_opens_on_its_own(page, site_base):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(site_base + "/functies/")
    expenses = page.locator("#uitgaven")
    cards = expenses.locator(".fx-cards")
    expect(cards).to_be_hidden()

    expenses.locator(".fx-unfold").click()
    expect(cards).to_be_visible()
    expect(page.locator("#factureren .fx-cards")).to_be_hidden()
    expect(expenses.get_by_text("Minder tonen", exact=True)).to_be_visible()
    expenses.locator(".fx-unfold").click()
    expect(cards).to_be_hidden()

    # A chip at the top of the list opens its group.
    page.locator(".fx-chips a[href='#btw']").click()
    expect(page.locator("#btw .fx-cards")).to_be_visible()


def test_on_a_laptop_every_group_is_open(page, site_base):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(site_base + "/functies/")
    for group in page.locator(".fx-group").all():
        expect(group.locator(".fx-cards")).to_be_visible()
        expect(group.locator(".fx-unfold")).to_be_hidden()


# Text on the petrol bands once lost its light colour to a rule of one page that
# came later in site.css (BUGS-BY-HAND.md). This measures every text on every band,
# on every page of the site, against the colour behind it (WCAG AA).
_UNREADABLE = """() => {
  const rgb = (s) => (s.match(/[\\d.]+/g) || []).map(Number);
  const lum = ([r, g, b]) => [r, g, b]
    .map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; })
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const behind = (el) => {
    for (; el; el = el.parentElement) {
      const c = rgb(getComputedStyle(el).backgroundColor);
      if (c.length === 3 || c[3] > 0.5) return c;
    }
    return [255, 255, 255];
  };
  const bad = [];
  for (const el of document.querySelectorAll('.band *')) {
    const text = [...el.childNodes].filter((n) => n.nodeType === 3)
      .map((n) => n.textContent).join('').trim();
    if (!text || !el.checkVisibility() || el.closest('.sr-only')) continue;
    const style = getComputedStyle(el);
    const [a, b] = [lum(rgb(style.color)), lum(behind(el))];
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const size = parseFloat(style.fontSize);
    const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
    if (ratio < (large ? 3 : 4.5)) bad.push(`${text.slice(0, 40)} (${ratio.toFixed(1)})`);
  }
  return bad;
}"""


def test_text_on_the_petrol_bands_is_readable_on_every_page(page, site_base, site_dir):
    pages = sorted(
        "/" + path.parent.relative_to(site_dir).as_posix() + "/"
        for path in site_dir.rglob("index.html")
        if 'class="band' in path.read_text()
    )
    assert pages
    unreadable = {}
    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 900})
        for path in pages:
            page.goto(site_base + path.replace("/./", "/"))
            if bad := page.evaluate(_UNREADABLE):
                unreadable[f"{path} @ {width}"] = bad
    assert not unreadable
