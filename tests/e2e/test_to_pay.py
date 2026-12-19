# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Expenses still to pay (#398, part 1) as a user does it, on the demo history:
the block Betaling on a new expense, the card with Betaald and its dialog,
Terugdraaien, the filter on the list and the row on Te doen."""

from datetime import timedelta

import pytest
from playwright.sync_api import expect

from huismus.demo.history import LAST_DAY
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db(transaction=True)


def test_a_bill_to_pay_later_paid_by_hand_and_undone(app, history):
    app.goto(app.base + "/uitgaven/nieuw/")
    app.locator("input[name=date]").fill(LAST_DAY.isoformat())
    app.locator("input[name=supplier]").fill("Lijstenmaker Oost")
    app.locator("[name=lines-0-amount_cents]").fill("121,00")
    app.locator("[name=lines-0-vat_info_cents]").fill("21,00")
    app.locator("[name=lines-0-vat_rate]").select_option("21")

    # Al betaald is the default: Privé betaald shows, Vervaldatum doesn't.
    expect(app.get_by_label("Al betaald")).to_be_checked()
    expect(app.get_by_label("Privé betaald")).to_be_visible()
    expect(app.get_by_label("Vervaldatum")).to_be_hidden()
    # The whole tile is the label.
    app.locator("label.file-item", has_text="Nog te betalen").click()
    expect(app.get_by_label("Nog te betalen")).to_be_checked()
    expect(app.get_by_label("Vervaldatum")).to_be_visible()
    expect(app.get_by_label("Privé betaald")).to_be_hidden()
    expect(app.get_by_text("Huismus zet hem bij Te doen als hij bijna vervalt.")).to_be_visible()
    due = LAST_DAY + timedelta(days=14)
    app.get_by_label("Vervaldatum").fill(due.isoformat())
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("Uitgave opgeslagen.")).to_be_visible()

    expense = Expense.objects.get(supplier="Lijstenmaker Oost")
    assert expense.to_pay and expense.due_date == due and not expense.payments.exists()
    app.goto(app.base + f"/uitgaven/{expense.pk}/")
    card = app.locator("#nog-te-betalen")
    expect(card).to_contain_text("Nog te betalen, uiterlijk")

    # Betaald opens the dialog (with JS), with the date and Privé betaald.
    card.get_by_role("link", name="Betaald").click()
    dialog = app.locator("#betaald-dialoog")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role("heading", name="Uitgave betaald")).to_be_visible()
    dialog.get_by_label("Betaald op").fill(LAST_DAY.isoformat())
    dialog.get_by_role("button", name="Bewaren").click()
    expect(app.get_by_text("Uitgave betaald.")).to_be_visible()
    expect(card).to_contain_text("Betaald op")
    expect(card).to_contain_text("met de hand")
    assert expense.payments.get().paid_on == LAST_DAY

    card.get_by_role("button", name="Terugdraaien").click()
    expect(app.get_by_text("Uitgave staat weer open.")).to_be_visible()
    expect(card).to_contain_text("Nog te betalen, uiterlijk")
    assert not expense.payments.exists()


def test_the_list_filters_on_still_to_pay_and_te_doen_leads_there(app, history):
    app.goto(app.base + "/")
    row = app.locator("li", has_text="uitgaven betalen")
    expect(row).to_contain_text("te laat")
    row.get_by_role("link", name="Bekijken").click()
    expect(app).to_have_url(app.base + "/uitgaven/?betaling=open")
    expect(
        app.get_by_text("Alleen uitgaven die je nog moet betalen, van alle jaren.")
    ).to_be_visible()
    expect(
        app.get_by_role("row")
        .filter(has_text="Webbureau Pixel")
        .locator(".pill", has_text="Te laat")
    ).to_be_visible()
    expect(
        app.get_by_role("row")
        .filter(has_text="Koeriersdienst Snel")
        .locator(".pill", has_text="Open")
    ).to_be_visible()
    # A bill paid by hand isn't in it.
    expect(app.get_by_role("row").filter(has_text="Kantoorhuis")).to_have_count(0)


def test_on_a_phone_the_block_fits_and_the_tiles_show_their_focus(app, history):
    app.set_viewport_size({"width": 360, "height": 800})
    app.goto(app.base + "/uitgaven/nieuw/")
    app.locator("label.file-item", has_text="Nog te betalen").click()
    expect(app.get_by_label("Vervaldatum")).to_be_visible()
    assert app.evaluate("document.documentElement.scrollWidth") <= 360

    app.keyboard.press("Tab")  # the keyboard was used last, so focus() shows the line
    radio = app.get_by_label("Al betaald")
    radio.focus()
    line = radio.evaluate(
        "el => { const s = getComputedStyle(el);"
        " return {shown: el.matches(':focus-visible'), style: s.outlineStyle}; }"
    )
    assert line == {"shown": True, "style": "solid"}


def test_a_bill_paid_in_parts(app, history):
    """#398, part 2 (design ronde-398-deelbetalingen): a part, too much
    refused where it was typed, the rest, on a phone without scrolling
    sideways."""
    app.set_viewport_size({"width": 360, "height": 800})
    printer = Expense.objects.get(supplier="Drukkerij Van Wijk", to_pay=True)
    app.goto(app.base + f"/uitgaven/{printer.pk}/")
    card = app.locator("#nog-te-betalen")
    expect(card).to_contain_text("Nog te betalen: € 212,50 van € 412,50")
    expect(card).to_contain_text("privé")

    card.get_by_role("link", name="Betaald").click()
    dialog = app.locator("#betaald-dialoog")
    amount = dialog.get_by_label("Bedrag")
    expect(amount).to_have_value("212,50")
    amount.fill("300,00")
    dialog.get_by_role("button", name="Bewaren").click()
    # Refused on the page of Betaald, with what was typed.
    expect(app.get_by_text("Er staat nog € 212,50 open.")).to_be_visible()
    expect(app.get_by_label("Bedrag")).to_have_value("300,00")
    expect(app.get_by_label("Bedrag")).to_have_attribute("aria-invalid", "true")
    app.get_by_label("Bedrag").fill("12,50")
    app.get_by_role("button", name="Bewaren").click()
    expect(app.get_by_text("Betaling bewaard. De rest staat nog open.")).to_be_visible()
    expect(card).to_contain_text("Nog te betalen: € 200,00 van € 412,50")
    assert app.evaluate("document.documentElement.scrollWidth") <= 360

    card.get_by_role("link", name="Betaald").click()
    dialog.get_by_role("button", name="Bewaren").click()  # the rest
    expect(app.get_by_text("Uitgave betaald.")).to_be_visible()
    expect(card).to_contain_text("Betaald op")
    expect(card.get_by_role("link", name="Betaald")).to_have_count(0)
    expect(card.get_by_role("button", name="Terugdraaien")).to_have_count(4)
