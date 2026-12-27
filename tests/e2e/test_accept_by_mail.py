# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Accepting a quote by mail (SPEC.md M10, #559): the tick on the mail page,
the mail as the customer opens it, and Accepteren after the answer."""

import re

import pytest
from django.core import mail
from playwright.sync_api import expect

from tests.e2e.test_terms import _fits, _quote

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize("width", [360, 1440])
def test_mail_a_quote_with_the_link_and_record_the_answer(app, contact, width, language):
    app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
    app.set_viewport_size({"width": width, "height": 900})
    quote = _quote(contact)
    app.goto(f"{app.base}/offertes/{quote.pk}/mailen/")
    block = app.locator("#akkoord-mee")
    expect(block.get_by_role("checkbox")).to_be_checked()
    # The line is Dutch, like the quote, also in an English app.
    expect(block).to_contain_text("Akkoord met deze offerte? Klik op Akkoord geven")
    expect(block.get_by_role("link")).to_have_count(0)
    _fits(app)
    app.locator("button[type=submit][form=mailen]").click()
    expect(app.locator(".timeline")).to_contain_text("korrel@example.invalid")

    [(html, _mimetype)] = mail.outbox[0].alternatives
    customer = app.context.new_page()
    customer.set_content(html)
    link = customer.get_by_role("link", name="Akkoord geven")
    expect(link).to_have_attribute("href", re.compile(r"^mailto:[^?]+\?subject=Akkoord%20met"))
    customer.close()

    # The answer came in: the user records it.
    name = "Accepteren" if language == "nl" else "Accept"
    app.get_by_role("button", name=name, exact=True).first.click()
    expect(app.locator(".pill-quote-accepted").first).to_be_visible()
    app.goto(f"{app.base}/offertes/{quote.pk}/mailen/")
    expect(app.locator("#mailen")).to_be_visible()
    expect(app.locator("#akkoord-mee")).to_have_count(0)


def test_clearing_the_tick_leaves_the_line_out(app, contact):
    quote = _quote(contact)
    app.goto(f"{app.base}/offertes/{quote.pk}/mailen/")
    app.locator("#akkoord-mee").get_by_role("checkbox").uncheck()
    app.get_by_role("button", name="Versturen").click()
    expect(app.locator(".timeline")).to_contain_text("Gemaild naar")
    [message] = mail.outbox
    assert "Akkoord" not in message.body and not getattr(message, "alternatives", [])
