# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paid or received privately (#160, part 2) as a user does it, on the demo
history: a new expense with Privé betaald and its label in the list, and a
payment recorded as Privé ontvangen on an open invoice."""

import pytest
from playwright.sync_api import expect

from huismus.demo.history import LAST_DAY
from huismus.documents.models import Document, Payment
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db(transaction=True)


def test_an_expense_paid_privately_and_a_payment_received_privately(app, history):
    app.goto(app.base + "/uitgaven/nieuw/")
    app.locator("input[name=date]").fill(LAST_DAY.isoformat())
    app.locator("input[name=supplier]").fill("Papierwinkel Zuid")
    app.locator("[name=lines-0-amount_cents]").fill("12,10")
    app.locator("[name=lines-0-vat_info_cents]").fill("2,10")
    app.locator("[name=lines-0-vat_rate]").select_option("21")
    expect(app.get_by_text("Huismus zoekt er dan geen afschrijving bij.")).to_be_visible()
    app.get_by_label("Privé betaald").check()
    app.get_by_role("button", name="Opslaan").click()
    # The page answers first: only then is the expense in the database (WebKit is slower).
    expect(app.get_by_text("Uitgave opgeslagen.")).to_be_visible()

    expense = Expense.objects.get(supplier="Papierwinkel Zuid")
    assert expense.paid_privately
    app.goto(app.base + f"/uitgaven/?jaar={LAST_DAY.year}")
    row = app.get_by_role("row").filter(has_text="Papierwinkel Zuid")
    expect(row.locator(".pill", has_text="Privé betaald")).to_be_visible()

    invoice = next(
        d
        for d in Document.objects.with_payment_totals().filter(kind="invoice", status="issued")
        if d.outstanding_cents > 0
    )
    app.goto(app.base + f"/facturen/{invoice.pk}/")
    app.get_by_role("button", name="Betaling registreren").first.click()
    app.locator("#id_method").select_option(label="Privé ontvangen")
    expect(app.get_by_text("Kreeg je het geld contant en hield je het zelf")).to_be_visible()
    app.get_by_role("button", name="Betaling opslaan").click()

    expect(app.locator("[data-prive]", has_text="Privé ontvangen")).to_be_visible()
    assert Payment.objects.filter(document=invoice, received_privately=True).exists()
