# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Projects on invoice lines (#550) as a user works with them, on the demo
history, on a phone of 360 px and on a desktop, in Dutch and English
(product-owner agent 2026-12-20): a new invoice with a project on its line,
then the block Per project on the year overview. The field and the table
are whole in view and the page never scrolls sideways."""

import pytest
from playwright.sync_api import expect

from huismus.demo.history import LAST_DAY
from huismus.documents.models import Document
from huismus.expenses.models import Project

pytestmark = pytest.mark.django_db(transaction=True)

WORDS = {
    "nl": {"save": "Concept opslaan", "saved": "Concept opgeslagen.", "block": "Per project"},
    "en": {"save": "Save draft", "saved": "Draft saved.", "block": "By project"},
}


def _no_sideways_scroll(app):
    assert app.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def _whole_in_view(app, locator):
    box = locator.bounding_box()
    width = app.evaluate("window.innerWidth")
    assert box is not None and box["x"] >= 0 and box["x"] + box["width"] <= width + 1


@pytest.mark.parametrize(("language", "width"), [("nl", 360), ("en", 360), ("nl", 1440)])
def test_an_invoice_line_with_a_project_and_the_year_overview(app, history, language, width):
    words = WORDS[language]
    app.set_viewport_size({"width": width, "height": 900})
    app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])

    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]").first
    picker.fill("Bakkerij")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Les beeldvorming")
    line.locator("input[name$=-unit_price_cents]").fill("450")
    project = line.get_by_label("Project")
    _whole_in_view(app, project)
    # An archived project isn't offered for a new line.
    assert "Huisstijl Bakkerij" not in project.locator("option").all_inner_texts()
    project.select_option(label="Lessen")
    _no_sideways_scroll(app)

    app.get_by_role("button", name=words["save"]).first.click()
    expect(app.get_by_text(words["saved"])).to_be_visible()
    draft = Document.objects.filter(status="draft", kind="invoice").latest("pk")
    assert draft.lines.get().project == Project.objects.get(name="Lessen")

    app.goto(app.base + f"/rapporten/jaaroverzicht/?jaar={LAST_DAY.year}")
    block = app.locator("#projecten")
    expect(block.get_by_role("heading")).to_have_text(words["block"])
    expect(block.locator("tbody tr", has_text="Lessen")).to_be_visible()
    expect(block.locator("tfoot")).to_be_visible()
    # On a phone only the table scrolls, inside its own box.
    _whole_in_view(app, block.locator(".table-wrap"))
    _no_sideways_scroll(app)
