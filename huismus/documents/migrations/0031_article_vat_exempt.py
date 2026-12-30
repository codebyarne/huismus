# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# "Vrijgesteld" on an article (#282). Adds a column that is off for every
# article there is; articles have no immutability triggers, so the usual
# AddField is fine.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0030_released_number"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="vat_exempt",
            field=models.BooleanField(default=False, verbose_name="vrijgesteld van btw"),
        ),
    ]
