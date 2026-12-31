# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""No new screen or setting without an explanation in the help (owner, 2026-12-31).

docs/hulp/schermen.toml names every URL of the app with the help topic and
heading that explains it, or the reason why there is nothing to explain. And
every label on a settings page has to be in the topic Instellingen, in both
languages. So a new page or a new switch can't reach main before someone wrote
what it does. Whether the explanation is any good, a person still has to judge.
"""

import re
import tomllib
from html.parser import HTMLParser

import pytest
from django.conf import settings as django_settings
from django.utils import translation

from huismus.business import topics
from huismus.business.models import Settings
from huismus.core import help
from huismus.core.desktop import START_PATH
from tests.core.routes import app_routes

REGISTER = help.HELP_DIR / "schermen.toml"


def _register():
    data = tomllib.loads(REGISTER.read_text(encoding="utf-8"))
    return data["uitleg"], data["geen_uitleg"]


def test_every_url_is_explained_or_has_a_reason():
    explained, without = _register()
    known = set(explained) | {route for group in without for route in group["adressen"]}
    missing = sorted(app_routes() - known)
    assert not missing, (
        f"Nieuw adres dat niet in docs/hulp/schermen.toml staat: {missing}. Is het iets wat "
        "de gebruiker ziet of doet, leg het dan uit in docs/hulp/ (nl en en) en zet het adres "
        "onder [uitleg] met het onderwerp en het kopje. Valt er niets uit te leggen, zet het "
        "dan onder [[geen_uitleg]] bij de reden."
    )


def test_no_url_twice_and_none_gone():
    explained, without = _register()
    listed = [*explained, *(route for group in without for route in group["adressen"])]
    doubles = sorted({r for r in listed if listed.count(r) > 1})
    assert not doubles, f"Staat meer dan één keer in docs/hulp/schermen.toml: {doubles}"
    gone = sorted(set(listed) - app_routes())
    assert not gone, f"Staat in docs/hulp/schermen.toml maar bestaat niet meer: {gone}"
    assert all(group["waarom"].strip() for group in without)


def test_every_explanation_exists():
    explained, _ = _register()
    for route, place in explained.items():
        slug, _hash, heading = place.partition("#")
        assert slug in help.TOPICS, f"{route}: geen hulponderwerp {slug}"
        if heading:
            assert f'id="{heading}"' in help.render(slug, "nl").html, (
                f"{route}: docs/hulp/{slug}.nl.md heeft geen kopje #{heading}"
            )


class _Labels(HTMLParser):
    """The name of every field, switch and choice on a settings page: the first
    text in each <label> inside <main>. What follows it there is "(optioneel)"
    or a line of help."""

    def __init__(self):
        super().__init__()
        self.in_main = False
        self.in_label = False
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
        elif tag == "label":
            self.in_label = self.in_main

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
        elif tag == "label":
            self.in_label = False

    def handle_data(self, data):
        if self.in_label and data.strip():
            # One label for two answers (Instellingen, Btw): "Tekst bij geen btw / …".
            self.found.extend(data.split(" / "))
            self.in_label = False


# A file field's label is its button or drop area; the setting is the card's
# heading. Of the two languages, the page shows the other under its own name.
NOT_A_NAME = {
    "nl": ("kiezen", "sleep je voorwaarden hierheen", "english"),
    "en": ("choose", "drag your terms here", "nederlands"),
}


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[*`]", "", text).split()).lower()


@pytest.mark.django_db
@pytest.mark.parametrize("language", help.LANGUAGES)
def test_every_setting_is_in_the_topic_instellingen(client, settings, language):
    # As the window of the desktop app: only there is the page Wachtwoord.
    settings.DESKTOP = True
    settings.WINDOW_TOKEN = "window-token-for-this-test"  # nosec B105: only in this test
    client.get(START_PATH, {"token": settings.WINDOW_TOKEN})
    client.cookies[django_settings.LANGUAGE_COOKIE_NAME] = language
    explanation = _plain(help.source("instellingen", language))
    missing = {}
    with translation.override(language):
        cards = topics.cards(Settings.load())
        assert len(cards) == len(topics.ICONS), "Niet elke kaart van Instellingen is er"
        for card in cards:
            response = client.get(card["url"])
            assert response.status_code == 200, card["url"]
            labels = _Labels()
            labels.feed(response.content.decode())
            names = {_plain(name) for name in [str(card["title"]), *labels.found]}
            absent = sorted(
                name
                for name in names
                if name not in explanation and not name.startswith(NOT_A_NAME[language])
            )
            if absent:
                missing[card["slug"]] = absent
    assert not missing, (
        f"Niet uitgelegd in docs/hulp/instellingen.{language}.md: {missing}. Zet bij elke "
        "instelling wat ze doet, wat de standaard is en wanneer je haar wijzigt, met de "
        "naam zoals die op het scherm staat."
    )
