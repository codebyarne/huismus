# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class ExpensesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "huismus.expenses"
    # The short label keeps table names, migrations and backups as they were.
    label = "expenses"

    def ready(self):
        from huismus.core import cloud_backups

        from . import inbox

        cloud_backups.unlinked.connect(inbox.cloud_unlinked, dispatch_uid="inbox.cloud_unlinked")
