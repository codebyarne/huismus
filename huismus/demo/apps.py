# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class DemoConfig(AppConfig):
    """Made-up administrations: `demo_data`, "Probeer met nepdata"
    (overview.sample_data) and the tests. Uses every other app, and no other
    app uses it, so it has no models of its own."""

    name = "huismus.demo"
    label = "demo"
