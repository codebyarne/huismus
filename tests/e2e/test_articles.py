# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Artikelen (#167) in a browser: make one on its page, pick it in an
invoice, and the line is there with the totals from the server."""

import pytest
from playwright.sync_api import expect

from huismus.business.models import Settings
from huismus.documents.models import Article, Document


def test_an_article_made_on_its_page_fills_a_line_in_a_new_invoice(app, contact):
    app.goto(app.base + "/facturen/artikelen/")
    app.fill("#id_description", "Workshop")
    app.fill("#id_unit", "dag")
    app.fill("#id_unit_price_cents", "950")
    app.select_option("#id_tax_rate_bp", "2100")
    app.click("#artikel-formulier button[type=submit]")
    expect(app.locator("table")).to_contain_text("Workshop")
    assert Article.objects.get().unit_price_cents == 95000

    app.goto(app.base + "/facturen/nieuw/")
    customer = app.locator(".doc-head input[role=combobox]")
    customer.fill("korrel")
    customer.press("Enter")
    picker = app.locator(".article-pick input[role=combobox]")
    picker.fill("works")
    picker.press("Enter")

    lines = app.locator("[data-formset-forms=lines] .line")
    # The empty first line is filled, not a second one added.
    expect(lines).to_have_count(1)
    line = lines.first
    expect(line.locator("textarea[name$=-description]")).to_have_value("Workshop")
    expect(line.locator("input[name$=-quantity]")).to_have_value("1")
    expect(line.locator("input[name$=-unit]")).to_have_value("dag")
    expect(line.locator("input[name$=-unit_price_cents]")).to_have_value("950,00")
    expect(app.locator("#totalen")).to_contain_text("1.149,50")
    expect(picker).to_have_value("")

    # A second pick adds a line under it; then it is a line like any other.
    picker.fill("works")
    picker.press("Enter")
    expect(lines).to_have_count(2)
    lines.nth(1).locator("input[name$=-quantity]").fill("2")
    expect(app.locator("#totalen")).to_contain_text("3.448,50")

    app.get_by_role("button", name="Concept opslaan").click()
    expect(app.locator(".flash-success").first).to_contain_text("Concept opgeslagen")
    invoice = Document.objects.get()
    assert [line.description for line in invoice.lines.all()] == ["Workshop", "Workshop"]
    assert invoice.total_cents == 344850


def test_on_a_phone_the_picker_sits_under_regel_toevoegen(app, contact):
    Article.objects.create(description="Advies", unit="uur", unit_price_cents=8500)
    app.set_viewport_size({"width": 390, "height": 844})
    app.goto(app.base + "/facturen/nieuw/")
    add = app.locator("[data-formset-add=lines]").bounding_box()
    picker = app.locator(".article-pick").bounding_box()
    assert picker["y"] > add["y"]
    assert picker["x"] + picker["width"] <= 390


def test_on_a_phone_a_row_of_artikelen_keeps_price_and_buttons_apart(app):
    """A short description left the price on the buttons' side of the row,
    over Bewerken (BUGS-BY-HAND.md, 2026-11-28)."""
    Article.objects.create(description="Advies", unit="uur", unit_price_cents=8500)
    app.set_viewport_size({"width": 390, "height": 844})
    app.goto(app.base + "/facturen/artikelen/")
    row = app.locator("tbody tr").first
    actions = row.locator("td[data-cell=action]").bounding_box()
    for cell in row.locator("td:not([data-cell=action])").all():
        box = cell.bounding_box()
        if box is None or not box["width"]:
            continue  # not shown on a phone
        apart = (
            box["x"] + box["width"] <= actions["x"] or box["y"] >= actions["y"] + actions["height"]
        )
        assert apart, f"{cell.inner_text()!r} lies over the buttons"
    expect(row).to_contain_text("€ 85,00 per uur · 21% btw")


def test_with_prices_including_vat_ticked_a_picked_article_has_its_price_with_vat(app, contact):
    """Ticked in the editor, not saved yet: the price with VAT the server
    put ready, and the total is exactly that (#362)."""
    Article.objects.create(description="Workshop", unit="dag", unit_price_cents=95000)
    app.goto(app.base + "/facturen/nieuw/")
    app.get_by_label("Prijzen inclusief btw").check()
    picker = app.locator(".article-pick input[role=combobox]")
    picker.fill("works")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    expect(line.locator("input[name$=-unit_price_cents]")).to_have_value("1.149,50")
    expect(app.locator("#totalen")).to_contain_text("1.149,50")


def test_an_article_with_a_project_puts_it_in_the_line(app, contact):
    """#554: choose a project for an article on its page, pick the article
    in a new invoice, and the line has that project; saved, it keeps it."""
    from huismus.expenses.models import Project

    project = Project.objects.create(name="Website Bakkerij Zon")
    app.goto(app.base + "/facturen/artikelen/")
    app.fill("#id_description", "Onderhoud")
    app.fill("#id_unit", "uur")
    app.fill("#id_unit_price_cents", "85")
    app.get_by_label("Project").select_option(label="Website Bakkerij Zon")
    app.click("#artikel-formulier button[type=submit]")
    expect(app.locator("table")).to_contain_text("Project: Website Bakkerij Zon")

    app.goto(app.base + "/facturen/nieuw/")
    customer = app.locator(".doc-head input[role=combobox]")
    customer.fill("korrel")
    customer.press("Enter")
    picker = app.locator(".article-pick input[role=combobox]")
    picker.fill("onderh")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    expect(line.locator("select[name$=-project]")).to_have_value(str(project.pk))

    app.get_by_role("button", name="Concept opslaan").click()
    expect(app.locator(".flash-success").first).to_contain_text("Concept opgeslagen")
    assert Document.objects.get().lines.get().project == project


@pytest.mark.parametrize("language", ["nl", "en"])
def test_on_a_phone_a_long_project_wraps_and_the_page_stays_put(app, language):
    """The design's requirement (#554): a long project name wraps in its row,
    keeps clear of the buttons, and the page doesn't scroll sideways."""
    from huismus.expenses.models import Project

    long_name = "Herinrichting van de complete website en webwinkel van Bakkerij Zon"
    project = Project.objects.create(name=long_name)
    Article.objects.create(description="Advies", unit="uur", unit_price_cents=8500, project=project)
    app.set_extra_http_headers({"Accept-Language": language})
    app.set_viewport_size({"width": 360, "height": 800})
    app.goto(app.base + "/facturen/artikelen/?bewerk=" + str(Article.objects.get().pk))
    row = app.locator("tbody tr").first
    expect(row).to_contain_text(f"Project: {long_name}")
    text = row.locator("td[data-cell=secondary]").bounding_box()
    actions = row.locator("td[data-cell=action]").bounding_box()
    assert text["x"] + text["width"] <= actions["x"] or text["y"] >= actions["y"] + 1
    expect(app.locator("#artikel-formulier select[name=project]")).to_be_visible()
    assert app.evaluate("document.documentElement.scrollWidth") <= 360


def test_an_exempt_article_makes_an_exempt_line(app, contact):
    """ "Vrijgesteld" (#282) on an article: it saved with an error page."""
    settings = Settings.load()
    settings.vat_mixed = True
    settings.exempt_text = "Vrijgesteld van btw."
    settings.save()
    app.goto(app.base + "/facturen/artikelen/")
    app.fill("#id_description", "Les")
    app.fill("#id_unit_price_cents", "50")
    app.select_option("#id_tax_rate_bp", "vrijgesteld")
    app.click("#artikel-formulier button[type=submit]")
    expect(app.locator("table")).to_contain_text("vrijgesteld")

    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator(".article-pick input[role=combobox]")
    picker.fill("les")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    expect(line.locator("select[name$=-tax_rate_bp]")).to_have_value("vrijgesteld")
    expect(app.locator("#totalen")).to_contain_text("Vrijgesteld")
