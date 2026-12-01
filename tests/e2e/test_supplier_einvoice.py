# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A supplier's e-invoice in a real browser (#378): choosing an .xml on
Nieuwe uitgave sends the form at once (app.js, data-einvoice-submit) and
lands in Verwerken with the expense filled in, the PDF large and the .xml
below it."""

import pytest
from playwright.sync_api import expect

from huismus.core.demo_einvoice import invoice
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize("width", [1440, 390])
def test_an_einvoice_on_a_new_expense_lands_in_verwerken(app, tmp_path, width):
    xml = tmp_path / "factuur-wolk.xml"
    xml.write_bytes(invoice())
    app.set_viewport_size({"width": width, "height": 900})

    app.goto(app.base + "/uitgaven/nieuw/")
    expect(app.locator("#e-factuur-uitleg")).to_be_visible()
    app.get_by_label("Bonnetje toevoegen").set_input_files(str(xml))

    expect(app.get_by_role("heading", name="Verwerken")).to_be_visible()
    expect(app.locator("#nakijken")).to_contain_text(
        "Huismus vulde deze uitgave in uit de e-factuur van Hosting De Wolk B.V."
    )
    expect(app.get_by_label("Leverancier")).to_have_value("Hosting De Wolk B.V.")
    expect(app.locator("#e-factuur-xml")).to_contain_text("factuur-wolk.xml")
    expense = Expense.objects.get()
    assert expense.amount_cents == 14520
    assert expense.needs_review
