# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The language a signed-in user chose is kept with them, not only in a
cookie (issue #494): the window of the desktop app forgets every cookie at
each start (pywebview's private mode), so the choice was gone after a
restart. The login page still goes by the cookie (core.saved_language)."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import translation

from huismus.core.models import UserPreferences

pytestmark = pytest.mark.django_db

APPEARANCE = "/instellingen/weergave/"


@pytest.fixture(autouse=True)
def restore_language():
    # LocaleMiddleware leaves the last language active for this thread.
    yield
    translation.activate("nl")


@pytest.fixture
def user():
    return get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")


def _signed_in(user, **headers):
    """A fresh window: no cookies but the login, as after a restart."""
    window = Client(**headers)
    window.force_login(user)
    return window


def _lang(page):
    return page.content.decode().split("<head>")[0]


def test_a_language_saved_in_settings_survives_a_window_without_cookies(user):
    _signed_in(user).post(APPEARANCE, {"language": "en", "theme": ""})

    # The Mac's own language is Dutch here; the choice still wins.
    after_restart = _signed_in(user, HTTP_ACCEPT_LANGUAGE="nl")

    assert UserPreferences.objects.get(user=user).language == "en"
    assert '<html lang="en"' in _lang(after_restart.get(APPEARANCE))


def test_the_switch_set_language_is_saved_too(user):
    _signed_in(user).post("/i18n/setlang/", {"language": "en", "next": "/"})

    after_restart = _signed_in(user)

    assert '<html lang="en"' in _lang(after_restart.get(APPEARANCE))


def test_the_saved_language_puts_the_cookie_back(user):
    UserPreferences.objects.create(user=user, language="en")

    response = _signed_in(user).get(APPEARANCE)

    # So the login page also speaks it, after logging out.
    assert response.cookies["django_language"].value == "en"


def test_without_a_saved_choice_the_cookie_and_the_system_decide(user):
    window = _signed_in(user, HTTP_ACCEPT_LANGUAGE="en")

    assert '<html lang="en"' in _lang(window.get(APPEARANCE))
    assert not UserPreferences.objects.filter(user=user).exclude(language="").exists()


def test_the_login_page_is_not_saved_for_anyone():
    Client().post("/i18n/setlang/", {"language": "en", "next": "/"})

    assert not UserPreferences.objects.exists()


def test_saving_keeps_the_theme(user):
    UserPreferences.objects.create(user=user, theme="dark")

    _signed_in(user).post("/i18n/setlang/", {"language": "en", "next": "/"})

    preferences = UserPreferences.objects.get(user=user)
    assert (preferences.language, preferences.theme) == ("en", "dark")


def test_the_saved_language_wins_over_another_devices_cookie(user):
    # The choice follows the user, like the theme: a phone that still has
    # "nl" from before gets the language chosen on the desktop.
    UserPreferences.objects.create(user=user, language="en")
    phone = _signed_in(user)
    phone.cookies["django_language"] = "nl"

    response = phone.get(APPEARANCE)

    assert '<html lang="en"' in _lang(response)
    assert response.cookies["django_language"].value == "en"


def test_after_logging_out_the_login_page_speaks_the_saved_language(user):
    UserPreferences.objects.create(user=user, language="en")
    window = _signed_in(user)

    response = window.post("/logout/")

    assert response.status_code == 302
    assert response.cookies["django_language"].value == "en"


def test_a_language_huismus_doesnt_speak_is_never_saved_or_used(user):
    UserPreferences.objects.create(user=user, language="fr")
    window = _signed_in(user, HTTP_ACCEPT_LANGUAGE="nl")

    assert '<html lang="nl"' in _lang(window.get(APPEARANCE))
    window.post("/i18n/setlang/", {"language": "xx", "next": "/"})
    assert UserPreferences.objects.get(user=user).language == "fr"
