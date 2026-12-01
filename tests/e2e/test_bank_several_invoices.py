# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One transfer for several invoices (#255) as a user does it, on the demo
history: Huismus booked the transfer that pays two invoices in full; undo
it from one invoice's page, confirm it again as a proposal, and tick two
invoices for the transfer that pays less."""

import pytest
from playwright.sync_api import expect

from huismus.bank.demo import demo_statement
from huismus.bank.models import BankTransaction
from huismus.core.demo_history import LAST_DAY

pytestmark = pytest.mark.django_db(transaction=True)

CLICK_TIMEOUT = 60000


def test_booked_undone_confirmed_and_ticked(app, history, tmp_path):
    statement = tmp_path / "afschrift.xml"
    statement.write_bytes(demo_statement(LAST_DAY))
    app.goto(app.base + "/bank/")
    app.set_input_files("input[name=bestand]", str(statement))
    app.get_by_role("button", name="Inlezen").click(timeout=CLICK_TIMEOUT)

    # Huismus booked the transfer for two invoices: both under Geboekt.
    both = app.locator("#geboekt li", has=app.locator("[data-meer-facturen-geboekt]"))
    expect(both).to_have_count(1)
    expect(both.locator("[data-meer-facturen-geboekt] a")).to_have_count(2)
    line = BankTransaction.objects.get(description__startswith="Facturen", state="booked")
    first, second = [p.document for p in line.invoice_payments]

    # On the first invoice: which other invoice it came with; undo it there.
    both.locator("[data-meer-facturen-geboekt] a").first.click()
    expect(app.locator("[data-samen-met]")).to_contain_text(f"samen met factuur {second.number}")
    app.get_by_role("button", name="Terugdraaien").click()
    expect(
        app.get_by_text(f"Betalingen teruggedraaid, ook op factuur {second.number}.")
    ).to_be_visible()

    # Back on Bank it is a proposal for both; Bevestigen books both again.
    app.goto(app.base + "/bank/")
    proposal = app.locator(f"#te-doen #regel-{line.pk}")
    expect(proposal).to_contain_text(f"Facturen {first.number} en {second.number}")
    expect(proposal).to_contain_text("samen open")
    proposal.get_by_role("button", name="Bevestigen").click()
    expect(app.get_by_text("Geboekt op 2 facturen.")).to_be_visible()

    # The transfer that pays less: the named invoices are ticked under
    # Meer facturen tegelijk. Book them; the rest stays open on the last.
    less = BankTransaction.objects.get(description__endswith="rest volgt")
    row = app.locator(f"#te-doen #regel-{less.pk}")
    expect(row.locator("[data-meer-facturen]")).to_be_visible()
    row.get_by_text("Verwerken").click()
    ticks = row.locator("[data-meer-facturen-kiezen]")
    expect(ticks).to_have_attribute("open", "")
    expect(ticks.locator("input:checked")).to_have_count(2)
    ticks.get_by_role("button", name="Boeken op deze facturen").click()
    expect(app.get_by_text("Geboekt op 2 facturen.")).to_be_visible()
    expect(
        app.get_by_text("minder dan er samen open staat. De rest blijft open op factuur")
    ).to_be_visible()
    less.refresh_from_db()
    assert less.state == "confirmed"
    assert len(less.invoice_payments) == 2
