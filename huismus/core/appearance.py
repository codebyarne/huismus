# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a user sees Huismus in: the language (a cookie, and per user once
signed in, core.saved_language) and the theme (per user,
core.models.UserPreferences). Used by the page
Instellingen → Weergave, its card on the overview and the theme on <html>."""

from .models import UserPreferences

LANGUAGE_CHOICES = [("nl", "Nederlands"), ("en", "English")]


def preferences_of(user) -> tuple[str, str]:
    """(theme, language) the user chose, "" for no choice. Read once per
    request: SavedLanguageMiddleware and the theme on <html> both need it,
    and request.user lives for one request only."""
    if not hasattr(user, "_huismus_preferences"):
        row = UserPreferences.objects.filter(user=user).values_list("theme", "language").first()
        user._huismus_preferences = row or ("", "")
    return user._huismus_preferences


def theme_of(user) -> str:
    """ "light", "dark", or "" to follow the system (also for a user who
    never chose)."""
    return preferences_of(user)[0]


def language_name(code: str) -> str:
    return dict(LANGUAGE_CHOICES).get(code, code)
