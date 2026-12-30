# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Puts the app for iPhone and iPad together in ios/ for Briefcase (issue
#74, step 6c; ios/README.md). Run from the repository, after collectstatic
and compilemessages:

    uv run python ios/maak.py

Writes ios/pyproject.toml and copies into ios/src/ what the app carries:
huismus/ (with the version in huismus/VERSION, as the app can carry only
folders), the desktop app's server and start screens, the help pages and
the static files. All of it is made again at every build and left out of
git (ios/.gitignore).

The packages are the versions in uv.lock (product-owner agent 2026-12-03,
F), so the job `security` checks these too: Huismus's own, without what has
no iOS version (lxml, pyrage, pillow-heif) or no use in the app (gunicorn),
with the group `ios` (cryptography), and everything they need.

WeasyPrint makes the PDFs in the app too (step 6f), with Pango from
ios/pango/bouw.sh and the letters from ios/pango/letters.sh: run those first.
"""

import os
import shutil
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "src"

NOT_IN_THE_APP = {"pypdfium2", "lxml", "pyrage", "pillow-heif", "gunicorn"}
# A package with compiled code exists for iOS only in the versions BeeWare
# builds (pypi.anaconda.org/beeware), not always the one in uv.lock. Only
# those differ here, each with the newest iOS version; the job `security`
# checks uv.lock, so ios/ios_builds.py compares these with PyPI's known
# vulnerabilities in .github/workflows/ios.yml (step 6d). 47.0.0 (2026-12-07):
# seven advisories; three are about X.509 and PKCS#7, which Huismus doesn't
# use (only X25519, ChaCha20-Poly1305 and HKDF in huismus/core/age.py; TLS
# is Python's ssl), one is the OpenSSL inside the wheel. Raise it to a newer
# iOS build when BeeWare has one, before the App Store.
IOS_BUILDS = {"cryptography": "47.0.0"}
# Smaller app (#74, step 6c): Django goes in as a copy from this computer
# (the version of uv.lock), without what the app never uses: its
# translations into ~100 languages (Huismus speaks nl and en), the admin's
# own files (the admin is never reachable in the app: it is a viewer, and
# devices.middleware refuses every address not in viewer_routes) and GIS (no
# app of Huismus uses it). That is about 20 MB of the app.
# WeasyPrint as a copy too: on PyPI it asks fonttools[woff], whose zopfli has
# no iOS version, and Huismus's PDFs have no WOFF fonts. Pyphen without its
# dictionaries (6 MB): no PDF of Huismus hyphenates (product-owner agent
# 2026-12-07, 2; tests/core/test_no_hyphens.py).
VENDORED = {"django", "weasyprint", "pyphen"}
LANGUAGES = {"nl", "en", "en_GB"}
# Of the static files, the admin's (the same reason) and the compressed
# copies WhiteNoise makes for a server on the internet: here the server is
# on the device itself.
NOT_IN_STATIC = ("admin", "*.gz", "*.br")
# The background of the window while iOS starts the app, before "Huismus
# start…": --bg of huismus.css (light), so the start screen follows on the
# same colour. iOS allows no movement there; the sparrow hops right after.
SPLASH = "#F1F5F4"
# The Python inside the app: the one Briefcase runs on (setup-python in
# .github/workflows/ios.yml). Change both together.
PYTHON = "3.13"
# How a requirement's marker reads on iOS.
IOS = {
    "sys_platform": "ios",
    "platform_system": "iOS",
    "os_name": "posix",
    "platform_python_implementation": "CPython",
    "implementation_name": "cpython",
    "python_version": PYTHON,
    "python_full_version": f"{PYTHON}.0",
    "platform_machine": "arm64",
    "extra": "",
}
# Pango for the simulator (CI) or a device (6d): HUISMUS_IOS_SDK=iphoneos.
SDK = os.environ.get("HUISMUS_IOS_SDK", "iphonesimulator")
# The sizes Briefcase wants for the icon of an iOS app.
# What iOS shows when the app first asks for the camera (docs/schrijfwijzer.md).
CAMERA = "Huismus gebruikt de camera voor een foto van je bonnetje."
# Full bleed (maskable): iOS rounds the corners itself.
ICON = "icon-maskable-512.png"
ICON_SIZES = (20, 29, 40, 58, 60, 76, 80, 87, 120, 152, 167, 180, 1024)
# The picture while iOS starts the app: Briefcase takes it from the same
# icon name, in these sizes. Without them it shows BeeWare's bee; with a
# sparrow there were two loading screens, a still one and the hopping one of
# "Huismus start…" (TestFlight, #74 step 6d). So a clear picture: only the
# start colour (SPLASH), then the sparrow hops.
SPLASH_SIZES = (640, 1280, 1920)


def requirements(lock: dict) -> list[str]:
    """Pinned, from the project's dependencies and the group `ios` down:
    a dependency without a marker always, one with a marker when it holds
    on iOS. The version of uv.lock, except for IOS_BUILDS."""
    from packaging.markers import Marker

    packages = {package["name"]: package for package in lock["package"]}
    project = packages["huismus"]
    wanted = [d["name"] for d in project["dependencies"] if d["name"] not in NOT_IN_THE_APP]
    wanted += [d["name"] for d in project["dev-dependencies"]["ios"]]
    found: dict[str, str] = {}
    while wanted:
        name = wanted.pop()
        if name in found:
            continue
        found[name] = packages[name]["version"]
        for dependency in packages[name].get("dependencies", []):
            marker = dependency.get("marker")
            if marker is None or Marker(marker).evaluate(IOS):
                wanted.append(dependency["name"])
    found.update((name, version) for name, version in IOS_BUILDS.items() if name in found)
    return [f"{name}=={version}" for name, version in sorted(found.items()) if name not in VENDORED]


def pyproject(version: str, requires: list[str]) -> str:
    listed = ",\n".join(f'    "{r}"' for r in requires)
    return f'''# Made by ios/maak.py; not in git.
[tool.briefcase]
project_name = "Huismus"
bundle = "nl.mijnhuismus"
version = "{version}"
url = "https://mijnhuismus.nl"
license.file = "LICENSE"
author = "Huismus contributors"

[tool.briefcase.app.huismus_ios]
formal_name = "Huismus"
description = "Je administratie onderweg: kijk mee met je hoofdapparaat."
icon = "icons/huismus"
sources = [
    "src/huismus_ios",
    "src/huismus",
    "src/desktop",
    "src/docs",
    "src/staticfiles",
    "src/django",
    "src/weasyprint",
    "src/pyphen",
]
test_sources = ["tests"]
# Without it iOS stops the app the moment the camera opens (a photo of a
# receipt, TestFlight #74 step 6d). The photo picker needs no permission.
permission.camera = "{CAMERA}"
requires = [
{listed},
]
test_requires = ["pytest"]

[tool.briefcase.app.huismus_ios.iOS]
requires = ["toga-iOS~=0.5.0", "std-nslog~=1.0.3"]
splash_background_color = "{SPLASH}"
# Apple asks at every upload whether the app uses encryption beyond what
# iOS exempts. Huismus only uses HTTPS (Dropbox, WebDAV, mail) and the open
# age format for the user's own copy: exempt, so App Store Connect asks no
# more (issue #74, step 6d-3).
info."ITSAppUsesNonExemptEncryption" = false
'''


def copy(source: Path, target: Path) -> None:
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.po"))


def django() -> None:
    """Django, as installed here from uv.lock, without what the app never
    uses (VENDORED)."""
    import django as installed

    source = Path(installed.__file__).parent
    target = SRC / "django"
    shutil.rmtree(target, ignore_errors=True)

    def leave_out(folder: str, names: list[str]) -> set[str]:
        here = Path(folder)
        out = {name for name in names if name == "__pycache__"}
        if here.name == "locale":
            # A folder per language; the module beside them (LANG_INFO) stays.
            out |= {n for n in names if (here / n).is_dir() and n not in LANGUAGES}
        if here == source / "contrib":
            out |= {"gis"}
        if here == source / "contrib" / "admin":
            out |= {"static"}
        return out

    shutil.copytree(source, target, ignore=leave_out)


def weasyprint() -> None:
    """WeasyPrint and Pyphen as installed here from uv.lock, Pyphen without
    its dictionaries; Pango as one library and the letters (VENDORED)."""
    import importlib.metadata
    import importlib.util

    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    versions = {p["name"]: p["version"] for p in lock["package"]}
    here = importlib.metadata.version("weasyprint")
    if here != versions["weasyprint"]:
        sys.exit(f"WeasyPrint {here} hier, {versions['weasyprint']} in uv.lock")
    # Found, not imported: WeasyPrint loads Pango on import, which the Mac
    # that builds the app need not have.
    for name in ("weasyprint", "pyphen"):
        source = Path(importlib.util.find_spec(name).submodule_search_locations[0])
        target = SRC / name
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(
            source, target, ignore=shutil.ignore_patterns("__pycache__", "dictionaries")
        )
    (SRC / "pyphen" / "dictionaries").mkdir()
    pango = HERE / "pango" / "uit"
    library = pango / SDK / "pangostack.so"
    letters = sorted((pango / "letters").glob("*.ttf"))
    if not library.exists() or not letters:
        sys.exit(f"Eerst: ios/pango/bouw.sh {SDK} en ios/pango/letters.sh")
    shutil.copy2(library, SRC / "huismus_ios" / "pangostack.so")
    fonts = SRC / "huismus_ios" / "fonts"
    shutil.rmtree(fonts, ignore_errors=True)
    fonts.mkdir()
    for letter in letters:
        shutil.copy2(letter, fonts / letter.name)


def icons() -> None:
    from PIL import Image

    folder = HERE / "icons"
    folder.mkdir(exist_ok=True)
    # Full bleed: iOS rounds the corners itself.
    source = Image.open(ROOT / "huismus" / "core" / "static" / "core" / "icons" / ICON)
    for size in ICON_SIZES:
        icon = source.convert("RGB").resize((size, size), Image.LANCZOS)
        icon.save(folder / f"huismus-{size}.png")
    for size in SPLASH_SIZES:
        Image.new("RGBA", (size, size), (0, 0, 0, 0)).save(folder / f"huismus-{size}.png")


def main() -> None:
    staticfiles = ROOT / "staticfiles"
    if not (staticfiles / "staticfiles.json").exists():
        sys.exit("Eerst: python manage.py collectstatic")
    if not list((ROOT / "huismus" / "locale").glob("*/LC_MESSAGES/django.mo")):
        sys.exit("Eerst: python manage.py compilemessages")
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    version = data["project"]["version"]
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    requires = requirements(lock)

    copy(ROOT / "huismus", SRC / "huismus")
    (SRC / "huismus" / "VERSION").write_text(version + "\n")
    desktop = SRC / "desktop"
    shutil.rmtree(desktop, ignore_errors=True)
    desktop.mkdir()
    for name in ("__init__.py", "server.py", "screens.py", "paths.py"):
        shutil.copy2(ROOT / "desktop" / name, desktop / name)
    docs = SRC / "docs"
    shutil.rmtree(docs, ignore_errors=True)
    for name in ("hulp", "uitleg"):
        shutil.copytree(ROOT / "docs" / name, docs / name)
    shutil.rmtree(SRC / "staticfiles", ignore_errors=True)
    shutil.copytree(staticfiles, SRC / "staticfiles", ignore=shutil.ignore_patterns(*NOT_IN_STATIC))
    django()
    weasyprint()
    shutil.copy2(ROOT / "LICENSE", HERE / "LICENSE")
    icons()
    (HERE / "pyproject.toml").write_text(pyproject(version, requires))
    print(f"Huismus {version} voor iOS, {len(requires)} pakketten:")  # noqa: T201
    print("\n".join(requires))  # noqa: T201


if __name__ == "__main__":
    main()
