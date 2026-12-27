# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Accepting a quote by mail (SPEC.md M10, #559).

Below the message of a mailed quote comes one line with a link. The link
opens a filled-in mail from the customer to the user: a mailto: address, so
nothing is on the internet. Huismus reads no mailbox: the user records the
answer with Accepteren.
"""

from urllib.parse import quote as percent_encode

from django.template.defaultfilters import linebreaksbr
from django.utils import translation
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import gettext as _

from huismus.core.templatetags.money import money


def offers_accept_link(document, *, reminder=False) -> bool:
    """Whether the mail can carry the line: only while the quote can be
    accepted (quoting.accept_quote). A sent quote past its date still can."""
    return not reminder and document.kind == "quote" and document.status == "sent"


def _line(link: SafeString) -> SafeString:
    """The line as HTML, with `link` for the words the customer clicks."""
    return format_html(
        _(
            "Akkoord met deze offerte? Klik op {link} en verstuur de mail die dan opent. "
            'Antwoorden met "akkoord" kan ook.'
        ),
        link=link,
    )


def _answer_link(document, address: str) -> str:
    """The mailto: that opens the customer's answer. The amount is the stored
    total, as in the mail text (mailing.default_message)."""
    amount = money(document.total_cents)
    if document.tax_cents:
        amount = _("%(amount)s incl. btw") % {"amount": amount}
    subject = _("Akkoord met offerte %(number)s") % {"number": document.number}
    body = _("Ik ga akkoord met offerte %(number)s van %(amount)s.") % {
        "number": document.number,
        "amount": amount,
    }
    return (
        f"mailto:{percent_encode(address, safe='@')}"
        f"?subject={percent_encode(subject, safe='')}&body={percent_encode(body, safe='')}"
    )


def plain_line(document) -> str:
    """The line for a mail program without markup: no link, it would be
    unreadably long there."""
    with translation.override(document.language):
        return _('Akkoord met deze offerte? Antwoord op deze mail met "akkoord".')


def with_accept_line(document, body: str, address: str) -> tuple[str, str]:
    """The message with the line below it, as plain text and as HTML. No
    colours, fonts or images: the customer's mail program decides."""
    plain = f"{body.rstrip()}\n\n{plain_line(document)}"
    with translation.override(document.language):
        link = format_html(
            '<a href="{}">{}</a>', _answer_link(document, address), _("Akkoord geven")
        )
        html = format_html(
            '<!DOCTYPE html>\n<html lang="{}"><body><p>{}</p>\n<p>{}</p></body></html>\n',
            document.language,
            linebreaksbr(body.rstrip(), autoescape=True),
            _line(link),
        )
    return plain, html


def help_text(document) -> SafeString:
    """What the tick on the mail page adds: the line in the language of the
    quote, the rest in that of the app. The link is only bold here: there
    is nothing to click yet."""
    with translation.override(document.language):
        line = _line(
            format_html('<strong style="color:var(--text)">{}</strong>', _("Akkoord geven"))
        )
    lang = mark_safe("")  # noqa: S308 (empty)
    if document.language != translation.get_language():
        lang = format_html(' lang="{}"', document.language)
    return format_html(
        _(
            "Met dit vinkje komt onder je bericht: “{line}” "
            "Krijg je akkoord, klik dan bij de offerte zelf op Accepteren."
        ),
        line=format_html("<span{}>{}</span>", lang, line),
    )
