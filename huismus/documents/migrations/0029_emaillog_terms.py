# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# A mailed quote can carry the user's terms and conditions (#557, SPEC.md
# M55): their name and sha256, empty for every mail sent before.
#
# The columns are added with ALTER TABLE instead of Django's AddField, as in
# 0022: for a NOT NULL column SQLite's schema editor rebuilds the table, and
# dropping it would take the mail log's append-only triggers (0010) along.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0028_article_project"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE documents_emaillog "
                    "ADD COLUMN terms_name varchar(200) NOT NULL DEFAULT ''",
                    reverse_sql="ALTER TABLE documents_emaillog DROP COLUMN terms_name",
                ),
                migrations.RunSQL(
                    sql="ALTER TABLE documents_emaillog "
                    "ADD COLUMN terms_sha256 varchar(64) NOT NULL DEFAULT ''",
                    reverse_sql="ALTER TABLE documents_emaillog DROP COLUMN terms_sha256",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="emaillog",
                    name="terms_name",
                    field=models.CharField(
                        blank=True,
                        default="",
                        max_length=200,
                        verbose_name="algemene voorwaarden",
                    ),
                ),
                migrations.AddField(
                    model_name="emaillog",
                    name="terms_sha256",
                    field=models.CharField(
                        blank=True,
                        default="",
                        max_length=64,
                        verbose_name="sha256 van de algemene voorwaarden",
                    ),
                ),
            ],
        ),
    ]
