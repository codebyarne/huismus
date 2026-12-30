# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Veelgestelde vragen on the site (huismus/website/faq.py): all of them on
their own page, a few on the home page, and the same texts for search engines."""

import html
import json
import re

import pytest
from django.core.management import call_command
from django.utils import translation

from huismus.core import help
from huismus.core.site_urls import guides_url, questions_url
from huismus.website import faq, pages


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    call_command("build_site", str(out))
    return out


def _html(out, address):
    return (out / address.strip("/") / "index.html").read_text(encoding="utf-8")


def _faq_data(page):
    found = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    return [data for data in map(json.loads, found) if data["@type"] == "FAQPage"]


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_the_questions_page_has_every_question_with_its_own_anchor(out, language):
    page = _html(out, questions_url(language))
    with translation.override(language):
        for item in faq.QUESTIONS:
            assert f'id="{item.anchor}"' in page
            assert str(item.question) in html.unescape(page)
    assert page.count("<details") == len(faq.QUESTIONS)
    assert "<script" not in page.replace('<script type="application/ld+json">', "")


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_search_engines_get_exactly_the_texts_on_the_page(out, language):
    page = _html(out, questions_url(language))
    [data] = _faq_data(page)
    shown = html.unescape(page)
    questions = data["mainEntity"]
    assert len(questions) == len(faq.QUESTIONS)
    for question in questions:
        assert f"<span>{question['name']}</span>" in shown
        assert f"<p>{question['acceptedAnswer']['text']}</p>" in shown


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_every_answer_is_two_to_four_sentences_and_has_a_link(out, language):
    items = pages._faq(language)
    for item in items:
        sentences = re.findall(r"[^.?!]+[.?!](?=\s|$)", item["answer"])
        assert 2 <= len(sentences) <= 4, item["slug"]
        # Short enough for an assistant to quote whole (besluiten.md, 2026-12-19).
        assert len(item["answer"]) <= 400, item["slug"]
        assert item["url"].startswith("/") and "%(" not in item["answer"]


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_the_home_page_shows_a_few_and_links_to_all(out, language):
    page = _html(out, pages.home_url(language))
    shown = re.findall(r'id="(faq-[a-z]+)"', page)
    assert shown == [f"faq-{slug}" for slug in faq.ON_HOME]
    assert f'href="{questions_url(language)}"' in page
    # The data for search engines is on the questions page only.
    assert not _faq_data(page)
    # Between the block about the maker and the closing band.
    assert page.index("home-maker") < page.index("home-faq") < page.index('id="downloaden"')


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_uitleg_and_the_questions_are_in_the_foot_and_not_in_the_top_menu(out, language):
    for address in (pages.home_url(language), pages.why_url(language)):
        page = _html(out, address)
        top = page[page.index('id="site-nav"') : page.index("</nav>", page.index('id="site-nav"'))]
        foot = page[page.index('class="foot-nav"') :]
        assert guides_url(language) not in top
        assert guides_url(language) in foot
        assert questions_url(language) in foot


def test_every_link_target_of_an_answer_is_a_page_of_the_site(out):
    for language in help.LANGUAGES:
        for item in pages._faq(language):
            address, _hash, anchor = item["url"].partition("#")
            page = _html(out, address)
            if anchor:
                assert f'id="{anchor}"' in page


def test_an_ai_assistant_reads_every_question_with_its_whole_answer_in_llms_txt(out):
    """llms.txt carries the questions themselves, not just the page's address:
    an assistant quotes a short answer to one question (huismus-intern/besluiten.md,
    2026-12-19). Same texts as the page and its FAQPage data, in both languages."""
    text = (out / "llms.txt").read_text(encoding="utf-8")
    for language, heading in (("nl", "Veelgestelde vragen"), ("en", "Frequently asked questions")):
        part = text[text.index(f"### {heading}") :]
        part = part[: part.find("\n## ")] if "\n## " in part else part
        with translation.override(language):
            items = pages._faq(language)
        for item in items:
            assert f"#{item['anchor']}" in part, item["slug"]
            assert item["question"] in part and item["answer"] in part, item["slug"]
        assert part.count("\n- ") == len(faq.QUESTIONS)
