# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hulp on the Huismus site as documentation (docs/design/ronde-hulp-op-de-site/,
owner 2026-12-31): one page with every topic and a search field, and around
each topic the list of all topics, its headings and the next one."""

import re
from html import unescape

from django.utils.translation import gettext_lazy as _

from huismus.core import help
from huismus.core.site_urls import help_url

from . import search

# "Feedback geven" asks you to fill in the form below it, which only the app has.
TOPICS = tuple(slug for slug in help.TOPICS if slug != help.FEEDBACK)

# In a list of topics a shorter name than the title of the page, where the
# heading of the group already says the rest.
SHORT_NAMES = {
    "nl": {
        "overstappen": "Overstappen, stap voor stap",
        "importeren": "Een ander pakket",
        "kor-en-btw": "KOR en btw",
    },
    "en": {
        "overstappen": "Moving, step by step",
        "importeren": "Another bookkeeping app",
        "kor-en-btw": "KOR and VAT",
    },
}
_MOVING_FROM = {"nl": "Overstappen uit ", "en": "Moving from "}

# "Snel naar" on Hulp: what people ask the maker most, each to the heading
# that answers it.
QUICK = (
    (
        _("Twee computers"),
        "apparaten",
        {"nl": "#hoofdapparaat-en-meekijker", "en": "#main-device-and-viewer"},
    ),
    (_("Zonder btw factureren"), "kor-en-btw", {"nl": "", "en": ""}),
    (_("Overstappen uit Moneybird"), "moneybird", {"nl": "", "en": ""}),
    (
        _("Back-up terugzetten"),
        "back-ups",
        {"nl": "#een-back-up-terugzetten", "en": "#restoring-a-backup"},
    ),
)


def topic(slug: str, language: str) -> dict[str, str]:
    title = help.title(slug, language)
    name = SHORT_NAMES[language].get(slug) or title.removeprefix(_MOVING_FROM[language])
    return {"slug": slug, "url": help_url(language, slug), "name": name}


def groups(language: str, current: str = "") -> list[dict]:
    """Every topic under its group, for Hulp and the list next to a topic."""
    return [
        {
            "title": group.title,
            "topics": [topic(slug, language) for slug in group.topics],
            "current": current in group.topics,
            # Twice as long as the others: over two columns.
            "wide": help.SWITCHING in group.topics,
        }
        for group in help.groups(TOPICS)
    ]


def contents(html: str) -> list[tuple[str, str]]:
    """(anchor, heading) of every h2 of a help page, for "Op deze pagina"."""
    return [
        (anchor, unescape(re.sub(r"<[^>]+>", "", heading)))
        for anchor, heading in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', html, re.S)
    ]


def around(slug: str, language: str, html: str) -> dict:
    """What stands around a help page: the topics, its headings and its neighbours."""
    in_groups = groups(language, slug)
    at = TOPICS.index(slug)
    return {
        "groups": in_groups,
        "group_title": next(group["title"] for group in in_groups if group["current"]),
        "contents": contents(html),
        "previous": topic(TOPICS[at - 1], language) if at else None,
        "next": topic(TOPICS[at + 1], language) if at + 1 < len(TOPICS) else None,
        "search_file": search_file(language),
    }


def search_file(language: str) -> str:
    return "/" + search.file_name(language)


def overview(language: str) -> dict:
    """The first page of Hulp: the search field, "Snel naar" and every topic."""
    return {
        "groups": groups(language),
        "quick": [
            (help_url(language, slug, anchors[language]), name) for name, slug, anchors in QUICK
        ],
        "search_file": search_file(language),
    }
