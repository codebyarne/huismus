# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The first copy in the app for iPhone and iPad keeps going (TestFlight,
#74 step 6d): the screen stays on while it comes in (core.ios_awake), and the
app names itself iPhone or iPad, not "localhost"."""

import pytest

from huismus.core import ios_awake
from huismus.devices import sync, viewer_views


@pytest.fixture
def kept(monkeypatch):
    calls = []
    ios_awake.set_keep_awake(calls.append)
    yield calls
    ios_awake.set_keep_awake(None)


def test_the_screen_stays_on_while_the_first_copy_comes_in(kept, monkeypatch):
    seen = []
    monkeypatch.setattr(sync, "viewer_round", lambda: seen.append(list(kept)))

    viewer_views._first_fetch()

    assert seen == [[True]] and kept == [True, False]


def test_the_screen_may_lock_again_when_the_copy_fails(kept, monkeypatch):
    def broken():
        raise RuntimeError("weg")

    monkeypatch.setattr(sync, "viewer_round", broken)

    with pytest.raises(RuntimeError):
        viewer_views._first_fetch()
    assert kept == [True, False]


def test_without_the_app_nothing_happens(monkeypatch):
    ios_awake.set_keep_awake(None)
    monkeypatch.setattr(sync, "viewer_round", lambda: None)

    viewer_views._first_fetch()


@pytest.mark.parametrize(("kind", "name"), [("iPad", "iPad"), ("", "iPhone")])
def test_the_app_names_itself_after_the_device(settings, monkeypatch, kind, name):
    settings.IOS = True
    settings.DESKTOP = True
    monkeypatch.setenv("HUISMUS_DEVICE_KIND", kind)

    assert viewer_views.default_name() == name
