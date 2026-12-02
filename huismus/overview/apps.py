# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class OverviewConfig(AppConfig):
    """The app around the domain apps: Overzicht with Te doen, the menu and
    the profile it follows, the first steps, "Probeer met nepdata", Hulp,
    and the feedback card and button. It reads every domain app; core,
    underneath them all, doesn't. No models."""

    name = "huismus.overview"
    label = "overview"
