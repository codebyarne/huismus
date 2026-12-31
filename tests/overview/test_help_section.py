# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding your way in Hulp in the app (docs/design/ronde-hulp-in-de-app/).
Searching itself: tests/e2e/test_help.py; the words and headings it finds are
the same as on the site: tests/website/test_help_section.py."""

import re

import pytest
from django.urls import reverse

from huismus.core import help

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("eigenaar", password="x" * 12))
    return client


def test_the_search_file_needs_a_login(client):
    assert client.get(reverse("help:search")).status_code == 302


@pytest.mark.parametrize("language", help.LANGUAGES)
def test_every_result_goes_to_a_heading_of_this_app_in_the_language_of_the_page(owner, language):
    owner.cookies["django_language"] = language
    topics = owner.get(reverse("help:search")).json()["topics"]

    assert [topic["url"] for topic in topics] == [help.url(slug) for slug in help.TOPICS]
    for topic in topics:
        page = owner.get(topic["url"]).content.decode()
        for _heading, anchor, _text in topic["parts"]:
            assert not anchor or f'id="{anchor}"' in page, (topic["url"], anchor)


def test_the_search_file_is_sent_once(owner):
    first = owner.get(reverse("help:search"))
    again = owner.get(reverse("help:search"), headers={"If-None-Match": first["ETag"]})
    assert again.status_code == 304


def test_next_walks_through_every_topic(owner):
    address, seen = help.url(help.TOPICS[0]), []
    while address:
        seen.append(address)
        page = owner.get(address).content.decode()
        found = re.search(r'<a class="next" href="([^"]+)"', page)
        address = found and found[1]
    assert seen == [help.url(slug) for slug in help.TOPICS]


def test_without_an_answer_you_go_to_feedback_except_on_feedback_itself(owner):
    to_feedback = "Stel je vraag bij Feedback geven"
    assert to_feedback in owner.get(reverse("help:index")).content.decode()
    assert to_feedback in owner.get(help.url("back-ups")).content.decode()
    assert to_feedback not in owner.get(help.url(help.FEEDBACK)).content.decode()
