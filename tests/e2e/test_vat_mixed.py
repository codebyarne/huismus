# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exempt work next to work with VAT (#282, design ronde-282-gemengd) as a
user sets it up: "Deels" on Instellingen → Btw shows the cards of "Ja" and
the card for exempt work, an own percentage per year, and an invoice with
an exempt line whose text shows under the lines while you type."""

import pytest
from playwright.sync_api import expect

from huismus.business.models import Settings
from huismus.expenses.models import VatDeductionPercentage

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize("width", [390, 1440])
def test_choose_partly_exempt_work_and_invoice_an_exempt_line(app, contact, width):
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + "/instellingen/kor/")

    app.get_by_label("Deels, ik heb ook vrijgesteld werk").check()
    card = app.locator('section[data-group="btw-vrij"]')
    expect(card).to_be_visible()
    expect(card.get_by_role("heading", name="Vrijgesteld werk", exact=True)).to_be_visible()
    expect(app.locator('section[data-group="btw-ja"]').first).to_be_visible()
    expect(app.locator('section[data-group="btw-kor"]')).to_be_hidden()
    app.get_by_label("Tekst bij vrijgesteld werk").fill("Vrijgesteld van btw (voorbeeldtekst).")
    card.get_by_label("Jaar", exact=True).fill("2026")
    card.get_by_label("Aftrekbaar").fill("40,25")
    app.get_by_role("button", name="Opslaan", exact=True).press("Enter")

    expect(app.get_by_text("Facturen die je al uitgaf, blijven zoals ze zijn.")).to_be_visible()
    assert Settings.load().vat_mixed
    assert VatDeductionPercentage.objects.get().percent_bp == 4025
    expect(card.get_by_label("Aftrekbaar").first).to_have_value("40,25")

    # An exempt line: "vrijgesteld" in the choice, the text under the lines
    # and a row of its own in the totals, while typing.
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Therapiesessie")
    line.locator("input[name$=-unit_price_cents]").fill("80")
    expect(app.locator("#tekst-vrijgesteld")).not_to_contain_text("Vrijgesteld van btw")
    line.locator("select[name$=-tax_rate_bp]").select_option("vrijgesteld")
    expect(app.locator("#tekst-vrijgesteld")).to_contain_text(
        "Vrijgesteld van btw (voorbeeldtekst)."
    )
    expect(app.locator("#totalen")).to_contain_text("Vrijgesteld")
    # The whole word fits in the choice (design ronde-282-gemengd, demand 5).
    select = line.locator("select[name$=-tax_rate_bp]")
    # A select cuts its text without overflowing: measure the word against
    # the room between its paddings.
    room, word = select.evaluate(
        """el => {
            const style = getComputedStyle(el);
            const room = el.clientWidth - parseFloat(style.paddingLeft)
                - parseFloat(style.paddingRight);
            const ctx = document.createElement("canvas").getContext("2d");
            ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
            return [room, ctx.measureText(el.selectedOptions[0].text).width];
        }"""
    )
    assert word <= room, (word, room)


@pytest.mark.parametrize("width", [360, 1440])
@pytest.mark.parametrize("language", ["nl", "en"])
def test_every_vat_choice_of_a_line_fits_whole(app, contact, width, language):
    """Every choice of a line's VAT fits in its select, "vrijgesteld" the
    longest (design ronde-282-gemengd, demand 5; product-owner agent
    2026-12-20: at 360 px and on desktop, in Dutch and in English)."""
    settings = Settings.load()
    settings.vat_mixed = True
    settings.save()
    if language == "en":
        app.goto(app.base + "/instellingen/weergave/")
        app.locator("#weergave label", has_text="English").click()
        app.locator("button[type=submit][form=weergave]").click()
        expect(app.locator("html")).to_have_attribute("lang", "en")
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + "/facturen/nieuw/")
    select = app.locator("[data-formset-forms=lines] .line select[name$=-tax_rate_bp]").first

    found = select.evaluate(
        """el => {
            const style = getComputedStyle(el);
            const room = el.clientWidth - parseFloat(style.paddingLeft)
                - parseFloat(style.paddingRight);
            const ctx = document.createElement("canvas").getContext("2d");
            ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
            return [...el.options].map(o => [o.text, ctx.measureText(o.text).width, room]);
        }"""
    )

    assert {"nl": "vrijgesteld", "en": "exempt"}[language] in [text for text, _w, _r in found]
    assert all(word <= room for _text, word, room in found), found
