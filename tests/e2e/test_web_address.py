# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A web address typed without https://: the browser lets it through and
Huismus completes it, for the website and the payment link."""

import pytest
from playwright.sync_api import expect

from huismus.business.models import Settings

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize(
    ("topic", "label", "field"),
    [("bedrijf", "Website", "website"), ("facturen", "Betaallink", "payment_link")],
)
def test_an_address_without_https_is_saved_with_it(app, topic, label, field):
    app.goto(f"{app.base}/instellingen/{topic}/")
    app.get_by_label(label).fill("www.voorbeeld.example")
    app.get_by_role("button", name="Opslaan", exact=True).press("Enter")
    expect(app.get_by_text("Instellingen opgeslagen.")).to_be_visible()
    expect(app.get_by_label(label)).to_have_value("https://www.voorbeeld.example")
    assert getattr(Settings.load(), field) == "https://www.voorbeeld.example"
