# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Investments (#124) as a user makes one, on the demo history: a screen
and its keyboard on one bill as one investment, then Rapporten ›
Investeringen and the profit and loss statement, and back."""

import pytest
from playwright.sync_api import expect

from huismus.expenses.models import Asset, Expense

pytestmark = pytest.mark.django_db(transaction=True)


def test_two_lines_as_one_investment_and_the_reports(app, history):
    expense = (
        Expense.objects.filter(description="Beeldscherm en toetsenbord", assets__isnull=True)
        .order_by("-date")
        .first()
    )
    app.goto(app.base + f"/uitgaven/{expense.pk}/")
    app.get_by_role("button", name="Maak er een investering van").first.click()

    expect(app.get_by_role("heading", name="Investering")).to_be_visible()
    expect(app.get_by_text("zonder btw, want je trekt de btw af.")).to_be_visible()
    app.get_by_label("Toetsenbord").check()
    app.get_by_label("Gebruiksduur in jaren").fill("3")
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("Per jaar mag het hoogstens 20%")).to_be_visible()
    app.get_by_label("Gebruiksduur in jaren").fill("5")
    app.get_by_role("button", name="Opslaan").click()

    expect(app.get_by_text("Investering bewaard.")).to_be_visible()
    expect(app.get_by_text("Investering: Beeldscherm, 5 jaar")).to_be_visible()
    asset = Asset.objects.get(expense=expense)
    assert asset.lines.count() == 2

    app.goto(app.base + f"/rapporten/investeringen/?jaar={expense.date.year}")
    expect(app.locator("#investeringen").get_by_role("link", name="Beeldscherm")).to_be_visible()
    app.get_by_role("link", name="Winst en verlies").click()
    expect(app.locator("#winst-en-verlies").get_by_text("Afschrijvingen").first).to_be_visible()

    app.goto(app.base + f"/uitgaven/{expense.pk}/")
    app.get_by_role("button", name="Geen investering meer").first.click()
    app.get_by_role("dialog").get_by_role("button", name="Geen investering meer").click()
    expect(
        app.get_by_text("Geen investering meer. De regels tellen weer als kosten.")
    ).to_be_visible()
    assert not Asset.objects.filter(expense=expense).exists()
