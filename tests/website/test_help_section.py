# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hulp on the site as documentation (docs/design/ronde-hulp-op-de-site/):
what is in the pages and in the file the browser searches. Searching itself is
in tests/e2e/test_site_hulp.py."""

import json
import re

import pytest
from django.core.management import call_command

from huismus.core import help, help_search, help_section
from huismus.website import pages


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    return out


def _html(out, address):
    return (out / address.strip("/") / "index.html").read_text(encoding="utf-8")


def _index(out, language):
    return json.loads((out / f"hulp-zoeken.{language}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_every_result_goes_to_a_heading_that_exists(out, language):
    index = _index(out, language)
    assert [topic["url"] for topic in index["topics"]] == [
        pages.help_url(language, slug) for slug in pages.TOPICS
    ]
    for topic in index["topics"]:
        html = _html(out, topic["url"])
        for heading, anchor, _text in topic["parts"]:
            assert heading
            assert not anchor or f'id="{anchor}"' in html, (topic["url"], anchor)


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_an_everyday_word_leads_to_a_word_the_help_uses(language):
    text = " ".join(
        re.sub(r"[^a-z0-9]+", " ", f"{heading} {body}".lower())
        for slug in pages.TOPICS
        for heading, _anchor, body in help_search.parts(slug, language)
    )
    for typed, meant in help_search.WORDS[language].items():
        for word in meant:
            assert f" {word}" in text, (typed, word)


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_go_to_leads_to_headings_that_exist(out, language):
    for _name, slug, anchors in help_section.QUICK:
        anchor = anchors[language].removeprefix("#")
        assert not anchor or f'id="{anchor}"' in _html(out, pages.help_url(language, slug))


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_a_topic_has_every_topic_beside_it_and_its_own_headings(out, language):
    for slug in pages.TOPICS:
        html = _html(out, pages.help_url(language, slug))
        side = html.split('class="help-topics"')[1].split("</nav>")[0]
        for other in pages.TOPICS:
            assert f'href="{pages.help_url(language, other)}"' in side
        assert side.count('aria-current="page"') == side.count("<details open>") == 1
        article = html.split('<article class="help-text">')[1].split("</article>")[0]
        headings = re.findall(r'<h2 id="([^"]+)"', article)
        if headings:
            contents = html.split('class="help-contents"')[1].split("</nav>")[0]
            assert re.findall(r'href="#([^"]+)"', contents) == headings


def test_previous_and_next_walk_through_every_topic(out):
    address, seen = pages.help_url("nl", pages.TOPICS[0]), []
    while address:
        seen.append(address)
        found = re.search(r'<a class="next" href="([^"]+)"', _html(out, address))
        address = found and found[1]
    assert seen == [pages.help_url("nl", slug) for slug in pages.TOPICS]


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_help_is_in_the_menu_and_only_its_pages_have_the_script(out, language):
    menu = _html(out, pages.home_url(language)).split('id="site-nav"')[1].split("</nav>")[0]
    assert f'href="{pages.help_url(language)}"' in menu
    for page in out.rglob("*.html"):
        address = f"/{page.parent.relative_to(out)}/"
        html = page.read_text(encoding="utf-8")
        scripts = re.findall(r"<script[^>]*src=[^>]*>", html)
        in_help = address.startswith(("/hulp/", "/en/help/"))
        assert scripts == (['<script type="module" src="/help.js">'] if in_help else []), page


def test_without_a_script_there_is_no_search_field(out):
    for address in ("/hulp/", "/hulp/back-ups/"):
        field = re.search(r'<div class="help-search[^>]*>', _html(out, address))[0]
        assert field.endswith(" hidden>")
