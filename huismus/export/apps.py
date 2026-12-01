# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class ExportConfig(AppConfig):
    """Exporteren (SPEC.md M19): one ZIP with CSVs, PDFs and receipts, and an
    auditfile per year. Its CSV columns (csv_format) are also what the
    import of Huismus's own format reads. No models."""

    name = "huismus.export"
    label = "export"
