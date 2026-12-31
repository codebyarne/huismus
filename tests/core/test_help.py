# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hulp: docs/hulp/ shown in the app.

See huismus/core/help.py and huismus-intern/besluiten.md, 2026-10-31.
"""

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

from huismus.core import help

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)


@pytest.mark.parametrize("language", help.LANGUAGES)
@pytest.mark.parametrize("slug", help.TOPICS)
def test_every_topic_exists_in_both_languages_with_a_title(slug, language):
    text = help.source(slug, language)
    assert text.startswith("# ") and help.title(slug, language)


@pytest.mark.parametrize("language", help.LANGUAGES)
@pytest.mark.parametrize("slug", help.TOPICS)
def test_every_topic_starts_with_a_plain_paragraph_for_the_list(slug, language):
    summary = help.summary(slug, language)
    assert summary and not re.search(r"[#*`\[\]<>|]|^- ", summary), summary


def test_every_file_in_docs_hulp_is_a_topic():
    """A file nobody can reach in the app is a forgotten topic."""
    files = {path.name for path in help.HELP_DIR.glob("*.md")}
    expected = {f"{slug}.{language}.md" for slug in help.TOPICS for language in help.LANGUAGES}
    assert files == expected


LICENSES = "licenties"


@pytest.mark.parametrize("language", help.LANGUAGES)
@pytest.mark.parametrize("slug", help.TOPICS)
def test_help_links_only_to_help_pages_and_headings_that_exist(slug, language):
    """No SPEC.md, source code or GitHub: a user can't open those
    (huismus-intern/besluiten.md 2026-10-31), and an anchor must land on a heading."""
    html = help.render(slug, language).html
    for href in re.findall(r'href="([^"]+)"', html):
        if href.startswith("https://") and "github.com" not in href:
            continue
        if slug == LICENSES and href.startswith("https://"):
            # Licenties links the source, as the licenses ask: Huismus's own
            # (AGPL) and how the LGPL libraries are built (product-owner
            # agent 2026-12-07), also of the libraries on GitHub. Only this
            # page; links outside GitHub are skipped on every page above.
            continue
        target, _hash, anchor = href.partition("#")
        assert target in ("", *(help.url(other) for other in help.TOPICS)), href
        if anchor:
            other = target.removeprefix("/hulp/").strip("/") or slug
            assert f'id="{anchor}"' in help.render(other, language).html, href


@pytest.mark.parametrize("language", help.LANGUAGES)
@pytest.mark.parametrize("slug", help.TOPICS)
def test_no_code_block_inside_a_list(slug, language):
    """Python-Markdown doesn't see a fenced block inside a list item: the code
    runs together on one line and the numbering starts over (found by
    verify-e2e on Op een VPS, 2026-11-05). Write steps as headings instead."""
    indented_fences = [
        line for line in help.source(slug, language).splitlines() if re.match(r"\s+```", line)
    ]
    assert indented_fences == []
    outside_blocks = re.sub(r"<pre>.*?</pre>", "", help.render(slug, language).html, flags=re.S)
    assert not re.search(r"<code>[^<]*\n", outside_blocks)


def _instructions(slug: str, language: str) -> str:
    """The one block of instructions for an AI assistant on a package page."""
    blocks = re.findall(r"^```text\n(.*?)^```$", help.source(slug, language), re.M | re.S)
    assert len(blocks) == 1, slug
    return blocks[0]


# Where the part of the instructions that is the same on every package page
# starts: the line above the rules in docs/hulp/<package>.<language>.md.
SHARED_RULES = {"nl": "Zo vul je het sjabloon:", "en": "How to fill in the template:"}


def _shared_rules(slug: str, language: str) -> str:
    instructions = _instructions(slug, language)
    assert instructions.count(SHARED_RULES[language]) == 1, slug
    return instructions[instructions.index(SHARED_RULES[language]) :]


@pytest.mark.parametrize("language", help.LANGUAGES)
@pytest.mark.parametrize("slug", help.PACKAGES)
def test_every_package_page_gives_the_assistant_the_same_rules(slug, language):
    """Each package page has its own copy of the instructions, to copy in one
    go (issue #164). Only what goes where differs per package; the rules
    must not drift apart between the copies."""
    assert _shared_rules(slug, language) == _shared_rules(help.PACKAGES[0], language)


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_the_instructions_wrap_on_a_phone(language):
    """huismus.css wraps a ```text block (code.language-text), so the
    instructions can be read on a phone instead of scrolling sideways."""
    assert 'class="language-text"' in help.render(help.PACKAGES[0], language).html


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_the_instructions_name_the_files_of_the_template(language):
    """An assistant fills the template's files by name: a name the template
    doesn't have would be a file Huismus never reads."""
    from django.utils import translation

    from huismus.imports.own_format import template

    with translation.override(language):
        template_files = {name + ".csv" for name, _header, _rows in template._files()}
        readme = template.readme_name()
    for slug in help.PACKAGES:
        instructions = _instructions(slug, language)
        named = set(re.findall(r"[\w-]+\.csv", instructions))
        assert named <= template_files, (slug, named - template_files)
        assert readme in instructions, slug


def test_a_link_to_another_help_file_becomes_its_page():
    html = help.render("desktop-app", "nl").html
    assert 'href="/hulp/back-ups/"' in html
    assert ".md" not in html


def test_the_index_lists_every_topic_in_the_users_language(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("eigenaar", password="x" * 12))

    page = client.get(reverse("help:index")).content.decode()
    for slug in help.TOPICS:
        assert reverse("help:page", args=[slug]) in page
    assert help.summary("back-ups", "nl") in page

    client.cookies["django_language"] = "en"
    page = client.get(reverse("help:index")).content.decode()
    assert "Backups" in page and "Uitleg bij" not in page


def test_every_topic_is_in_exactly_one_group():
    """One list for the app and the site (issue #130): a topic outside a group
    would be missing from /hulp/, one in two groups would show twice."""
    in_groups = [slug for group in help.GROUPS for slug in group.topics]
    assert sorted(in_groups) == sorted(set(in_groups)) == sorted(help.TOPICS)


def test_a_group_without_topics_is_left_out():
    shown = help.groups(("moneybird", "docker"))
    assert [g.topics for g in shown] == [("moneybird",), ("docker",)]
    assert all(g.topics for g in help.groups())


def test_the_index_shows_the_groups_in_order_with_their_topics(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("eigenaar", password="x" * 12))

    page = client.get(reverse("help:index")).content.decode()
    headings = re.findall(r'<h2 id="help-group-\d+">([^<]+)</h2>', page)
    assert headings == [
        "Beginnen",
        "Overstappen",
        "Factureren",
        "Kosten en bank",
        "Btw en rapporten",
        "Back-ups en gegevens",
        "Installeren en bijwerken",
    ]
    # h1 → h2 (group) → h3 (card), no level skipped.
    assert page.count("<h3>") == len(help.TOPICS)
    assert page.index("<h1>") < page.index('<h2 id="help-group-1">') < page.index("<h3>")
    # Each card after its own heading and before the next one.
    sections = page.split('<section class="help-group"')[1:]
    for section, group in zip(sections, help.groups(), strict=True):
        for slug in group.topics:
            assert reverse("help:page", args=[slug]) in section

    client.cookies["django_language"] = "en"
    page = client.get(reverse("help:index")).content.decode()
    assert ">First steps</h2>" in page and ">VAT and reports</h2>" in page


def test_a_page_shows_the_markdown_with_ids_on_its_headings(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("eigenaar", password="x" * 12))

    page = client.get(reverse("help:page", args=["back-ups"])).content.decode()
    assert '<h2 id="een-map-koppelen">Een map koppelen</h2>' in page
    assert "<pre><code>docker run" in page

    client.cookies["django_language"] = "en"
    page = client.get(reverse("help:page", args=["back-ups"])).content.decode()
    assert '<h2 id="linking-a-folder">Linking a folder</h2>' in page


def test_an_unknown_topic_is_a_404(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("eigenaar", password="x" * 12))
    assert client.get("/hulp/bestaat-niet/").status_code == 404


@pytest.mark.parametrize("url", ["/hulp/", "/hulp/back-ups/"])
def test_help_needs_a_login(client, url):
    response = client.get(url)
    assert response.status_code == 302 and "/login/" in response["Location"]


def test_no_screen_links_to_github_for_an_explanation():
    """The explanation belongs to the version someone runs, and the repo is
    private (huismus-intern/besluiten.md 2026-10-31). Release pages stay: core.updates."""
    sources = [*ROOT.glob("huismus/templates/**/*.html")]
    sources += ROOT.glob("huismus/**/*.py")
    offenders = [
        str(path.relative_to(ROOT))
        for path in sources
        if re.search(r"github\.com/[^\"' ]+/(blob|tree)/", path.read_text(encoding="utf-8"))
    ]
    assert offenders == []
