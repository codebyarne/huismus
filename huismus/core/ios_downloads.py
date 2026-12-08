# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Downloading in the app for iPhone and iPad (issue #74, step 6c;
product-owner agent 2026-12-03, C, and 2026-12-06, 3).

A WebView on iOS saves no download by itself. So in the app (settings.IOS)
a response that is a download (Content-Disposition: attachment) does not go
to the window: its file is put in a folder of its own, the app shows the
share sheet of iOS for it ("Bewaar in Bestanden", mail, AirDrop), and the
window gets 204, so the page stays as it was, also after Annuleren. That
is the only way out for "Bewaren als bestand" (design K08b).

A view can hand on what to do once the file is really saved (the share
sheet closed with a choice, not Annuleren) as `response.after_saved`:
"Bewaren als bestand" counts as kept only then, or Opnieuw koppelen could
empty this device while its items are nowhere (devices.outbox.may_empty).

The app gives the share sheet with set_share() (ios/src/huismus_ios/app.py).
Without one, or when the file can't be written, the request fails with the
ordinary error page, never a silent 204. The file goes when the share sheet
closes (the app calls forget()), else at the next start (clean()).
Elsewhere this does nothing: a download stays a download.
"""

import logging
import secrets
import shutil
import tempfile
from collections.abc import Callable
from email.message import Message
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse

logger = logging.getLogger("huismus.ios")

Share = Callable[[Path, Callable[[], None] | None], None]
_share: Share | None = None
# The viewer of iOS for a PDF (QuickLook): full screen, zoom, pages, share.
# A response with `ios_preview` goes there instead of the share sheet
# (documents.views.document_pdf_page; TestFlight, #74 step 6d).
Preview = Callable[[Path], None]
_preview: Preview | None = None


def set_share(share: Share) -> None:
    global _share
    _share = share


def set_preview(preview: Preview) -> None:
    global _preview
    _preview = preview


def folder() -> Path:
    """Inside the app's own temporary folder, which iOS keeps out of the
    device's backup."""
    return Path(tempfile.gettempdir()) / "huismus-delen"


def clean() -> None:
    """At every start: what a share sheet that never closed left behind."""
    shutil.rmtree(folder(), ignore_errors=True)


def forget(path: Path) -> None:
    """When the share sheet closes, saved or not. Only a file of a download
    (folder()/<random>/<name>); another one, as the log the app shares, stays."""
    if path.parent.parent == folder():
        shutil.rmtree(path.parent, ignore_errors=True)


def file_name(disposition: str) -> str:
    """The name from Content-Disposition, without any folder in it. The
    standard library reads that header with its mail classes (as
    filename*= for a name with accents)."""
    message = Message()
    message["content-disposition"] = disposition
    name = Path((message.get_filename() or "").replace("\\", "/")).name
    return name if name not in ("", ".", "..") else "huismus"


class ShareDownloadMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.IOS or response.status_code != 200:
            return response
        if getattr(response, "ios_preview", False):
            if _preview is None:
                raise RuntimeError("Geen pdf-viewer in deze app")
            name = file_name(response.get("Content-Disposition", "")) or "huismus.pdf"
            target = folder() / secrets.token_hex(8) / name
            _save(response, target)
            _preview(target)
            return HttpResponse(status=204)
        disposition = response.get("Content-Disposition", "")
        if not disposition.lower().startswith("attachment"):
            return response
        if _share is None:
            raise RuntimeError("Geen deelvenster in deze app")
        target = folder() / secrets.token_hex(8) / file_name(disposition)
        _save(response, target)
        _share(target, getattr(response, "after_saved", None))
        return HttpResponse(status=204)


def _save(response, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as out:
        if response.streaming:
            for chunk in response.streaming_content:
                out.write(chunk)
        else:
            out.write(response.content)
    # Not response.close(): that ends the request (request_finished) and
    # closes the database before the 204 goes out. Only a FileResponse holds
    # a file open.
    stream = getattr(response, "file_to_stream", None)
    if stream is not None:
        stream.close()
