# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hulp: the user documentation from docs/hulp/ (huismus/core/help.py)."""

from functools import cache

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils.translation import get_language
from django.views.decorators.http import conditional_page

from huismus.core import help, help_search, site_urls, updates

from . import feedback_views
from .help_context import page_context, section


@login_required
def index(request):
    return render(
        request,
        "core/help_index.html",
        {**section().overview(), "features_url": site_urls.features_overview_url(get_language())},
    )


@cache
def _search_file(language: str) -> str:
    """Made once: the help only changes with the version of Huismus."""
    return help_search.index(language, help.TOPICS, help.url)


@login_required
@conditional_page
def search(request):
    """What help.js searches in, in the language of the page."""
    return HttpResponse(_search_file(help.current_language()), content_type="application/json")


@login_required
def page(request, slug):
    if slug not in help.TOPICS:
        raise Http404
    if slug == help.FEEDBACK:
        return feedback_views.render_help_page(request)
    if slug == help.WHATS_NEW:
        # Read: the overview's "Huismus is bijgewerkt" has done its job.
        updates.mark_seen()
    return render(request, "core/help_page.html", page_context(slug))
