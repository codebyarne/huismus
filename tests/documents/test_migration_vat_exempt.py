# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""0026 (#282) adds columns to the document and its lines without
rebuilding them, and rebuilds DocumentVatRow for its wider unique
constraint: every immutability trigger is there afterwards, with the same
SQL, and an issued document's rows are kept and still can't change."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.usefixtures("newest_migrations_after"),
]

BEFORE = ("documents", "0025_onderweg")
AFTER = ("documents", "0026_vat_exempt")


def _triggers() -> dict[str, str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")
        return {name: sql for name, sql in cursor.fetchall() if name.startswith("documents_")}


def test_the_triggers_and_issued_rows_are_kept():
    executor = MigrationExecutor(connection)
    executor.migrate([BEFORE])
    before = _triggers()
    old_apps = executor.loader.project_state([BEFORE]).apps
    Document = old_apps.get_model("documents", "Document")
    Row = old_apps.get_model("documents", "DocumentVatRow")
    document = Document.objects.create(kind="invoice", status="draft", number="2026-0001")
    Row.objects.create(document=document, rate_bp=2100, revenue_cents=10000, tax_cents=2100)
    Document.objects.filter(pk=document.pk).update(status="issued")

    executor = MigrationExecutor(connection)
    executor.migrate([AFTER])

    after = _triggers()
    assert after.keys() == before.keys()
    # Only the document's update trigger changed: one more snapshot kept.
    changed = {name for name in after if after[name] != before[name]}
    assert changed == {"documents_document_immutable_update"}
    assert "exempt_text_snapshot" in after["documents_document_immutable_update"]

    new_apps = executor.loader.project_state([AFTER]).apps
    NewRow = new_apps.get_model("documents", "DocumentVatRow")
    kept = NewRow.objects.get()
    assert (kept.rate_bp, kept.revenue_cents, kept.tax_cents, kept.vat_exempt) == (
        2100,
        10000,
        2100,
        False,
    )
    with pytest.raises(Exception, match="immutable"):
        NewRow.objects.update(tax_cents=0)
    with pytest.raises(Exception, match="immutable"):
        new_apps.get_model("documents", "Document").objects.update(exempt_text_snapshot="x")

    from tests.support import clean_up_issued_documents_for_flush

    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
    clean_up_issued_documents_for_flush()
