# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the balance sheet can't know by itself (#110, part 2), and closing
a year (#407), as a user meets them: VAT paid without a statement, a loan
paid back from Bank with interest, the stock counting along, and a closed
year that asks first and shows what changed."""

import pytest
from playwright.sync_api import expect

from huismus.bank.demo import demo_statement
from huismus.bank.models import BankTransaction
from huismus.business.models import StockCount
from huismus.demo.history import LAST_DAY
from huismus.expenses.models import Expense
from huismus.reports.models import VatPayment, YearClosing

pytestmark = pytest.mark.django_db(transaction=True)

YEAR = LAST_DAY.year
BEFORE = YEAR - 1


def test_vat_paid_without_a_statement(app, history):
    app.goto(app.base + f"/rapporten/btw-aangifte/?periode={YEAR}-Q2")
    app.locator("#betaling").get_by_role("link").first.click()
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("Betaling van je btw opgeslagen.")).to_be_visible()
    assert VatPayment.objects.get().period == f"{YEAR}-Q2"

    app.locator("#betaling").get_by_role("button", name="Terugdraaien").click()
    expect(app.get_by_text("Betaling van je btw teruggedraaid.")).to_be_visible()


def test_a_loan_is_paid_back_from_bank(app, history, tmp_path):
    statement = tmp_path / "afschrift.xml"
    statement.write_bytes(demo_statement(LAST_DAY))
    app.goto(app.base + "/bank/")
    app.set_input_files("input[name=bestand]", str(statement))
    app.get_by_role("button", name="Inlezen").click(timeout=60000)
    app.locator("#niet-herkend > summary").click()
    line = app.locator("#niet-herkend li", has_text="Telefoonwinkel")
    line.get_by_text("Verwerken").click()
    line.get_by_role("link", name="Lening", exact=True).click()

    expect(app.get_by_role("heading", name="Lening", exact=True)).to_be_visible()
    expect(app.locator(".htmx-settling, .htmx-added")).to_have_count(0)
    left = app.locator("#aflossing .amount").last
    before = left.inner_text()
    app.get_by_label("Waarvan rente").fill("1,00")
    app.get_by_label("Waarvan rente").blur()
    expect(left).not_to_have_text(before)
    app.get_by_role("button", name="Boeken").click()

    expect(app.get_by_text("Geboekt op Lening bestelbus.")).to_be_visible()
    booked = BankTransaction.objects.get(counterparty_name="Telefoonwinkel")
    assert (booked.state, booked.interest_cents) == (BankTransaction.State.LOAN, 100)
    app.locator("#geboekt").get_by_role("link", name="Lening bestelbus").click()
    expect(app.get_by_role("heading", name=f"Leningen {booked.booked_on.year}")).to_be_visible()


def test_closing_a_year_and_changing_it(app, history):
    page = app.base + f"/rapporten/balans/?jaar={BEFORE}"
    # Closed in the history, and changed since.
    app.goto(page)
    expect(app.locator("#veranderd")).to_contain_text("Verschil in je resultaat")
    # On a phone the button stood on top of the date. Next to it is fine: with
    # wider letters the date takes two lines, and they touch by part of a pixel.
    reopen = app.get_by_role("button", name="Heropenen")
    on_the_text = """button => {
        const own = button.getBoundingClientRect();
        const text = document.createRange();
        text.selectNodeContents(document.querySelector("#afgesloten > span"));
        return [...text.getClientRects()].some(line =>
            line.left < own.right - 1 && own.left < line.right - 1 &&
            line.top < own.bottom - 1 && own.top < line.bottom - 1);
    }"""
    for width in (320, 390):
        app.set_viewport_size({"width": width, "height": 844})
        assert not reopen.evaluate(on_the_text), width
    reopen.click()
    expect(app.get_by_text(f"{BEFORE} is weer open.")).to_be_visible()

    app.locator("#aanvullen-afsluiten").get_by_role("link", name="Afsluiten").click()
    expect(app.locator("#nalopen-bonnetjes")).to_contain_text("geen bonnetje")
    app.locator("#nalopen-bonnetjes").get_by_role("link", name="Bekijken").click()
    expect(app.locator("#filter-zonder-bonnetje")).to_be_visible()
    app.go_back()
    app.get_by_role("button", name=f"{BEFORE} afsluiten").click()
    expect(app.locator("#afgesloten")).to_contain_text(f"{BEFORE} is afgesloten")
    expect(app.locator("#veranderd")).to_have_count(0)

    # An expense of that year asks first.
    expense = Expense.objects.get(description="Gevonden na het afsluiten")
    app.goto(app.base + f"/uitgaven/{expense.pk}/")
    app.locator("#id_date").fill(f"{BEFORE}-11-21")
    app.get_by_role("button", name="Opslaan", exact=True).click()
    expect(app.get_by_text(f"Je sloot {BEFORE} al af.").first).to_be_visible()
    app.get_by_label("Toch opslaan").check()
    app.get_by_role("button", name="Opslaan", exact=True).click()
    expect(app.locator("#aangifte-waarschuwing")).to_have_count(0)

    # So does the stock, which counts along while filling in.
    app.goto(app.base + f"/rapporten/voorraad/?jaar={BEFORE}")
    expect(app.locator(".htmx-settling, .htmx-added")).to_have_count(0)
    end = app.get_by_label(f"Voorraad op 31 december {BEFORE}")
    end.fill("1.000,00")
    end.blur()
    expect(app.locator("#verschil")).to_contain_text("Minder voorraad")
    app.get_by_role("button", name="Opslaan").click()
    app.get_by_label("Toch opslaan").check()
    app.get_by_role("button", name="Opslaan").click()
    expect(app.locator("#veranderd")).to_contain_text("Voorraad")
    assert StockCount.objects.get(year=BEFORE).cents == 100000
    assert YearClosing.objects.filter(year=BEFORE).exists()
