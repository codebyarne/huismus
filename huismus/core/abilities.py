# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What this installation can make (issue #74, steps 6b and 6f;
docs/plannen/74-synchroniseren.md).

makes_pdf(): PDFs and e-invoices. Everywhere, also in the app for iPhone
and iPad, which brings WeasyPrint with its own Pango (step 6f). Off is
step 6b: a viewer whose main device makes the PDFs and mails for it
(devices.copy_pdfs, the item mail_request).

makes_files(): the rest that needs lxml or pillow-heif: Word files, the
auditfile, HEIC and XML receipts. Off in the app (step 6b). What it can't
make is no button (product-owner agent 2026-12-03, B); the addresses
answer 404 (devices.middleware).

Settings of the app, never derived from an import that fails: Docker and
the desktop apps never fall back to this without anyone noticing
(product-owner agent 2026-12-03, as HUISMUS_OWN_AGE in 6a).
"""

from django.conf import settings


def makes_pdf() -> bool:
    return getattr(settings, "HUISMUS_MAKES_PDF", True)


def makes_files() -> bool:
    return getattr(settings, "HUISMUS_MAKES_FILES", True)
