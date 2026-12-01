# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bank → Privé (#160, part 1) as a user does it, on the demo history:
read the demo statement, call money to a private account Privé, undo it,
skip it and call it Privé from Overgeslagen."""

import pytest
from playwright.sync_api import expect

from huismus.bank.demo import demo_statement
from huismus.bank.models import BankTransaction
from huismus.core.demo_history import LAST_DAY

pytestmark = pytest.mark.django_db(transaction=True)

State = BankTransaction.State
CLICK_TIMEOUT = 60000


def test_private_undo_and_private_from_skipped(app, history, tmp_path):
    statement = tmp_path / "afschrift.xml"
    statement.write_bytes(demo_statement(LAST_DAY))
    app.goto(app.base + "/bank/")
    app.set_input_files("input[name=bestand]", str(statement))
    app.get_by_role("button", name="Inlezen").click(timeout=CLICK_TIMEOUT)

    app.locator("#niet-herkend > summary").click()
    expect(app.locator("#niet-herkend")).to_contain_text("of is het privé? Klik op Verwerken.")
    line = app.locator("#niet-herkend li", has_text="Naar privérekening")
    # One button per line (owner 2026-12-01): Privé is behind Verwerken.
    expect(line.get_by_role("button", name="Privé")).to_be_hidden()
    line.get_by_text("Verwerken").click()
    line.get_by_role("button", name="Privé").click()

    expect(app.get_by_text("Afschrijving geboekt als privé-opname.")).to_be_visible()
    booked = app.locator("#geboekt li", has_text="Privé-opname")
    expect(booked).to_have_count(1)
    assert BankTransaction.objects.get(description="Naar privérekening").state == State.PRIVATE

    booked.get_by_role("button", name="Terugdraaien").click()
    expect(app.get_by_text("Teruggedraaid. De betaling wacht weer op je.")).to_be_visible()
    expect(app.locator("#geboekt li", has_text="Privé-opname")).to_have_count(0)

    app.locator("#niet-herkend > summary").click()
    line = app.locator("#niet-herkend li", has_text="Naar privérekening")
    line.get_by_text("Verwerken").click()
    line.get_by_role("button", name="Overslaan").click()
    app.locator("#overgeslagen-link").click()
    expect(app.locator("h1")).to_have_text("Overgeslagen")
    app.locator("li", has_text="Naar privérekening").get_by_role("button", name="Privé").click()

    expect(app.get_by_text("Afschrijving geboekt als privé-opname.")).to_be_visible()
    expect(app.locator("li", has_text="Naar privérekening")).to_have_count(0)
    assert BankTransaction.objects.get(description="Naar privérekening").state == State.PRIVATE
