# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# A project per invoice, quote and credit note line (#550, SPEC.md M53 part
# 2): what the work was for, as on an expense line (#234). Adds an empty
# column only; no row changes.
#
# With ALTER TABLE, as in 0015 and 0026: SQLite's schema editor would
# rebuild the lines' table, and dropping a table takes the immutability
# triggers (0003) with it. The line triggers refuse every change to a line
# of an issued document, this column included, so they stay as they are.
from django.db import migrations, models

INDEX = "documents_documentline_project_id_idx"


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0026_vat_exempt"),
        ("expenses", "0012_projects"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE documents_documentline ADD COLUMN project_id bigint NULL "
                    'REFERENCES "expenses_project" ("id") DEFERRABLE INITIALLY DEFERRED',
                    reverse_sql="ALTER TABLE documents_documentline DROP COLUMN project_id",
                ),
                migrations.RunSQL(
                    sql=f"CREATE INDEX {INDEX} ON documents_documentline (project_id)",
                    reverse_sql=f"DROP INDEX {INDEX}",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="documentline",
                    name="project",
                    field=models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.deletion.PROTECT,
                        related_name="document_lines",
                        to="expenses.project",
                        verbose_name="project",
                    ),
                ),
            ],
        ),
    ]
