# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instellingen → Exporteren (SPEC.md M19): a choice of everything or one
year, and the ZIP (export.bundle) as a plain GET that works without JS."""

import re
import tempfile

from django.contrib.auth.decorators import login_required
from django.http import FileResponse
from django.shortcuts import render

from huismus.core import help
from huismus.core.query_params import int_param

from . import bundle

# Read by app.js, so not HttpOnly; it holds only the page's own token.
DOWNLOAD_COOKIE = "huismus_download"


def _year(request) -> int | None:
    """?jaar=2025, or None for everything (also for anything else)."""
    year = int_param(request.GET, "jaar")
    return year if year is not None and year > 0 else None


@login_required
def page(request):
    return render(
        request,
        "business/export.html",
        {"years": bundle.years(), "chosen": _year(request), "help_url": help.url("exporteren")},
    )


@login_required
def download(request):
    """Made in this request, in a temporary file rather than in memory; no
    background task (SPEC.md M19). FileResponse closes the file, which
    removes it, once it has been sent."""
    year = _year(request)
    file = tempfile.TemporaryFile()
    bundle.write_zip(file, year)
    file.seek(0)
    response = FileResponse(
        file, as_attachment=True, filename=bundle.filename(year), content_type="application/zip"
    )
    # The page's busy button waits for this cookie (app.js, data-download).
    token = request.GET.get("klaar", "")
    if re.fullmatch(r"[0-9]{1,32}", token):
        response.set_cookie(
            DOWNLOAD_COOKIE, token, max_age=60, samesite="Lax", secure=request.is_secure()
        )
    return response
