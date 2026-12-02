# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""No pages while a backup is restored (SPEC.md M11, M15).

Every request passes the gate (MaintenanceMiddleware).
Restoring (core.auto_backups.restore) closes it: new requests get a
page that says to wait and reloads itself, and the restore waits until
the requests already running have finished before it replaces the
database. The daily backup passes the gate too, and skips a round while
it is closed. The gate lives in one process: the desktop app's server,
or on Docker gunicorn's one worker (Dockerfile).
"""

import threading
from contextlib import contextmanager

from django.conf import settings
from django.http import HttpResponse
from django.utils.html import escape
from django.utils.translation import gettext

# The request that restores passes the gate itself, so it waits until it is
# the only one left.
CALLER = 1


class Busy(Exception):
    """Another restore is running, or the requests didn't finish in time."""


# Why the gate is closed, for the page that says to wait.
RESTORE, COPY = "restore", "copy"


class Gate:
    def __init__(self):
        self._condition = threading.Condition()
        self._running = 0
        self._closed = False
        self.reason = RESTORE

    @contextmanager
    def request(self):
        """Yields False, and counts nothing, while the gate is closed."""
        with self._condition:
            if self._closed:
                open_ = False
            else:
                open_ = True
                self._running += 1
        try:
            yield open_
        finally:
            if open_:
                with self._condition:
                    self._running -= 1
                    self._condition.notify_all()

    @contextmanager
    def exclusive(self, timeout: float = 60, own_requests: int = CALLER, reason: str = RESTORE):
        """Closes the gate and waits until only the caller's own request
        is still running (own_requests=0 for a background thread, which is
        no request: then until none is running). Busy when the gate is already closed (a second
        click on "Terugzetten"), or when the other requests haven't
        finished within the timeout; the gate is open again then."""
        with self._condition:
            if self._closed:
                raise Busy()
            self._closed = True
            self.reason = reason
            if not self._condition.wait_for(lambda: self._running <= own_requests, timeout=timeout):
                self._closed = False
                raise Busy()
        try:
            yield
        finally:
            with self._condition:
                self._closed = False


gate = Gate()
STATIC_PREFIX = "/" + settings.STATIC_URL.lstrip("/")


class MaintenanceMiddleware:
    """First in MIDDLEWARE, so a closed gate stops a request before it
    touches the session or the database."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Huismus's own CSS and JS touch no database: a page that shows
        # while a copy or backup is put back keeps its look and its htmx
        # (issue #74, K04).
        if request.path.startswith(STATIC_PREFIX):
            return self.get_response(request)
        with gate.request() as open_:
            if open_:
                return self.get_response(request)
        return _wait_page(gate.reason)


def _wait_page(reason: str = RESTORE):
    # No template, no database, no session: none of it is safe right now.
    # The language is the default one, since the session can't be read.
    # Huismus's own CSS passes the gate (above), so the page has its look.
    if reason == COPY:
        # A viewer puts the main device's copy in place (issue #74, K04).
        title = escape(gettext("Kopie ophalen…"))
        text = escape(gettext("Huismus zet de nieuwe kopie neer. Even geduld…"))
    else:
        title = escape(gettext("Back-up terugzetten"))
        text = escape(gettext("Huismus zet een back-up terug. Even geduld…"))
    css = escape(STATIC_PREFIX + "core/huismus.css")
    html = (
        '<!doctype html><html lang="nl"><head><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="2">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<link rel="stylesheet" href="{css}">'
        f"<title>Huismus</title></head><body>"
        '<div class="standalone"><div class="main"><main class="content content-narrow">'
        f'<div class="page-head"><div class="titles"><h1>{title}</h1>'
        f'<p class="lede">{text}</p></div></div>'
        '<div class="progress"><span style="width:100%"></span></div>'
        "</main></div></div></body></html>"
    )
    response = HttpResponse(html, status=503)
    response["Retry-After"] = "2"
    return response
