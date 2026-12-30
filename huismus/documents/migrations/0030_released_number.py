# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# Deleting the last issued invoice (#499, SPEC.md invariant 1). Adds the
# table of numbers that became free again, and replaces the delete trigger
# of 0008: a draft invoice with a number may go only when exactly that
# invoice and number are in the table. An issued row still never goes, nor
# a credit note, nor an imported invoice. No existing row changes.
import importlib

from django.db import migrations, models

_reopened = importlib.import_module("huismus.documents.migrations.0008_document_reopened_at")

DROP_TRIGGERS = "DROP TRIGGER IF EXISTS documents_document_immutable_delete;"

CREATE_TRIGGERS = """
CREATE TRIGGER documents_document_immutable_delete
BEFORE DELETE ON documents_document
WHEN OLD.status = 'issued'
    OR (OLD.kind IN ('invoice', 'credit_note') AND OLD.number != '' AND NOT (
        OLD.kind = 'invoice'
        AND OLD.source = ''
        AND EXISTS (
            SELECT 1 FROM documents_releasednumber
            WHERE document_id = OLD.id AND number = OLD.number
        )
    ))
BEGIN
    SELECT RAISE(ABORT, 'Issued documents are immutable.');
END;
"""

# 0008's version of the delete trigger, for going back.
OLD_TRIGGER = (
    "CREATE TRIGGER documents_document_immutable_delete"
    + _reopened.CREATE_TRIGGERS.split("CREATE TRIGGER documents_document_immutable_delete")[1]
)


class Migration(migrations.Migration):
    dependencies = [("documents", "0029_emaillog_terms")]

    operations = [
        migrations.CreateModel(
            name="ReleasedNumber",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("document_id", models.BigIntegerField(unique=True, verbose_name="document")),
                ("number", models.CharField(max_length=50, verbose_name="nummer")),
            ],
            options={
                "verbose_name": "vrijgekomen nummer",
                "verbose_name_plural": "vrijgekomen nummers",
                "ordering": ["pk"],
            },
        ),
        migrations.RunSQL(
            sql=DROP_TRIGGERS + CREATE_TRIGGERS, reverse_sql=DROP_TRIGGERS + OLD_TRIGGER
        ),
    ]
