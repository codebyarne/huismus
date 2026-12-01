# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class WebsiteConfig(AppConfig):
    """The Huismus site (mijnhuismus.nl), built as static files with
    `build_site`: the pages, the examples to download, Functies and the
    question form. No models, and the app itself never imports it; its
    addresses, which the app links to, are core.site_urls."""

    name = "huismus.website"
    label = "website"
