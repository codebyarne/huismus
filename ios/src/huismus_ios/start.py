# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starting Huismus inside the app for iPhone and iPad (issue #74, step 6c).

Without Toga or anything of iOS, so the same steps run on Linux in the
tests (tests/ios/test_app_start.py) and in the simulator (ios/tests/):
the settings of the app, the folder of the administration, the server on
127.0.0.1 with a token new at every start, and check(), which opens the
first page as the window would.

The server and the two screens before Django runs ("Huismus start…",
"Huismus kon niet starten") are the desktop app's (desktop/server.py,
desktop/screens.py); ios/maak.py copies them into the app.
"""

import logging
import os
import secrets
import sys
from pathlib import Path

logger = logging.getLogger("huismus.ios")


def configure(data: Path) -> None:
    """The settings of the app, before Django is set up. A desktop app
    (the window token, no login, HUISMUS_DESKTOP), and HUISMUS_IOS: always
    a viewer, the age format without pyrage, PDFs with its own Pango
    (huismus_ios/pdf.py) but no Word or auditfile, updated by the App Store
    (huismus/config/settings.py)."""
    import tempfile

    from huismus_ios import pdf

    data.mkdir(parents=True, exist_ok=True)
    # Outside the administration: the fonts' cache can always be made again.
    if not pdf.prepare(Path(tempfile.gettempdir()) / "huismus-pdf") and sys.platform == "ios":
        # A build without ios/pango: every PDF would fail.
        logger.error("Geen pangostack.so in de app: pdf's maken lukt niet")
    os.environ["DJANGO_SETTINGS_MODULE"] = "huismus.config.settings"
    os.environ["HUISMUS_DESKTOP"] = "true"
    os.environ["HUISMUS_IOS"] = "true"
    os.environ["HUISMUS_DATA_DIR"] = str(data)
    os.environ["HUISMUS_WINDOW_TOKEN"] = secrets.token_urlsafe(32)
    use_the_apps_certificates()


def use_the_apps_certificates() -> None:
    """HTTPS (Dropbox, WebDAV, mail with TLS) checks a server against the root
    certificates the app brings, certifi's (issue #74, step 6d): Python on
    iOS can't read those of iOS, so without them every server is refused.
    As the desktop app (desktop/app.py). setdefault: an SSL_CERT_FILE set on
    purpose (the tests' own WebDAV server) still wins."""
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())


def start_url(url: str, page: str = "") -> str:
    """Where the window goes first: trades the token for a cookie, then to
    `page` (a page of Huismus only) or the overview (huismus/core/desktop.py,
    WindowTokenMiddleware)."""
    from urllib.parse import urlencode

    from huismus.core.desktop import START_PATH

    query = {"token": os.environ["HUISMUS_WINDOW_TOKEN"]}
    if page:
        query["next"] = page
    return f"{url}{START_PATH}?{urlencode(query)}"


def server_answers(url: str) -> bool:
    """Whether the server still runs after the app was in the background.
    Any answer counts: without the window's cookie it is 403
    (huismus/core/desktop.py), which still means it runs. No answer at all:
    iOS stopped it."""
    import urllib.error
    import urllib.request

    try:
        urllib.request.urlopen(f"{url}/favicon.ico", timeout=2).close()
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False
    return True


def check() -> int:
    """After configure(): starts everything except the window and opens the
    first page as the window would, K00 on an empty administration. 0 when
    it works. For a build that nobody looks at (the simulator, the tests)."""
    import urllib.request

    from desktop.server import Server

    server = Server()
    try:
        url = server.start()
        window = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
        with window.open(start_url(url), timeout=30) as page:
            body = page.read().decode()
            if page.status != 200 or page.url != f"{url}/":
                raise RuntimeError(f"eerste pagina: {page.status} {page.url}")
        if 'id="koppelen-app"' not in body:
            raise RuntimeError("de eerste start toont niet het koppelen van de app")
    except Exception:
        logger.exception("Controle van de app mislukt")
        print("Controle mislukt", file=sys.stderr)  # noqa: T201
        return 1
    finally:
        server.stop()
    print("Huismus werkt in de app:", url)  # noqa: T201
    return 0


# Foundation's key for "leave this out of the device's backup".
EXCLUDED_KEY = "NSURLIsExcludedFromBackupKey"


def exclude_from_backup(folder: Path) -> None:
    """The administration stays out of the iPhone's own backup (iCloud or a
    computer): restoring an old one would set the series B back and give a
    number out twice (hard rule 3; product-owner agent 2026-12-03, C). It is
    on the main device and in your cloud already. The data protection of
    iOS stays its default (encrypted until the device is first unlocked
    after it starts); not lower. iOS only."""
    from rubicon.objc import ObjCClass

    url = ObjCClass("NSURL").fileURLWithPath(str(folder), isDirectory=True)
    if not url.setResourceValue(True, forKey=EXCLUDED_KEY, error=None):
        raise OSError(f"{folder} niet buiten de back-up gezet")


def excluded_from_backup(folder: Path) -> bool:
    from rubicon.objc import ObjCClass

    url = ObjCClass("NSURL").fileURLWithPath(str(folder), isDirectory=True)
    values = url.resourceValuesForKeys([EXCLUDED_KEY], error=None)
    return bool(values and values.objectForKey(EXCLUDED_KEY))
