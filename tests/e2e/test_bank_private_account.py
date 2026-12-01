# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A private account (#160, part 3) as a user does it, on the demo history,
where that account is marked private: read its statement, see only the
customer's payment, switch the account back to the business and see every
line, and make it private again."""

import pytest
from playwright.sync_api import expect

from huismus.bank.demo import PRIVATE_ACCOUNT, demo_private_statement
from huismus.bank.models import PrivateAccount
from huismus.core.demo_history import LAST_DAY

pytestmark = pytest.mark.django_db(transaction=True)

CLICK_TIMEOUT = 60000


def test_a_private_account_shows_only_what_fits(app, history, tmp_path):
    statement = tmp_path / "prive.xml"
    statement.write_bytes(demo_private_statement(LAST_DAY))
    app.goto(app.base + "/bank/")
    app.set_input_files("input[name=bestand]", str(statement))
    app.get_by_role("button", name="Inlezen").click(timeout=CLICK_TIMEOUT)

    # Only the customer's payment; the private money stays out.
    expect(app.locator("#samenvatting")).to_contain_text(
        "De andere 4 regels van je privérekening laat Huismus buiten je boekhouding."
    )
    expect(app.get_by_text("Woonstichting Noord")).to_have_count(0)
    expect(app.get_by_text("Supermarkt De Hoek")).to_have_count(0)
    expect(app.locator("[data-privaat]")).to_contain_text("is je privérekening")

    # Back to a business account: every line is on Bank again.
    app.locator("[data-privaat]").get_by_role("link", name="Wijzigen").click()
    expect(app.locator("h1")).to_contain_text("Rekening")
    expect(app.get_by_label("Privérekening")).to_be_checked()  # shows what is saved
    app.get_by_label("Privérekening").uncheck()
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("is weer een rekening van je zaak.")).to_be_visible()
    assert not PrivateAccount.objects.exists()
    app.locator("#niet-herkend > summary").click()
    expect(app.locator("#niet-herkend")).to_contain_text("Woonstichting Noord")

    # And private again, from the tile's link.
    app.locator("[data-privaat-link]").first.click()  # the only account with a balance
    expect(app.get_by_label("Privérekening")).not_to_be_checked()
    app.get_by_label("Privérekening").check()
    app.get_by_role("button", name="Opslaan").click()
    expect(app.get_by_text("is nu je privérekening, geen rekening van je zaak.")).to_be_visible()
    assert PrivateAccount.objects.filter(iban=PRIVATE_ACCOUNT).exists()
    expect(app.get_by_text("Woonstichting Noord")).to_have_count(0)
