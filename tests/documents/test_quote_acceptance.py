# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: F811 (the fixtures of test_mailing)
"""Accepting a quote by mail (SPEC.md M10, #559): a line below the message
with a link that opens a filled-in mail back to the user."""

import datetime
import re
from html import unescape
from urllib.parse import parse_qs, urlsplit

import pytest
from django.core import mail

from huismus.business.models import Settings
from huismus.documents.models import EmailLog
from huismus.documents.quoting import accept_quote, decline_quote, expire_quote
from tests.documents.test_mailing import (  # noqa: F401
    _as_stored,
    _invoice,
    _mail_url,
    _post,
    _quote,
    business_settings,
    client_in,
)

pytestmark = pytest.mark.django_db

PLAIN = 'Akkoord met deze offerte? Antwoord op deze mail met "akkoord".'
TICK = "Ook een link om akkoord te geven meesturen"


def _html(message) -> str:
    [(content, mimetype)] = message.alternatives
    assert mimetype == "text/html"
    return content


def _answer(message) -> tuple[str, str, str]:
    """To, subject and text of the mail the link opens."""
    [href] = re.findall(r'href="([^"]+)"', _html(message))
    link = urlsplit(unescape(href))
    assert link.scheme == "mailto"
    # A mail program reads "+" as a plus, not as a space.
    assert "+" not in link.query
    fields = parse_qs(link.query, strict_parsing=True)
    return link.path, fields["subject"][0], fields["body"][0].replace("\xa0", " ")


def test_the_customer_gets_a_link_that_opens_a_filled_in_mail(client_in):
    quote = _quote()
    before = _as_stored(quote)

    assert _post(client_in, quote, body="Hoi,\r\n\r\nGroet", accept_link="on").status_code == 302

    [message] = mail.outbox
    assert message.body.splitlines() == ["Hoi,", "", "Groet", "", PLAIN]
    html = _html(message)
    assert "Hoi,<br><br>Groet" in html
    assert ">Akkoord geven</a> en verstuur de mail die dan opent." in html
    to, subject, text = _answer(message)
    assert to == "info@example.invalid"
    assert subject == f"Akkoord met offerte {quote.number}"
    assert text.startswith(f"Ik ga akkoord met offerte {quote.number} van € ")
    # The log has what went out, and the quote is as it was.
    assert EmailLog.objects.get().body == message.body
    assert _as_stored(quote) == before


def test_an_english_quote_has_an_english_line_in_a_dutch_app(client_in):
    quote = _quote(language="en")
    page = client_in.get(_mail_url(quote)).content.decode()
    assert TICK in page and '<span lang="en">Happy with this quote?' in page

    _post(client_in, quote, accept_link="on")

    [message] = mail.outbox
    assert message.body.endswith('Happy with this quote? Reply to this e-mail with "accepted".')
    assert ">Accept quote</a>" in _html(message)
    _to, subject, text = _answer(message)
    assert subject == f"Quote {quote.number} accepted"
    assert text.startswith(f"I accept quote {quote.number} for € ")


@pytest.mark.parametrize(("tax_cents", "suffix"), [(0, "."), (2100, " incl. btw.")])
def test_the_amount_says_incl_vat_only_with_vat_on_the_quote(client_in, tax_cents, suffix):
    quote = _quote()
    type(quote).objects.filter(pk=quote.pk).update(total_cents=12100, tax_cents=tax_cents)

    _post(client_in, quote, accept_link="on")

    assert _answer(mail.outbox[0])[2] == (
        f"Ik ga akkoord met offerte {quote.number} van € 121,00{suffix}"
    )


def test_what_the_user_types_is_no_html(client_in):
    _post(client_in, _quote(), body="<b>5 < 6 & 7</b>", accept_link="on")
    assert "&lt;b&gt;5 &lt; 6 &amp; 7&lt;/b&gt;" in _html(mail.outbox[0])


def test_the_link_carries_any_number_and_address(client_in):
    Settings.objects.update(smtp_from_email="a&b+c@example.invalid")
    quote = _quote()
    type(quote).objects.filter(pk=quote.pk).update(number="O&F #1/50%")

    _post(client_in, quote, accept_link="on")

    to, subject, _text = _answer(mail.outbox[0])
    assert to == "a%26b%2Bc@example.invalid"
    assert subject == "Akkoord met offerte O&F #1/50%"


def test_without_the_tick_the_mail_is_as_before(client_in):
    _post(client_in, _quote(), body="Zie bijlage.")
    [message] = mail.outbox
    assert message.body == "Zie bijlage." and not getattr(message, "alternatives", [])


def test_the_tick_is_on_and_tells_what_it_adds(client_in):
    page = client_in.get(_mail_url(_quote())).content.decode()
    box = (
        page.split('id="id_accept_link"')[0].rsplit("<input", 1)[1]
        + page.split('id="id_accept_link"')[1].split(">")[0]
    )
    assert TICK in page and "checked" in box and 'aria-describedby="id_accept_link-help"' in box
    text = page.split('id="id_accept_link-help"')[1].split("</div>")[0]
    assert "Met dit vinkje komt onder je bericht:" in text
    assert "<strong" in text and "<a" not in text


def test_a_failed_mail_keeps_the_tick_off(client_in, monkeypatch):
    def refuse(self, messages):
        raise ConnectionRefusedError("nee")

    monkeypatch.setattr("django.core.mail.backends.locmem.EmailBackend.send_messages", refuse)
    page = _post(client_in, _quote(), body="Mijn tekst").content.decode()
    assert "Mijn tekst" in page
    assert "checked" not in page.split('id="id_accept_link"')[1].split(">")[0]


def test_a_quote_past_its_date_can_still_be_accepted_by_mail(client_in):
    quote = _quote(expiry_date=datetime.date(2020, 1, 1))
    assert quote.status == "sent"
    assert TICK in client_in.get(_mail_url(quote)).content.decode()


@pytest.mark.parametrize("answer", [accept_quote, decline_quote, expire_quote])
def test_no_link_once_accepting_is_no_longer_possible(client_in, answer):
    quote = _quote()
    # The form was open in another tab.
    answer(quote)
    assert TICK not in client_in.get(_mail_url(quote)).content.decode()
    _post(client_in, quote, body="Zie bijlage.", accept_link="on")
    [message] = mail.outbox
    assert message.body == "Zie bijlage." and not getattr(message, "alternatives", [])


def test_an_invoice_never_gets_the_link(client_in):
    invoice = _invoice()
    assert TICK not in client_in.get(_mail_url(invoice)).content.decode()
    _post(client_in, invoice, accept_link="on")
    assert not getattr(mail.outbox[0], "alternatives", [])
