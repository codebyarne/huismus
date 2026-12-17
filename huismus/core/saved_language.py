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
- a request of a signed-in user with a saved language is served in it,
  and the cookie is put back, so the login page speaks it after logging
  out.

Without a saved choice nothing changes: the cookie and the system decide.
After AuthenticationMiddleware and the desktop's WindowTokenMiddleware,
which signs the window in."""

from django.conf import settings
from django.utils import translation

from .models import UserPreferences


class SavedLanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        saved = _saved(user) if user.is_authenticated else ""
        if saved and saved != translation.get_language():
            translation.activate(saved)
            request.LANGUAGE_CODE = saved
        response = self.get_response(request)
        if not user.is_authenticated:
            return response
        chosen = response.cookies.get(settings.LANGUAGE_COOKIE_NAME)
        if chosen is not None and chosen.value != saved:
            UserPreferences.objects.update_or_create(user=user, defaults={"language": chosen.value})
        elif (
            chosen is None and saved and request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME) != saved
        ):
            response.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                saved,
                max_age=settings.LANGUAGE_COOKIE_AGE,
                path=settings.LANGUAGE_COOKIE_PATH,
                domain=settings.LANGUAGE_COOKIE_DOMAIN,
                secure=settings.LANGUAGE_COOKIE_SECURE,
                httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
                samesite=settings.LANGUAGE_COOKIE_SAMESITE,
            )
        return response


def _saved(user) -> str:
    return (
        UserPreferences.objects.filter(user=user).values_list("language", flat=True).first() or ""
    )
