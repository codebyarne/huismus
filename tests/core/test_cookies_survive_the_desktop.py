# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""No choice of the user lives only in a cookie or in browser storage.

The window of the desktop app forgets every cookie and localStorage at each
start (pywebview's private mode), so a choice kept only there is gone after
a restart: the language was (issue #494, BUGS-BY-HAND.md). Each cookie
Huismus sets is listed here with why that's fine; a new one fails this
test until someone says so."""

import re
from pathlib import Path

CODE = Path(__file__).resolve().parents[2] / "huismus"

ALLOWED = {
    # Lives a minute, for one download (export.views, app.js data-download).
    "DOWNLOAD_COOKIE",
    # Also kept per user in the database (core.saved_language).
    "settings.LANGUAGE_COOKIE_NAME",
    # The window's own token, new at every start (core.desktop).
    "COOKIE",
}


def _set_cookies():
    found = set()
    for path in CODE.rglob("*.py"):
        for name in re.findall(r"\.set_cookie\(\s*([\w.]+)", path.read_text()):
            found.add((name, path.relative_to(CODE).as_posix()))
    return found


def test_every_cookie_huismus_sets_is_known_to_survive_a_desktop_restart():
    unknown = sorted(f"{name} in {path}" for name, path in _set_cookies() if name not in ALLOWED)

    assert _set_cookies(), "the search found no set_cookie at all"
    assert unknown == []


def test_no_script_of_huismus_keeps_anything_in_browser_storage():
    scripts = [p for p in CODE.rglob("*.js") if "vendor" not in p.parts]
    html = list(CODE.rglob("*.html"))

    users = [
        p.relative_to(CODE).as_posix()
        for p in scripts + html
        if re.search(r"\b(localStorage|sessionStorage)\b", p.read_text())
    ]

    assert scripts and users == []
