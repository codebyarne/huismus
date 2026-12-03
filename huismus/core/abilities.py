# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What this installation can make (issue #74, step 6b;
docs/plannen/74-synchroniseren.md, "Stap 6b").

The app for iPhone and iPad has no WeasyPrint and no lxml. It sets
HUISMUS_MAKES_FILES to false, and then Huismus makes no PDF, e-invoice,
Word file or auditfile there, and reads no HEIC or XML receipt. What it
can't make is no button (product-owner agent 2026-12-03, B); the
addresses answer 404 (devices.middleware). The PDF of a document comes
from the main device, in the copy (devices.copy_pdfs).

A setting of the app, never derived from an import that fails: Docker and
the desktop apps never fall back to this without anyone noticing
(product-owner agent 2026-12-03, as HUISMUS_OWN_AGE in 6a).
"""

from django.conf import settings


def makes_files() -> bool:
    return getattr(settings, "HUISMUS_MAKES_FILES", True)
