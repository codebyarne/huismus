# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The end of every import run, Moneybird's (imports.pipeline) and that of
Huismus's own format (imports.own_format.pipeline): the counts checked, the run
recorded, and on a real import what came in kept."""

import hashlib

from django.db import transaction
from django.utils.translation import gettext as _

from .archive import keep_originals, keep_rows
from .counting import COUNTED_SECTIONS, check_count
from .models import ImportRun
from .sources import Export


def finish_run(
    exports: list[Export], report: dict, *, source: str, commit: bool, keep_sheet_rows: bool
) -> ImportRun:
    """Inside the run's transaction. The ImportRun row is written for a dry
    run too, and rolled back with everything else: SPEC.md section 7 says a
    dry run leaves the database byte-identical, this audit row included.

    On a real import the files as given (keep_originals) and, with
    keep_sheet_rows, every row of Moneybird's sheets (keep_rows). Not for
    Huismus's own format: a stray workbook beside its CSV files is no sheet
    of an export and stays only a kept file. Both writes are inside the
    transaction on purpose: if writing them fails, the import
    stops and nothing is saved, so the done page never says the export is
    kept when it isn't. Each file is named after its content, so one left
    behind by a later failure is the same file the next import keeps."""
    for kind, name in COUNTED_SECTIONS:
        check_count(report[name], _(kind))
    run = ImportRun.objects.create(
        source=source,
        dry_run=not commit,
        # Keyed by export too: two exports can hold a file of the same name.
        file_hashes={
            f"{export.name}/{name}": hashlib.sha256(content).hexdigest()
            for export in exports
            for name, content in export.files.items()
        },
        report=report,
        committed=commit,
    )
    if commit:
        if keep_sheet_rows:
            keep_rows(run, exports)
        keep_originals(exports)
    else:
        transaction.set_rollback(True)
    return run
