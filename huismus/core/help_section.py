# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding your way in the help: one page with a search field and every topic,
and around each topic its headings and its neighbours. The same in the app
(docs/design/ronde-hulp-in-de-app/) and on the Huismus site
(docs/design/ronde-hulp-op-de-site/), which only differ in their addresses."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from html import unescape

from django.utils.translation import gettext_lazy as _

from huismus.core import help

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


def contents(html: str) -> list[tuple[str, str]]:
    """(anchor, heading) of every h2 of a help page, for "Op deze pagina"."""
    return [
        (anchor, unescape(re.sub(r"<[^>]+>", "", heading)))
        for anchor, heading in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', html, re.S)
    ]


@dataclass(frozen=True)
class HelpSection:
    language: str
    topics: tuple[str, ...]
    # The address of a topic, with an optional "#heading-id".
    link: Callable[[str, str], str]
    # Where help.js gets what it searches in (core.help_search).
    search_file: str

    def topic(self, slug: str) -> dict[str, str]:
        title = help.title(slug, self.language)
        name = SHORT_NAMES[self.language].get(slug) or title.removeprefix(
            _MOVING_FROM[self.language]
        )
        return {"slug": slug, "url": self.link(slug, ""), "name": name}

    def groups(self, current: str = "") -> list[dict]:
        """Every topic under its group."""
        return [
            {
                "title": group.title,
                "topics": [self.topic(slug) for slug in group.topics],
                "current": current in group.topics,
                # Twice as long as the others: over two columns.
                "wide": help.SWITCHING in group.topics,
            }
            for group in help.groups(self.topics)
        ]

    def overview(self) -> dict:
        """The first page: the search field, "Snel naar" and every topic."""
        return {
            "groups": self.groups(),
            "quick": [
                (self.link(slug, anchors[self.language]), name) for name, slug, anchors in QUICK
            ],
            "search_file": self.search_file,
        }

    def around(self, page: help.HelpPage) -> dict:
        """What stands around a topic: its group, its headings and its neighbours."""
        groups = self.groups(page.slug)
        at = self.topics.index(page.slug)
        is_last = at + 1 == len(self.topics)
        return {
            "groups": groups,
            "group_title": next(group["title"] for group in groups if group["current"]),
            "contents": contents(page.html),
            "previous": self.topic(self.topics[at - 1]) if at else None,
            "next": None if is_last else self.topic(self.topics[at + 1]),
            "search_file": self.search_file,
        }
