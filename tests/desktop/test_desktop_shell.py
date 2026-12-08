# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The desktop app's shell (desktop/): the parts that run without a window."""

import os
import urllib.error
import urllib.request

import pytest
from django.utils import translation

from desktop import app, paths, screens
from desktop.server import Server


@pytest.mark.django_db(transaction=True)
def test_the_server_answers_only_its_own_window(settings):
    # As huismus/config/settings.py sets them with HUISMUS_DESKTOP=true.
    settings.DESKTOP = True
    settings.WINDOW_TOKEN = "token-of-this-start"
    settings.ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
    server = Server()
    url = server.start()
    try:
        assert url.startswith("http://127.0.0.1:")
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(f"{url}/", timeout=10)
        assert refused.value.code == 403

        window = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
        with window.open(f"{url}/desktop/start/?token=token-of-this-start", timeout=10) as page:
            assert page.status == 200
            assert page.url == f"{url}/"
            assert b"Huismus" in page.read()
    finally:
        server.stop()


@pytest.mark.django_db(transaction=True)
def test_a_taken_port_gives_a_free_one(settings, monkeypatch):
    # The app asks for 8765 first, so the AI connection's address stays
    # the same (SPEC.md M16); when something else has it, any free port.
    import socket

    from desktop import server as server_module

    settings.DESKTOP = True
    settings.WINDOW_TOKEN = "token-of-this-start"
    settings.ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
    taken = socket.socket()
    taken.bind(("127.0.0.1", 0))
    taken.listen()
    monkeypatch.setattr(server_module, "PREFERRED_PORT", taken.getsockname()[1])
    server = Server()
    try:
        url = server.start()
        assert url != f"http://127.0.0.1:{taken.getsockname()[1]}"
    finally:
        server.stop()
        taken.close()


def test_the_data_directory_is_the_systems_own_place(monkeypatch):
    monkeypatch.delenv("HUISMUS_DATA_DIR", raising=False)
    monkeypatch.setattr("sys.platform", "darwin")

    assert str(paths.data_dir()).endswith("Library/Application Support/Huismus")


def test_the_lock_and_the_log_stay_out_of_the_administration(tmp_path):
    data = tmp_path / "Huismus"

    assert paths.lock_file(data).parent == tmp_path
    assert data not in paths.log_file().parents


@pytest.mark.parametrize(
    ("preferred", "expected"),
    [(["en-NL", "nl-NL"], "en"), (["nl-NL"], "nl"), (["de-DE"], "nl"), ([], "nl")],
)
def test_the_screens_follow_the_systems_language(preferred, expected):
    assert screens.language(preferred) == expected


def test_the_error_screen_shows_the_code_and_both_buttons():
    page = screens.failed("nl", "database-vergrendeld")

    assert "Huismus kon niet starten" in page
    assert "database-vergrendeld" in page
    assert "Opnieuw proberen" in page and "Logbestand bewaren" in page
    assert "Huismus could not start" in screens.failed("en", "x")


@pytest.mark.parametrize("lang", ["nl", "en"])
def test_the_updating_screen_says_what_the_app_says(lang):
    # The window shows its own screen while it updates, the app shows
    # huismus/templates/business/updating.html; both are the same moment.
    with translation.override(lang):
        app = translation.gettext("Huismus werkt zichzelf bij…")

    assert screens.TEXTS[lang]["updating"] == app
    assert app in screens.updating(lang)


@pytest.mark.parametrize(
    ("lang", "line"),
    [("nl", "Versie 1.4.0 wordt geïnstalleerd."), ("en", "Installing version 1.4.0.")],
)
def test_the_updating_screen_says_which_version(lang, line):
    assert line in screens.updating(lang, "1.4.0")
    assert line not in screens.updating(lang)


def test_the_check_reads_a_heic_photo():
    # The release's --check fails when pillow-heif's libraries are missing.
    app._check_heic()


def test_every_start_gets_a_new_window_token(monkeypatch):
    monkeypatch.delenv(app.RELEASE_TEST_TOKEN_VAR, raising=False)
    first, second = app._window_token(), app._window_token()
    assert first != second and len(first) >= 32


def test_the_release_test_hands_its_own_long_token_and_it_leaves_the_environment(monkeypatch):
    # scripts/window_test.py on macOS, where Playwright can't reach the window.
    monkeypatch.setenv(app.RELEASE_TEST_TOKEN_VAR, "t" * 32)
    assert app._window_token() == "t" * 32
    assert app.RELEASE_TEST_TOKEN_VAR not in os.environ


def test_a_short_token_from_the_environment_does_not_count(monkeypatch):
    monkeypatch.setenv(app.RELEASE_TEST_TOKEN_VAR, "kort")
    assert app._window_token() != "kort"


@pytest.mark.parametrize("screen", [screens.starting, screens.updating])
def test_while_waiting_the_sparrow_hops(screen):
    page = screen("nl")

    assert 'class="bird"' in page and "@keyframes bird-hop" in page
    assert 'role="status"' in page
    assert "prefers-reduced-motion" in page


def test_a_screen_that_asks_something_has_a_sparrow_that_stands_still():
    page = screens.failed("nl", "x")

    assert 'class="bird"' not in page and 'class="mark"' in page


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("/facturen/?status=open", "/facturen/?status=open"),
        ("", "/"),
        ("//example.com/", "/"),
        ("/\\example.com", "/"),
        ("https://example.com/", "/"),
    ],
)
def test_the_start_goes_back_to_a_page_of_huismus_only(client, settings, db, given, expected):
    """The app for iPhone and iPad starts its server again after iOS stopped
    it, and goes back to the same page (issue #74, step 6c)."""
    settings.DESKTOP = True
    settings.WINDOW_TOKEN = "token-of-this-start"
    response = client.get("/desktop/start/", {"token": "token-of-this-start", "next": given})
    assert response.status_code == 302 and response["Location"] == expected


def test_the_screens_fit_a_phone():
    """In the app for iPhone and iPad the start screens are a page in a
    WebView: without a viewport iOS draws them 980 px wide and shrinks
    everything, the sparrow too (TestFlight, #74 step 6d)."""
    for page in (screens.starting("nl"), screens.failed("nl", "x"), screens.updating("nl")):
        assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in page
