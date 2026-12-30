# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Only a private account (SPEC.md M59) as a user does it: the switch under
Bedrijf, then an expense and a payment without anything to tick."""

import pytest
from playwright.sync_api import expect

from huismus.demo.history import LAST_DAY
from huismus.documents.models import Document, Payment
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db(transaction=True)


def test_the_switch_takes_the_ticks_away(app, history):
    app.goto(app.base + "/instellingen/bedrijf/")
    app.get_by_label("Alleen een privérekening, geen zakelijke rekening").check()
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("Instellingen opgeslagen.")).to_be_visible()

    app.goto(app.base + "/uitgaven/nieuw/")
    expect(app.get_by_label("Al betaald")).to_be_checked()
    expect(app.get_by_text("Privé betaald")).to_have_count(0)
    app.locator("input[name=date]").fill(LAST_DAY.isoformat())
    app.locator("input[name=supplier]").fill("Papierwinkel Zuid")
    app.locator("[name=lines-0-amount_cents]").fill("12,10")
    app.locator("[name=lines-0-vat_info_cents]").fill("2,10")
    app.locator("[name=lines-0-vat_rate]").select_option("21")
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("Uitgave opgeslagen.")).to_be_visible()
    assert Expense.objects.get(supplier="Papierwinkel Zuid").paid_privately

    invoice = next(
        d
        for d in Document.objects.with_payment_totals().filter(kind="invoice", status="issued")
        if d.outstanding_cents > 0
    )
    app.goto(app.base + f"/facturen/{invoice.pk}/")
    app.get_by_role("button", name="Betaling registreren").first.click()
    expect(app.locator("#id_method option", has_text="Privé ontvangen")).to_have_count(0)
    app.get_by_role("button", name="Betaling opslaan").click()
    expect(app.get_by_text("Betaling geregistreerd.")).to_be_visible()
    assert Payment.objects.filter(document=invoice, received_privately=True).exists()
