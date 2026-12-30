# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The terms and conditions with a quote (SPEC.md M55) as a user meets them:
chosen in Instellingen › Mailen, a tick on the mail page, a link on the
timeline. With a file name that has no place to break, on the narrowest
phone, in both languages."""

import pytest
from django.core import mail
from playwright.sync_api import expect

from huismus.business import smtp, terms
from huismus.business.models import Settings
from huismus.documents.models import Document, DocumentLine
from huismus.documents.quoting import send_quote

pytestmark = pytest.mark.django_db(transaction=True)

LONG = "Algemene_leverings_en_betalingsvoorwaarden_" * 3 + "2027.pdf"


def _quote(contact):
    business = Settings.load()
    business.smtp_provider = "gmail"
    business.smtp_host = "smtp.gmail.com"
    business.smtp_port = 587
    business.smtp_security = "starttls"
    business.smtp_username = "voorbeeld@example.invalid"
    business.save()
    smtp.set_password("test-app-password-not-real")
    contact.email = "korrel@example.invalid"
    contact.save()
    draft = Document.objects.create(kind="quote", status="draft", contact=contact)
    DocumentLine.objects.create(document=draft, description="Gesprek", unit_price_cents=9500)
    return send_quote(draft)


def _fits(page):
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize("width", [360, 1440])
def test_choose_the_terms_mail_a_quote_and_find_them_back(app, contact, width, language):
    app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
    app.set_viewport_size({"width": width, "height": 900})
    quote = _quote(contact)
    app.goto(f"{app.base}/instellingen/mailen/")
    card = app.locator("#voorwaarden")
    card.locator("input[type=file]").set_input_files(
        {"name": LONG, "mimeType": "application/pdf", "buffer": b"%PDF-1.4 test"}
    )
    # Chosen, not saved yet: its name is in the box at once.
    expect(app.locator("#gekozen-voorwaarden")).to_have_text(LONG)
    _fits(app)
    # "Herstellen" lets go of the file, and says so.
    app.locator("button[type=reset][form=instellingen]").click()
    expect(app.locator("#gekozen-voorwaarden")).to_be_empty()
    card.locator("input[type=file]").set_input_files(
        {"name": LONG, "mimeType": "application/pdf", "buffer": b"%PDF-1.4 test"}
    )
    app.locator("button[type=submit][form=instellingen]").click()
    expect(card.locator("a.f-name")).to_have_text(LONG)
    _fits(app)
    remove = card.get_by_role(
        "checkbox",
        name="Algemene voorwaarden verwijderen"
        if language == "nl"
        else "Delete terms and conditions",
    )
    bin_ = card.locator(".remove-toggle")
    bin_.click()
    expect(remove).to_be_checked()
    bin_.click()
    expect(remove).not_to_be_checked()

    app.goto(f"{app.base}/offertes/{quote.pk}/mailen/")
    tick = app.locator("#voorwaarden-mee")
    expect(tick.get_by_role("checkbox")).to_be_checked()
    expect(tick).to_contain_text(LONG)
    _fits(app)
    app.locator("button[type=submit][form=mailen]").click()
    link = app.locator(".timeline a", has_text=LONG)
    expect(link).to_be_visible()
    _fits(app)
    assert mail.outbox[0].attachments[1][0] == LONG
    assert app.request.get(app.base + link.get_attribute("href")).body() == b"%PDF-1.4 test"


def test_when_the_pdf_is_gone_clearing_the_tick_sends_it(app, contact):
    quote = _quote(contact)
    kept = terms.store("Voorwaarden.pdf", b"%PDF-1.4 weg")
    Settings.objects.update(terms_name=kept.name, terms_sha256=kept.sha256)
    kept.path.unlink()

    app.goto(f"{app.base}/offertes/{quote.pk}/mailen/")
    app.get_by_label("Onderwerp").fill("Mijn eigen onderwerp")
    app.get_by_role("button", name="Versturen").click()
    expect(app.get_by_role("alert")).to_contain_text("staan niet meer in Huismus")
    expect(app.get_by_label("Onderwerp")).to_have_value("Mijn eigen onderwerp")
    assert not mail.outbox

    app.locator("#voorwaarden-mee").get_by_role("checkbox").uncheck()
    app.get_by_role("button", name="Versturen").click()
    expect(app.locator(".timeline")).to_contain_text("Gemaild naar")
    assert len(mail.outbox) == 1
