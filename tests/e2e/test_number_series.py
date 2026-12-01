# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A series per device (issue #74, step 3) in the browser, on the nine-year
administration with its iPad (B) and iPhone (C): the filter Reeks on
Facturen narrows the list with HTMX, and the card Reeksen per apparaat fits
a phone."""

import re

import pytest
from playwright.sync_api import expect


def test_the_filter_reeks_shows_the_ipad_s_invoices(app, history):
    app.goto(app.base + "/facturen/")
    expect(app.get_by_text("B van je iPad, C van je iPhone.")).to_be_visible()

    app.locator("select[name=reeks]").select_option(label="iPad (B)")

    expect(app).to_have_url(re.compile(r"reeks=B"))
    rows = app.locator("#facturen-resultaat tr.is-link td[data-cell=secondary]")
    expect(rows).to_have_count(3)
    for number in rows.all_inner_texts():
        assert number.strip().startswith("B-")
    # The tabs count what the filter shows.
    expect(app.locator("#facturen-tabs .tab").first.locator(".count")).to_have_text("3")

    app.locator("select[name=reeks]").select_option(label="Alle reeksen")
    expect(app.locator("#facturen-resultaat tr.is-link")).to_have_count(50)


@pytest.mark.parametrize("width", [360, 1440])
def test_the_card_reeksen_per_apparaat_fits(app, history, width):
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + "/instellingen/facturen/")

    card = app.locator("#reeksen")
    expect(card.get_by_text("Reeksen per apparaat")).to_be_visible()
    expect(card.locator(".series-list > li")).to_have_count(3)
    expect(card.get_by_text("Nog geen nummers")).to_be_visible()
    expect(card.get_by_text(re.compile(r"Laatste factuur B-\d{4}-"))).to_be_visible()
    # Nothing sideways on a phone: the rows wrap instead.
    overflow = app.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 0
