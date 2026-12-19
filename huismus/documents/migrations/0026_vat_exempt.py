# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# Exempt work next to work with VAT (#282, SPEC.md M52): a line may be
# "vrijgesteld", its VAT row says so, and a document keeps the text for
# exempt work it was issued with. Adds columns only; no row changes.
#
# The document and its lines get their column with ALTER TABLE, as in 0015:
# SQLite's schema editor would rebuild those tables, and dropping a table
# takes the immutability triggers (0003, 0008, 0015) with it.
#
# DocumentVatRow's unique constraint gains vat_exempt (a 0% row and an
# exempt row of the same document both have rate 0). SQLite can't change an
# inline constraint without rebuilding the table, so Django rebuilds it here;
# that drops its triggers, which are created again right after (and after
# going back), exactly as 0016 made them. tests/documents/test_migration_vat_exempt.py checks both.
#
# The document's update trigger from 0015 is replaced by the same trigger
# with one more condition: "Toch bewerken" keeps the new snapshot too, like
# the reverse charge text. Its other conditions are copied unchanged.
import importlib

from django.db import migrations, models

_vat_rows = importlib.import_module("huismus.documents.migrations.0016_vat_rows")
_reverse_charge = importlib.import_module("huismus.documents.migrations.0015_reverse_charge")

UPDATE_TRIGGER = """
CREATE TRIGGER documents_document_immutable_update
BEFORE UPDATE ON documents_document
WHEN OLD.status = 'issued' AND NOT (
    NEW.status = 'draft'
    AND NEW.reopened_at IS NOT NULL
    AND NEW.reopened_at IS NOT OLD.reopened_at
    AND NEW.kind = OLD.kind
    AND NEW.number = OLD.number
    AND NEW.issue_date IS OLD.issue_date
    AND NEW.contact_id IS OLD.contact_id
    AND NEW.contact_snapshot IS OLD.contact_snapshot
    AND NEW.business_snapshot IS OLD.business_snapshot
    AND NEW.kor_text_snapshot = OLD.kor_text_snapshot
    AND NEW.reverse_charge_text_snapshot = OLD.reverse_charge_text_snapshot
    AND NEW.exempt_text_snapshot = OLD.exempt_text_snapshot
    AND NEW.subtotal_cents = OLD.subtotal_cents
    AND NEW.tax_cents = OLD.tax_cents
    AND NEW.total_cents = OLD.total_cents
    AND NEW.related_document_id IS OLD.related_document_id
    AND NEW.source = OLD.source
    AND NEW.external_id = OLD.external_id
)
BEGIN
    SELECT RAISE(ABORT, 'Issued documents are immutable.');
END;
"""

DROP_UPDATE_TRIGGER = _reverse_charge.DROP_UPDATE_TRIGGER

# For tests/support.py: the document trigger as it is after this migration.
DROP_TRIGGERS = DROP_UPDATE_TRIGGER
CREATE_TRIGGERS = UPDATE_TRIGGER


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0025_onderweg"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE documents_document "
                    "ADD COLUMN exempt_text_snapshot text NOT NULL DEFAULT ''",
                    reverse_sql="ALTER TABLE documents_document DROP COLUMN exempt_text_snapshot",
                ),
                migrations.RunSQL(
                    sql="ALTER TABLE documents_documentline "
                    "ADD COLUMN vat_exempt bool NOT NULL DEFAULT 0",
                    reverse_sql="ALTER TABLE documents_documentline DROP COLUMN vat_exempt",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="document",
                    name="exempt_text_snapshot",
                    field=models.TextField(blank=True, verbose_name="tekst-snapshot vrijgesteld"),
                ),
                migrations.AddField(
                    model_name="documentline",
                    name="vat_exempt",
                    field=models.BooleanField(default=False, verbose_name="vrijgesteld van btw"),
                ),
            ],
        ),
        migrations.RunSQL(
            sql=DROP_UPDATE_TRIGGER + UPDATE_TRIGGER,
            reverse_sql=DROP_UPDATE_TRIGGER + _reverse_charge.UPDATE_TRIGGER,
        ),
        # DocumentVatRow: rebuilt by Django, then its triggers again. Going
        # back rebuilds it too; this one puts them back last when it does.
        migrations.RunSQL(
            sql=migrations.RunSQL.noop,
            reverse_sql=_vat_rows.DROP_TRIGGERS + _vat_rows.CREATE_TRIGGERS,
        ),
        migrations.RemoveConstraint(
            model_name="documentvatrow",
            name="documents_vat_row_unique_rate",
        ),
        migrations.AddField(
            model_name="documentvatrow",
            name="vat_exempt",
            field=models.BooleanField(default=False, verbose_name="vrijgesteld van btw"),
        ),
        migrations.AlterModelOptions(
            name="documentvatrow",
            options={
                "ordering": ["document", "rate_bp", "reverse_charge", "vat_exempt"],
                "verbose_name": "btw per tarief",
                "verbose_name_plural": "btw per tarief",
            },
        ),
        migrations.AddConstraint(
            model_name="documentvatrow",
            constraint=models.UniqueConstraint(
                fields=("document", "rate_bp", "reverse_charge", "vat_exempt"),
                name="documents_vat_row_unique_kind",
            ),
        ),
        migrations.RunSQL(
            sql=_vat_rows.DROP_TRIGGERS + _vat_rows.CREATE_TRIGGERS,
            reverse_sql=_vat_rows.DROP_TRIGGERS + _vat_rows.CREATE_TRIGGERS,
        ),
    ]
