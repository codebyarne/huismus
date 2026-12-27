# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The user's own terms and conditions, a PDF that goes along when a quote
is mailed (SPEC.md M55).

The file is in data/voorwaarden/, named after its content
(business.kept_pdfs), and the mail log (EmailLog.terms_sha256)
keeps pointing at exactly the PDF that went out. The user's own file name
is kept apart: in the settings and in the log."""

from pathlib import Path
from typing import NamedTuple

from django.urls import reverse

from . import kept_pdfs
from .models import Settings

FOLDER = "voorwaarden"
MAX_BYTES = 10 * 1024 * 1024


class TermsGoneError(OSError):
    """The PDF is no longer in data/. An OSError, so a mail that should take it
    along fails and is logged like any other (business.smtp.SEND_ERRORS)."""


class Terms(NamedTuple):
    name: str
    sha256: str

    @property
    def path(self) -> Path | None:
        """Where the file is, or None when it isn't."""
        return kept_pdfs.path_of(FOLDER, self.sha256)

    @property
    def url(self) -> str:
        """The address that opens the PDF, or "" when it is gone."""
        if not self.path:
            return ""
        return reverse("media", args=[kept_pdfs.relative_path(FOLDER, self.sha256)])

    @property
    def size(self) -> int:
        return self.path.stat().st_size if self.path else 0

    def read(self) -> bytes:
        if self.path is None:
            raise TermsGoneError(self.name)
        return self.path.read_bytes()


def current(settings: Settings | None = None) -> Terms | None:
    """The terms in the settings, also when their file is gone; None when
    there are none."""
    settings = settings or Settings.load()
    if not settings.terms_sha256:
        return None
    return Terms(settings.terms_name, settings.terms_sha256)


def file_name(path: str) -> str:
    """What the browser calls the file at this address under data/ when the
    user saves it: their own name for the terms, not the sha256. "" for any
    other file."""
    from huismus.documents.models import EmailLog

    folder, _slash, name = path.partition("/")
    if folder != FOLDER:
        return ""
    sha256 = name.removesuffix(".pdf")
    terms = current()
    if terms and terms.sha256 == sha256:
        return terms.name
    log = EmailLog.objects.filter(terms_sha256=sha256).order_by("-pk").first()
    return log.terms_name if log else ""


def validate(uploaded) -> None:
    kept_pdfs.validate(uploaded, MAX_BYTES)


def store(name: str, content: bytes) -> Terms:
    """Keep the PDF in data/, once per content."""
    return Terms(*kept_pdfs.store(FOLDER, name, content))


def discard(old: Terms) -> None:
    """Drop the file of terms that were replaced or removed, unless a customer
    got it: the quote's timeline then still opens it.

    Only the mails this device knows of count. A linked device whose mail with
    the old PDF is still on its way loses it: the timeline then shows
    only the name, and a mail it asked for fails and says so. Accepted: it
    takes a change of terms before that mail is taken in here."""
    from huismus.documents.models import EmailLog

    mailed = EmailLog.objects.filter(terms_sha256=old.sha256, succeeded=True).exists()
    if not mailed and old.path is not None:
        old.path.unlink()
