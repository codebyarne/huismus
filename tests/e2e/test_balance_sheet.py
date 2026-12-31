# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rapporten › Balans (#110) as a user meets it: the opening balance the
first time, counting along while filling in, another day, and the balance
sheet after saving; and VAT paid from Bank."""

import re

import pytest
from playwright.sync_api import expect

from huismus.bank.demo import demo_statement
from huismus.bank.models import BankTransaction
from huismus.business.models import OpeningBalance
from huismus.demo.history import LAST_DAY
from huismus.reports.models import YearClosing

pytestmark = pytest.mark.django_db(transaction=True)

YEAR = LAST_DAY.year


def test_from_nothing_to_a_balance_sheet(app, history):
    OpeningBalance.objects.all().delete()
    YearClosing.objects.all().delete()  # else it asks "Toch opslaan" (#407)
    app.goto(app.base + f"/rapporten/winst-en-verlies/?jaar={YEAR}")
    app.get_by_role("link", name="Balans", exact=True).click()
    expect(app.get_by_role("heading", name="Begin met je beginbalans")).to_be_visible()
    app.goto(app.base + f"/rapporten/balans/?jaar={YEAR}")
    app.get_by_role("link", name="Beginbalans invullen").click()

    day = app.get_by_label("Je balans begint op")
    expect(day).to_have_value(f"{YEAR}-01-01")
    # The fields count along once htmx is done with the new page.
    expect(app.locator(".htmx-settling, .htmx-added")).to_have_count(0)
    vat = app.get_by_label("Btw die je nog moest betalen")
    before = vat.input_value()
    # The equity counts along, on the server.
    equity = app.locator("#vermogen .amount")
    empty = equity.inner_text()
    app.get_by_label("Bank", exact=True).fill("1.000,00")
    app.get_by_label("Bank", exact=True).blur()
    expect(equity).not_to_have_text(empty)
    with_bank = equity.inner_text()
    vat.fill("0")
    vat.blur()
    expect(equity).not_to_have_text(with_bank)

    # Another day: the amounts of that day.
    day.fill(f"{YEAR - 1}-01-01")
    day.blur()
    expect(vat).not_to_have_value("0")
    expect(vat).not_to_have_value(before)
    expect(app.get_by_text(f"4e kwartaal van {YEAR - 2}")).to_be_visible()
    app.get_by_label("Bank", exact=True).fill("1.000,00")
    app.get_by_role("button", name="Opslaan").click()

    expect(app.get_by_text("Beginbalans opgeslagen.")).to_be_visible()
    totals = [
        app.locator(f"#{side} tfoot .amount").last.inner_text() for side in ("activa", "passiva")
    ]
    assert totals[0] == totals[1]
    assert re.search(r"\d", totals[0])
    assert OpeningBalance.objects.get().bank_cents == 100000

    app.goto(app.base + f"/rapporten/balans/?jaar={YEAR - 2}")
    expect(app.get_by_role("heading", name=f"Geen balans voor {YEAR - 2}")).to_be_visible()
    app.get_by_role("link", name="Beginbalans wijzigen").click()
    expect(app.get_by_label("Bank", exact=True)).to_have_value("1.000,00")


def test_a_bank_line_is_vat(app, history, tmp_path):
    statement = tmp_path / "afschrift.xml"
    statement.write_bytes(demo_statement(LAST_DAY))
    app.goto(app.base + "/bank/")
    app.set_input_files("input[name=bestand]", str(statement))
    app.get_by_role("button", name="Inlezen").click(timeout=60000)

    app.locator("#niet-herkend > summary").click()
    line = app.locator("#niet-herkend li", has_text="Telefoonwinkel")
    line.get_by_text("Verwerken").click()
    line.get_by_role("button", name="Btw", exact=True).click()

    expect(app.get_by_text("Geboekt als betaalde btw.")).to_be_visible()
    booked = app.locator("#geboekt li", has_text="Btw betaald")
    expect(booked).to_have_count(1)
    line = BankTransaction.objects.get(counterparty_name="Telefoonwinkel")
    assert line.state == BankTransaction.State.VAT

    booked.get_by_role("button", name="Terugdraaien").click()
    expect(app.get_by_text("Teruggedraaid. De betaling wacht weer op je.")).to_be_visible()
