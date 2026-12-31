# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the pages of Hulp in the app show around the text: for help_views, and
for feedback_views, which shows the page Feedback geven with its form."""

from django.urls import reverse

from huismus.core import help
from huismus.core.help_section import HelpSection


def section() -> HelpSection:
    return HelpSection(
        help.current_language(), help.TOPICS, link=help.url, search_file=reverse("help:search")
    )


def page_context(slug: str) -> dict:
    page = help.render(slug)
    return {"page": page, **section().around(page)}
