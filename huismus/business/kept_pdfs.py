# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""PDFs of the user's own that Huismus keeps in data/: the terms and
conditions (business.terms) and the letterhead (business.letterhead).

A file is named after its content, so it is there once however often it is
chosen, and what refers to it by its sha256 keeps pointing at exactly that
PDF. The user's own file name is kept apart, next to the sha256."""

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from django.conf import settings as django_settings
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.translation import gettext as _

MAX_NAME = 200
_SHA256 = re.compile(r"[0-9a-f]{64}")


def relative_path(folder: str, sha256: str) -> str:
    return f"{folder}/{sha256}.pdf"


def path_of(folder: str, sha256: str) -> Path | None:
    """Where the file is, or None when it isn't. The sha256 can come from
    another device, so only a real one ever becomes a path."""
    if not _SHA256.fullmatch(sha256):
        return None
    path = Path(django_settings.DATA_DIR) / relative_path(folder, sha256)
    return path if path.is_file() else None


@dataclass(frozen=True)
class KeptPdf:
    """One of these PDFs: the user's own name for it and its sha256."""

    folder: ClassVar[str]
    name: str
    sha256: str

    @property
    def path(self) -> Path | None:
        """Where the file is, or None when it isn't."""
        return path_of(self.folder, self.sha256)

    @property
    def url(self) -> str:
        """The address that opens the PDF, or "" when it is gone."""
        if not self.path:
            return ""
        return reverse("media", args=[relative_path(self.folder, self.sha256)])

    @property
    def size(self) -> int:
        return self.path.stat().st_size if self.path else 0


def validate(uploaded, max_bytes: int) -> None:
    if uploaded.size > max_bytes:
        raise ValidationError(
            _("Deze pdf is groter dan %(max_mb)s MB. Kies een kleiner bestand."),
            params={"max_mb": max_bytes // (1024 * 1024)},
        )
    start = uploaded.read(5)
    uploaded.seek(0)
    if start != b"%PDF-" or not uploaded.name.lower().endswith(".pdf"):
        raise ValidationError(_("Dit is geen pdf. Kies een pdf."))


def store(folder: str, name: str, content: bytes) -> tuple[str, str]:
    """Keep the PDF in data/, once per content. Returns the name to keep
    and the sha256."""
    if len(name) > MAX_NAME:
        name = name[: MAX_NAME - 4] + ".pdf"
    sha256 = hashlib.sha256(content).hexdigest()
    if path_of(folder, sha256) is None:
        target = Path(django_settings.DATA_DIR) / relative_path(folder, sha256)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".deel")
        partial.write_bytes(content)
        os.replace(partial, target)
    return name, sha256
