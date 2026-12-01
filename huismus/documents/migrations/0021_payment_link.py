# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# Document.payment_link, the invoice's own payment link (#375). ALTER TABLE
# ADD COLUMN for the same reason as 0012: Django would rebuild the table
# under the line triggers. Adds a column; no existing data changes.
from django.db import migrations, models

import huismus.core.validators


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0020_articles"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE documents_document "
                    "ADD COLUMN payment_link varchar(500) NOT NULL DEFAULT ''",
                    reverse_sql="ALTER TABLE documents_document DROP COLUMN payment_link",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="document",
                    name="payment_link",
                    field=models.CharField(
                        blank=True,
                        max_length=500,
                        validators=[huismus.core.validators.validate_payment_link],
                        verbose_name="betaallink",
                    ),
                ),
            ],
        ),
    ]
