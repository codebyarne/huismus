# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Projecten (#234) as a user works with them, on the demo history and on a
phone of 360 px (product-owner agent 2026-12-20): from Categorieën to a new
project, a line of an expense on it, the list filtered on it and the year
overview, then archiving it."""

import pytest
from playwright.sync_api import expect

from huismus.demo.history import LAST_DAY
from huismus.expenses.models import Expense, Project

pytestmark = pytest.mark.django_db(transaction=True)


def _no_sideways_scroll(app):
    assert app.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def test_on_a_phone_meer_leads_to_the_first_project(app):
    assert not Project.objects.exists()
    app.set_viewport_size({"width": 360, "height": 780})
    app.goto(app.base + "/")
    app.locator(".tabbar").get_by_role("button", name="Meer").click()
    app.locator("#meer-menu").get_by_role("link", name="Projecten", exact=True).click()

    app.get_by_label("Nieuw project").fill("Voorjaarsworkshop")
    app.get_by_role("button", name="Toevoegen").click()
    expect(app.get_by_text("Project aangemaakt.")).to_be_visible()


def test_a_project_from_the_menu_to_the_year_overview(app, history):
    app.set_viewport_size({"width": 360, "height": 780})
    app.goto(app.base + "/uitgaven/")
    app.locator(".tabbar").get_by_role("button", name="Meer").click()
    app.locator("#meer-menu").get_by_role("link", name="Projecten", exact=True).click()

    expect(app.get_by_role("heading", name="Projecten", exact=True)).to_be_visible()
    app.get_by_label("Nieuw project").fill("Voorjaarsworkshop")
    app.get_by_role("button", name="Toevoegen").click()
    expect(app.get_by_text("Project aangemaakt.")).to_be_visible()
    row = app.locator("tr", has_text="Voorjaarsworkshop")
    expect(row.get_by_role("button", name="Voorjaarsworkshop archiveren")).to_be_visible()
    expect(row.get_by_role("button", name="Voorjaarsworkshop omhoog")).to_be_visible()
    _no_sideways_scroll(app)

    expense = Expense.objects.filter(
        date__year=LAST_DAY.year, description="Treinreis naar klant"
    ).first()
    app.goto(app.base + f"/uitgaven/{expense.pk}/")
    app.get_by_label("Project").first.select_option(label="Voorjaarsworkshop")
    app.get_by_role("button", name="Opslaan").first.click()
    expect(app.get_by_text("Uitgave opgeslagen.")).to_be_visible()
    project = Project.objects.get(name="Voorjaarsworkshop")
    assert expense.lines.get().project == project

    app.goto(app.base + f"/uitgaven/?jaar={LAST_DAY.year}")
    app.get_by_label("Project", exact=True).select_option(label="Voorjaarsworkshop")
    expect(app.get_by_role("link", name="NS")).to_have_count(1)
    _no_sideways_scroll(app)

    app.goto(app.base + f"/rapporten/jaaroverzicht/?jaar={LAST_DAY.year}")
    block = app.locator("#projecten")
    expect(block.get_by_role("heading")).to_have_text("Per project")
    block.get_by_role("link", name=f"Uitgaven voor Voorjaarsworkshop in {LAST_DAY.year}").click()
    expect(app.get_by_label("Project", exact=True)).to_have_value(str(project.pk))

    app.goto(app.base + "/uitgaven/projecten/")
    app.get_by_role("button", name="Voorjaarsworkshop archiveren").click()
    expect(app.get_by_text("Project gearchiveerd.")).to_be_visible()
    app.get_by_role("link", name="Gearchiveerd").click()
    expect(app.get_by_role("button", name="Dearchiveren").first).to_be_visible()
    app.goto(app.base + "/uitgaven/nieuw/")
    expect(app.get_by_label("Project")).not_to_contain_text("Voorjaarsworkshop")


def _buttons_fit(app):
    """Every button in a row of the list shows its whole text: nothing cut off."""
    return app.evaluate(
        """[...document.querySelectorAll('tbody tr button, tbody tr a.btn')]
            .filter(el => el.offsetParent)
            .every(el => el.scrollWidth <= el.clientWidth + 1)"""
    )


@pytest.mark.parametrize("language", ["nl", "en"])
def test_the_rows_fit_on_a_phone_in_both_languages(app, history, language):
    """Product-owner agent 2026-12-20: on 360 px each active row has the
    arrows and Archiveren, nothing cut off, and the list's filter wraps."""
    app.set_viewport_size({"width": 360, "height": 780})
    app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
    app.goto(app.base + "/uitgaven/projecten/")
    row = app.locator("tr", has_text="Website Molenpad")
    name = "Website Molenpad archiveren" if language == "nl" else "Archive Website Molenpad"
    expect(row.get_by_role("button", name=name)).to_be_visible()
    expect(row.locator("[data-move-buttons]")).to_be_visible()
    assert _buttons_fit(app)
    _no_sideways_scroll(app)

    app.goto(app.base + f"/uitgaven/?jaar={LAST_DAY.year}")
    expect(app.get_by_label("Project", exact=True)).to_be_visible()
    _no_sideways_scroll(app)
