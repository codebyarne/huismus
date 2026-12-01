# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every address of Huismus asks for a login, unless it is on PUBLIC with
its reason. Login is per view (@login_required), so a new view without it
would be open to anyone who can reach Huismus; this test walks every route
the URL configuration has and fails on one that answers a visitor who
isn't logged in."""

import re
import uuid

import pytest
from django.urls import URLPattern, URLResolver, get_resolver
from django.views.generic import RedirectView

pytestmark = pytest.mark.django_db

# The routes that answer without a login, by address, with why.
PUBLIC = {
    "login/": "the login page itself",
    "logout/": "logging out ends a session; without one it only goes to the login page",
    "i18n/setlang/": "the language switch on the login page",
    "favicon.ico": "the browser asks for it before anyone logs in",
    "manifest.webmanifest": "the app-install file (core.pwa)",
    "sw.js": "the app-install file (core.pwa)",
    "offline/": "the page the app-install file shows without a connection (core.pwa)",
    "mcp": "the AI connection, which checks its own key (assistants.views)",
}

# A value for each kind of path parameter, so every route can be called.
SAMPLES = {"int": "1", "slug": "x", "str": "x", "path": "x", "uuid": str(uuid.uuid4())}


def _routes(patterns, prefix=""):
    """(address, name, view) of every route outside Django's admin, which
    has a login of its own."""
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            if getattr(pattern, "app_name", None) == "admin":
                continue
            yield from _routes(pattern.url_patterns, prefix + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            yield prefix + str(pattern.pattern), pattern.name, pattern.callback


def _address(route: str) -> str:
    def sample(match):
        return SAMPLES.get(match.group(1) or "str", "x")

    path = re.sub(r"<(?:(\w+):)?\w+>", sample, route)
    path = path.lstrip("^").rstrip("$").replace("\\", "")
    return "/" + path


def _is_redirect_view(view) -> bool:
    """A RedirectView only sends on to another address, which asks for the
    login itself."""
    view_class = getattr(view, "view_class", None)
    return view_class is not None and issubclass(view_class, RedirectView)


ROUTES = [
    (route, name, view)
    for route, name, view in _routes(get_resolver().url_patterns)
    if route not in PUBLIC and not _is_redirect_view(view)
]


def test_the_walk_finds_the_routes_and_every_public_one_exists():
    assert len(ROUTES) > 100, "the walk over the URL configuration found too little"
    every = {route for route, _name, _view in _routes(get_resolver().url_patterns)}
    assert set(PUBLIC) <= every, set(PUBLIC) - every


@pytest.mark.parametrize("route, name, view", ROUTES, ids=[r[0] or "/" for r in ROUTES])
def test_a_visitor_who_is_not_logged_in_goes_to_the_login(client, route, name, view):
    address = _address(route)
    checked = 0
    for method in (client.get, client.post):
        response = method(address)
        # 405: a view that only takes the other method; the other one
        # must still send to the login.
        if response.status_code == 405:
            continue
        assert response.status_code == 302, (address, response.status_code)
        assert response.url.startswith("/login/"), (address, response.url)
        checked += 1
    assert checked, f"{address} takes neither GET nor POST: check it by hand"
