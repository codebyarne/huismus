# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Investments (#124) as a user makes one, on the demo history: from
Mogelijke investeringen on Uitgaven › Investeringen, a desk and its chair
as one investment, then the profit and loss statement, and back."""

import pytest
from playwright.sync_api import expect

from huismus.demo.history import LAST_DAY
from huismus.expenses.models import Asset, Expense

pytestmark = pytest.mark.django_db(transaction=True)


def test_from_the_suggestions_to_an_investment_and_back(app, history):
    expense = Expense.objects.get(description="Bureau en bureaustoel")
    app.goto(app.base + f"/rapporten/investeringen/?jaar={LAST_DAY.year}")
    suggestions = app.locator("#mogelijke-investeringen")
    suggestions.get_by_role("listitem").filter(has_text="Kantoorplein").get_by_role(
        "link", name="Maak er een investering van"
    ).click()

    expect(app.get_by_role("heading", name="Investering", exact=True)).to_be_visible()
    expect(app.get_by_text("zonder btw, want je trekt de btw af.")).to_be_visible()
    app.get_by_label("Bureaustoel").check()
    app.get_by_label("Gebruiksduur in jaren").fill("3")
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("Per jaar mag het hoogstens 20%")).to_be_visible()
    app.get_by_label("Gebruiksduur in jaren").fill("5")
    app.get_by_role("button", name="Opslaan").click()

    expect(app.get_by_text("Investering bewaard.")).to_be_visible()
    expect(app.get_by_text("Investering: Bureau, 5 jaar")).to_be_visible()
    asset = Asset.objects.get(expense=expense)
    assert asset.lines.count() == 2

    app.goto(app.base + f"/rapporten/investeringen/?jaar={LAST_DAY.year}")
    expect(app.locator("#investeringen").get_by_role("link", name="Bureau")).to_be_visible()
    expect(app.locator("#mogelijke-investeringen").get_by_text("Kantoorplein")).to_have_count(0)
    app.locator(".sidebar").get_by_role("link", name="Rapporten").click()
    app.get_by_role("link", name="Winst en verlies").click()
    expect(app.locator("#winst-en-verlies")).to_be_visible()
    # It opens on this year, which may be later than the history's.
    app.goto(app.base + f"/rapporten/winst-en-verlies/?jaar={LAST_DAY.year}")
    app.get_by_role("link", name=f"Investeringen {LAST_DAY.year}").click()
    expect(app.locator('.sidebar .sub [aria-current="page"]')).to_have_text("Investeringen")
    app.go_back()
    expect(app.locator("#winst-en-verlies").get_by_text("Afschrijvingen").first).to_be_visible()

    app.goto(app.base + f"/uitgaven/{expense.pk}/")
    app.get_by_role("button", name="Geen investering meer").first.click()
    app.get_by_role("dialog").get_by_role("button", name="Geen investering meer").click()
    expect(
        app.get_by_text("Geen investering meer. De regels tellen weer als kosten.")
    ).to_be_visible()
    assert not Asset.objects.filter(expense=expense).exists()
    expect(app.get_by_role("button", name="Maak er een investering van").first).to_be_visible()
