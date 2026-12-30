# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The example invoice next to the settings of Huisstijl (SPEC.md M58): the
page posts its form as it is, also with files that are not saved yet, and
gets pictures of what an invoice would look like. Nothing is stored."""

import base64
from io import BytesIO
from threading import Lock

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from huismus.documents.sample import sample_pdf

from . import topics
from .forms import SettingsPartForm
from .models import Settings

# Pixels per PDF point (595 on A4): sharp at 480 CSS pixels on a screen with
# two pixels per CSS pixel.
SCALE = 1.7
# PDFium may do one thing at a time (pypdfium2's README, "Thread safety").
_pdfium = Lock()


@login_required
@require_POST
def look_preview(request):
    instance = Settings.load()
    fields = topics.BY_SLUG["huisstijl"].fields
    form = SettingsPartForm(request.POST, request.FILES, instance=instance, fields=fields)
    # is_valid() puts what is right on instance, in memory, and leaves out
    # what isn't: the example then shows the rest, and the page the error.
    # form.save(), the only thing that stores, is never called.
    form.is_valid()
    paper = _letterhead(form)
    if "HX-Request" not in request.headers:
        # Without JS: a button that downloads the example as a PDF, so the
        # page stays with what was chosen. A wrong file: the page says so.
        if form.errors:
            for error in (error for errors in form.errors.values() for error in errors):
                messages.error(request, error)
            return redirect("business:topic", slug="huisstijl")
        pdf = sample_pdf(instance, paper, preview=True)
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="voorbeeld.pdf"'
        return response
    large = "groot" in request.POST
    pages = pictures(sample_pdf(instance, paper, long=large), 2 if large else 1)
    return render(
        request,
        "business/_look_preview.html",
        {"form": form, "pages": pages, "large": large, "first": "eerste" in request.POST},
    )


def _letterhead(form) -> bytes | None:
    """The letterhead after Opslaan; None without one, or when the saved
    one's file is gone."""
    change = form.pdf_change("letterhead")
    if change:
        change.seek(0)
        return change.read()
    kept = form.old_letterhead
    if change is False or kept is None or kept.path is None:
        return None
    return kept.path.read_bytes()


def pictures(pdf: bytes, most: int) -> list[str]:
    """The first pages as data: addresses for an <img>, `most` at most."""
    import pypdfium2  # not in the app for iPhone and iPad, which never gets here

    with _pdfium:
        document = pypdfium2.PdfDocument(pdf)
        try:
            images = [
                document[index].render(scale=SCALE).to_pil()
                for index in range(min(most, len(document)))
            ]
        finally:
            document.close()
    addresses = []
    for image in images:
        out = BytesIO()
        image.save(out, "PNG")
        addresses.append("data:image/png;base64," + base64.b64encode(out.getvalue()).decode())
    return addresses
