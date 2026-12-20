# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""0027 (#550) gives a document line a project without rebuilding the
table: every immutability trigger is there afterwards, unchanged, an issued
document's line keeps what it had and still can't change, its project
included."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.usefixtures("newest_migrations_after"),
]

BEFORE = [("documents", "0026_vat_exempt"), ("expenses", "0012_projects")]
AFTER = [("documents", "0027_line_project")]


def _triggers() -> dict[str, str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")
        return {name: sql for name, sql in cursor.fetchall() if name.startswith("documents_")}


def test_the_triggers_and_issued_lines_are_kept():
    executor = MigrationExecutor(connection)
    executor.migrate(BEFORE)
    before = _triggers()
    old_apps = executor.loader.project_state(BEFORE).apps
    Document = old_apps.get_model("documents", "Document")
    Line = old_apps.get_model("documents", "DocumentLine")
    document = Document.objects.create(kind="invoice", status="draft", number="2026-0001")
    Line.objects.create(document=document, description="Coaching", unit_price_cents=7500)
    Document.objects.filter(pk=document.pk).update(status="issued")

    executor = MigrationExecutor(connection)
    executor.migrate(AFTER)

    assert _triggers() == before
    new_apps = executor.loader.project_state(AFTER).apps
    NewLine = new_apps.get_model("documents", "DocumentLine")
    kept = NewLine.objects.get()
    assert (kept.description, kept.unit_price_cents, kept.project_id) == ("Coaching", 7500, None)
    project = new_apps.get_model("expenses", "Project").objects.create(name="Coaching")
    with pytest.raises(Exception, match="immutable"):
        NewLine.objects.update(project=project)

    from tests.support import clean_up_issued_documents_for_flush

    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
    clean_up_issued_documents_for_flush()
