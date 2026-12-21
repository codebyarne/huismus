# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# A fixed project per article (#554, SPEC.md M53 part 3). Adds an empty
# column only; articles have no immutability triggers, so the usual
# AddField is fine.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0027_line_project"),
        ("expenses", "0012_projects"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="project",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="articles",
                to="expenses.project",
                verbose_name="project",
            ),
        ),
    ]
