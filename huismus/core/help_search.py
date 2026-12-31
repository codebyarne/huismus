# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Searching the help, in the app and on the Huismus site
(docs/design/ronde-hulp-in-de-app/, docs/design/ronde-hulp-op-de-site/).

The browser searches: static/core/help.js fetches one file per language, made
here from the help pages, the first time someone goes to the search field. So
it also works on the static site, and without internet in the app. What you
type goes nowhere. A result is a part of a page (a heading with its text), so it
lands on the answer and not on top of a long page.
"""

import json
from collections.abc import Callable
from html.parser import HTMLParser

from huismus.core import help

# Everyday words for what Huismus calls something else: {typed: the words the
# help uses}. Someone who doesn't know the term still finds the page.
# tests/website/test_help_section.py checks that the help has the words.
WORDS = {
    "nl": {
        "laptop": ("computer",),
        "pc": ("computer", "windows"),
        "macbook": ("mac", "computer"),
        "mobiel": ("telefoon",),
        "iphone": ("iphone", "telefoon"),
        "android": ("telefoon",),
        "bon": ("bonnetje",),
        "kassabon": ("bonnetje",),
        "kosten": ("kosten", "uitgave"),
        "inkoop": ("uitgave",),
        "backup": ("back up",),
        "reservekopie": ("back up",),
        "herstellen": ("herstel", "terugzetten"),
        "aanmaning": ("herinnering",),
        "debiteur": ("klant",),
        "relatie": ("klant",),
        "product": ("artikel",),
        "belasting": ("btw", "belasting"),
        "btwvrij": ("vrijgesteld",),
        "email": ("mail",),
        "smtp": ("mailserver", "smtp"),
        "urenregistratie": ("uren",),
        "rit": ("rit", "kilometer"),
        "auto": ("kilometer",),
        "briefpapier": ("briefpapier", "huisstijl"),
        "logo": ("logo", "huisstijl"),
        "accountant": ("boekhouder",),
        "chatgpt": ("chatgpt", "ai assistent"),
        "update": ("update", "bijwerken"),
        "sync": ("koppel", "meekijker"),
        "synchroniseren": ("koppel", "meekijker"),
    },
    "en": {
        "laptop": ("computer",),
        "pc": ("computer", "windows"),
        "two": ("second",),
        "macbook": ("mac", "computer"),
        "mobile": ("phone",),
        "android": ("phone",),
        "cost": ("cost", "expense"),
        "purchase": ("expense",),
        "restore": ("restor",),
        "dunning": ("reminder",),
        "client": ("customer",),
        "item": ("product",),
        "tax": ("vat", "tax"),
        "email": ("mail",),
        "timesheet": ("hours",),
        "car": ("mileage",),
        "logo": ("logo", "branding"),
        "bookkeeper": ("bookkeeper", "accountant"),
        "chatgpt": ("chatgpt", "ai assistant"),
        "upgrade": ("update",),
        "sync": ("link", "viewer"),
    },
}

# Words that say nothing about the subject: "hoe zet ik een factuur om" looks
# for "zet", "factuur" and "om".
SKIPPED = {
    "nl": (
        "aan de dat die dit doe een en er ga hebben heb heeft het hoe huismus ik in is je kan "
        "kun kunnen mag met mij mijn moet naar niet nog of om op te van via voor waar waarom "
        "wat werkt wil worden"
    ),
    "en": (
        "a an and are at can do does for from have how huismus i in is it me my not of on or "
        "should that the this to want what where why with you your"
    ),
}


class _Parts(HTMLParser):
    """The parts of a help page: [heading, anchor, text], the text before the
    first heading under the page's own title. Without the blocks to copy
    (<pre>): long, and the same on every page about moving from a package."""

    def __init__(self, title: str):
        super().__init__()
        self.parts = [[title, "", ""]]
        self._in_heading = False
        self._in_pre = False

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self.parts.append(["", dict(attrs).get("id") or "", ""])
            self._in_heading = True
        elif tag == "pre":
            self._in_pre = True

    def handle_endtag(self, tag):
        if tag in ("h2", "h3"):
            self._in_heading = False
        elif tag == "pre":
            self._in_pre = False
        if tag in ("p", "li", "td", "th"):
            self.parts[-1][2] += " "

    def handle_data(self, data):
        if not self._in_pre:
            self.parts[-1][0 if self._in_heading else 2] += data


def parts(slug: str, language: str) -> list[list[str]]:
    page = help.render(slug, language)
    parser = _Parts(page.title)
    parser.feed(page.html)
    return [[heading, anchor, " ".join(text.split())] for heading, anchor, text in parser.parts]


def index(language: str, topics: tuple[str, ...], link: Callable[[str], str]) -> str:
    """The file help.js searches in: per topic its title, its address (`link`)
    and its parts."""
    return json.dumps(
        {
            "topics": [
                {
                    "title": help.title(slug, language),
                    "url": link(slug),
                    "parts": parts(slug, language),
                    **({"history": True} if slug == help.WHATS_NEW else {}),
                }
                for slug in topics
            ],
            "words": WORDS[language],
            "skipped": SKIPPED[language].split(),
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
