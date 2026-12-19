# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Huismus for iPhone and iPad in the App Store: one link for the site (issue
#74, step 6d-3; design docs/design/ronde-74-appstore/) and for Huismus on a
computer (issue #539; design docs/design/ronde-539-app-store/).

Empty until Apple approved the app: then neither shows anything of it. Filled
in, the site shows Apple's badge and Apparaten says where you get the app."""

from pathlib import Path

from django.conf import settings

# The bare address of the app, without campaign or tracking parameters
# (product-owner agent 2026-12-18).
URL = ""
# Apple's own badges, one per language, also served to the app as static files.
BADGES = Path(__file__).resolve().parent / "static" / "core" / "app-store"


def badge(language: str) -> Path:
    """Apple's badge "Download in de App Store" in this language, or the
    English one while there is none in it (the owner, 2026-12-16: Apple's
    site with the Dutch badge was out of reach)."""
    own = BADGES / f"app-store.{language}.svg"
    return own if own.is_file() else BADGES / "app-store.en.svg"


def link_on_this_device() -> str:
    """The App Store link where Huismus should point to it: in Docker and the
    desktop apps, never in the app for iPhone and iPad itself."""
    return "" if settings.IOS else URL
