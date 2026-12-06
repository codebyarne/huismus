# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad starts on Linux as it would on iOS (issue #74,
step 6c; product-owner agent 2026-12-03, F): in a process of its own, with
the app's settings, where WeasyPrint, lxml, pyrage, pillow-heif and gunicorn
can't be imported, as they don't exist on iOS. The simulator runs the same
check (.github/workflows/ios.yml)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# What has no iOS version (docs/plannen/74-synchroniseren.md, "Uitkomst van de proef").
NOT_ON_IOS = ("weasyprint", "lxml", "pyrage", "pillow_heif", "gunicorn")

RUNNER = """
import sys
for name in {names!r}:
    sys.modules[name] = None  # import raises ImportError, as on iOS
sys.path[:0] = [{root!r}, {ios!r}]
from pathlib import Path
from django.conf import settings
from huismus_ios import start

start.configure(Path({data!r}))
# Without collectstatic: the files from the source, as settings_test.
settings.STORAGES = {{
    **settings.STORAGES,
    "staticfiles": {{"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
}}
sys.exit(start.check())
"""


def test_the_app_starts_without_what_ios_lacks(tmp_path):
    code = RUNNER.format(
        names=NOT_ON_IOS, root=str(ROOT), ios=str(ROOT / "ios" / "src"), data=str(tmp_path)
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "SECRET_KEY": "test-ios"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Huismus werkt in de app" in result.stdout
