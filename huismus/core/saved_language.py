# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The language a signed-in user chose, kept with them (issue #494).

The choice is a cookie (django.views.i18n.set_language and Instellingen →
Weergave both set it), and the login page goes by that alone. But the
window of the desktop app forgets every cookie at each start (pywebview's
private mode), so there the language fell back to the system's. This
middleware keeps the choice in core.models.UserPreferences as well:

- a response that sets the language cookie for a signed-in user saves
  that language with them;
- once saved, a signed-in user is always served in it, whatever the
  cookie or the system says (the choice follows them to every device, like
  the theme), and a cookie that differs is put right, so the login page
  speaks it too after logging out.

Without a saved choice nothing changes: the cookie and the system decide.
After AuthenticationMiddleware and the desktop's WindowTokenMiddleware,
which signs the window in. A viewer (#74) keeps its own preferences
(devices.copy.KEPT_TABLES), so there the choice stays that device's."""

from django.conf import settings
from django.utils import translation

from .models import UserPreferences

KNOWN = dict(settings.LANGUAGES)


class SavedLanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # The user before the view: logging out still puts the cookie right.
        user = request.user
        if not user.is_authenticated:
            return self.get_response(request)
        saved = _saved(user)
        if saved:
            translation.activate(saved)
            request.LANGUAGE_CODE = saved
        response = self.get_response(request)
        chosen = response.cookies.get(settings.LANGUAGE_COOKIE_NAME)
        if chosen is not None:
            _save(user, chosen.value, saved)
        elif saved and request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME) != saved:
            _set_cookie(response, saved)
        return response


def _saved(user) -> str:
    language = UserPreferences.objects.filter(user=user).values_list("language", flat=True).first()
    return language if language in KNOWN else ""


def _save(user, language: str, saved: str) -> None:
    """Only a language Huismus speaks; the views that set it check that
    already, this doesn't rely on it."""
    if language in KNOWN and language != saved:
        UserPreferences.objects.update_or_create(user=user, defaults={"language": language})


def _set_cookie(response, language: str) -> None:
    """The same cookie set_language sets."""
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        language,
        max_age=settings.LANGUAGE_COOKIE_AGE,
        path=settings.LANGUAGE_COOKIE_PATH,
        domain=settings.LANGUAGE_COOKIE_DOMAIN,
        secure=settings.LANGUAGE_COOKIE_SECURE,
        httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
        samesite=settings.LANGUAGE_COOKIE_SAMESITE,
    )
