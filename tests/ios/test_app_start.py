# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad starts on Linux as it would on iOS (issue #74,
step 6c; product-owner agent 2026-12-03, F): in a process of its own, with
the app's settings, where lxml, pyrage, pillow-heif and gunicorn
can't be imported, as they don't exist on iOS. The simulator runs the same
check (.github/workflows/ios.yml)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# What has no iOS version (docs/plannen/74-synchroniseren.md, "Uitkomst van de proef").
NOT_ON_IOS = ("lxml", "pyrage", "pillow_heif", "gunicorn")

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


IN_APP = """
import sys
for name in {names!r}:
    sys.modules[name] = None
sys.path[:0] = [{root!r}, {ios!r}]
import pytest
options = ["-q", "-o", "addopts=", "--import-mode=importlib"]
sys.exit(pytest.main(options + ["-p", "no:cacheprovider", "-p", "no:django", {tests!r}]))
"""


def test_the_tests_inside_the_app_pass_on_linux(tmp_path):
    """ios/tests/ as the simulator runs them: link with a copy that Huismus on
    a computer wrote (ios/maak_kopie.py, with pyrage), fetch and decrypt it,
    and add an expense."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "SECRET_KEY": "test-ios"}
    made = subprocess.run(
        [sys.executable, str(ROOT / "ios" / "maak_kopie.py"), str(tmp_path / "fixtures")],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    assert made.returncode == 0, made.stdout + made.stderr
    code = IN_APP.format(
        names=NOT_ON_IOS,
        root=str(ROOT),
        ios=str(ROOT / "ios" / "src"),
        tests=str(ROOT / "ios" / "tests" / "test_in_app.py"),
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=600,
        env={**env, "HUISMUS_APP_FIXTURES": str(tmp_path / "fixtures")},
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_app_takes_the_versions_of_uv_lock_without_what_ios_lacks():
    """ios/maak.py: pinned from the lock, what has no iOS version left out
    with what only it needs, a marker read as on iOS."""
    sys.path.insert(0, str(ROOT / "ios"))
    try:
        import maak
    finally:
        sys.path.remove(str(ROOT / "ios"))
    lock = {
        "package": [
            {
                "name": "huismus",
                "dependencies": [{"name": "django"}, {"name": "weasyprint"}, {"name": "lxml"}],
                "dev-dependencies": {"ios": [{"name": "cryptography"}]},
            },
            {
                "name": "django",
                "version": "5.2.17",
                "dependencies": [
                    {"name": "sqlparse"},
                    {"name": "tzdata", "marker": "sys_platform == 'win32'"},
                ],
            },
            {"name": "weasyprint", "version": "68.0", "dependencies": [{"name": "pydyf"}]},
            {"name": "lxml", "version": "6.0.0", "dependencies": [{"name": "zopfli"}]},
            {"name": "zopfli", "version": "0.4.3"},
            {"name": "cryptography", "version": "51.0.0"},
            {"name": "sqlparse", "version": "0.6.0"},
            {"name": "tzdata", "version": "2026.1"},
            {"name": "pydyf", "version": "0.11.0"},
        ]
    }
    expected_crypto = f"cryptography=={maak.IOS_BUILDS.get('cryptography', '51.0.0')}"
    # Django and WeasyPrint go in as a copy (VENDORED), their own dependencies
    # by pip; lxml not at all, nor what only it needs.
    assert maak.requirements(lock) == [expected_crypto, "pydyf==0.11.0", "sqlparse==0.6.0"]


def test_the_app_brings_root_certificates():
    """Python on iOS can't read the root certificates of iOS: without
    certifi in the app, HTTPS to Dropbox, WebDAV and mail fail (issue #74,
    step 6d)."""
    import tomllib

    sys.path.insert(0, str(ROOT / "ios"))
    try:
        import maak
    finally:
        sys.path.remove(str(ROOT / "ios"))
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    assert any(r.startswith("certifi==") for r in maak.requirements(lock))


def test_the_app_says_why_it_uses_the_camera():
    """Without NSCameraUsageDescription iOS stops the app when the camera
    opens for a photo of a receipt (TestFlight, #74 step 6d)."""
    import tomllib

    sys.path.insert(0, str(ROOT / "ios"))
    try:
        import maak
    finally:
        sys.path.remove(str(ROOT / "ios"))
    config = tomllib.loads(maak.pyproject("1.0", ["pillow==13.0.0"]))
    app = config["tool"]["briefcase"]["app"]["huismus_ios"]
    assert app["permission"]["camera"] == maak.CAMERA


def test_the_app_tells_apple_its_encryption_is_exempt():
    """App Store Connect asks at every build whether the app uses
    encryption beyond what Apple exempts; only HTTPS and the age format of
    the user's own copy, so the Info.plist says no (issue #74, step 6d-3)."""
    import tomllib

    sys.path.insert(0, str(ROOT / "ios"))
    try:
        import maak
    finally:
        sys.path.remove(str(ROOT / "ios"))
    config = tomllib.loads(maak.pyproject("1.0", ["pillow==13.0.0"]))
    ios = config["tool"]["briefcase"]["app"]["huismus_ios"]["iOS"]
    assert ios["info"]["ITSAppUsesNonExemptEncryption"] is False
