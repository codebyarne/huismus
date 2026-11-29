# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# A mail can carry the e-invoice next to the PDF (#169): its name and
# sha256, empty for every mail sent before.
#
# The columns are added with ALTER TABLE instead of Django's AddField, as in
# 0017: for a NOT NULL column SQLite's schema editor rebuilds the table, and
# dropping it would take the mail log's append-only triggers (0010) along.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0021_payment_link"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE documents_emaillog "
                    "ADD COLUMN e_invoice_name varchar(200) NOT NULL DEFAULT ''",
                    reverse_sql="ALTER TABLE documents_emaillog DROP COLUMN e_invoice_name",
                ),
                migrations.RunSQL(
                    sql="ALTER TABLE documents_emaillog "
                    "ADD COLUMN e_invoice_sha256 varchar(64) NOT NULL DEFAULT ''",
                    reverse_sql="ALTER TABLE documents_emaillog DROP COLUMN e_invoice_sha256",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="emaillog",
                    name="e_invoice_name",
                    field=models.CharField(
                        blank=True, default="", max_length=200, verbose_name="e-factuur"
                    ),
                ),
                migrations.AddField(
                    model_name="emaillog",
                    name="e_invoice_sha256",
                    field=models.CharField(
                        blank=True,
                        default="",
                        max_length=64,
                        verbose_name="sha256 van de e-factuur",
                    ),
                ),
            ],
        ),
    ]
