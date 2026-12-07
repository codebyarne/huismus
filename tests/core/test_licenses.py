# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The help page Licenties names everything an installation brings (issue
#74, step 6d; product-owner agent 2026-12-07): every package of uv.lock that
goes into Docker, a desktop app or the app for iPhone and iPad, every
library of the app's own Pango (ios/pango/wraps/), and the letters."""

import tomllib
from pathlib import Path

import pytest
from django.conf import settings

ROOT = Path(settings.BASE_DIR)

# Only used to build a desktop app, never inside it: what PyInstaller needs
# to read and write programs, and its own hooks. (PyInstaller's bootloader
# is in the app, so PyInstaller is on the page.)
BUILD_ONLY = {
    "altgraph",  # PyInstaller: the graph of imports
    "macholib",  # PyInstaller: Mac programs
    "pefile",  # PyInstaller: Windows programs
    "setuptools",  # PyInstaller: building
    "pyinstaller-hooks-contrib",  # PyInstaller: hooks per package
    "packaging",  # PyInstaller: versions
}
# The name of a wrap in ios/pango/wraps/ as the page shows it.
WRAP_TO_NAME = {"freetype2": "FreeType", "glib": "GLib", "fribidi": "FriBidi"}


def _shipped() -> set[str]:
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    packages = {package["name"]: package for package in lock["package"]}
    project = packages["huismus"]
    wanted = [d["name"] for d in project["dependencies"]]
    for group in ("desktop", "ios"):
        wanted += [d["name"] for d in project["dev-dependencies"][group]]
    found: set[str] = set()
    while wanted:
        name = wanted.pop()
        if name in found:
            continue
        found.add(name)
        wanted += [d["name"] for d in packages[name].get("dependencies", [])]
    return found - BUILD_ONLY


def _libraries() -> set[str]:
    names = {"Pango"}
    names |= {
        WRAP_TO_NAME.get(wrap.stem, wrap.stem)
        for wrap in (ROOT / "ios" / "pango" / "wraps").glob("*.wrap")
    }
    return names


@pytest.mark.parametrize("language", ["nl", "en"])
def test_every_package_of_an_installation_is_on_the_page(language):
    page = (ROOT / "docs" / "hulp" / f"licenties.{language}.md").read_text()
    missing = sorted(name for name in _shipped() if f"[{name}](" not in page)
    assert not missing, f"niet op Licenties: {missing}"


@pytest.mark.parametrize("language", ["nl", "en"])
def test_every_library_of_the_apps_pango_and_the_letters_are_on_the_page(language):
    page = (ROOT / "docs" / "hulp" / f"licenties.{language}.md").read_text().lower()
    missing = sorted(name for name in _libraries() if f"[{name.lower()}](" not in page)
    assert not missing, f"niet op Licenties: {missing}"
    assert "liberation sans" in page and "sil open font license 1.1" in page
    assert "portions of this software are copyright" in page  # the FTL's credit
