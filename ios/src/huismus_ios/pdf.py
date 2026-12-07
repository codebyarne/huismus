# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""WeasyPrint in the app for iPhone and iPad (issue #74, step 6f): the same
PDF maker as Docker and the desktop apps, with its own Pango.

Pango and all below it are in one library, pangostack.so (ios/pango/bouw.sh),
which Briefcase puts in the app as a framework, leaving pangostack.fwork in
its place (PEP 730). WeasyPrint opens each part by a name of its own; those
names all point at that one file here. The letters are Liberation Sans, the
same files as in Docker (ios/pango/letters.sh), with a fonts.conf of their own.

Where there is no pangostack (the tests on Linux) nothing changes: WeasyPrint
finds the system's Pango.
"""

import os
import sys
from pathlib import Path

HERE = Path(__file__).parent
# The first name weasyprint/text/ffi.py tries for each library. A name it
# doesn't try first never reaches dlopen: the first one opens.
FIRST_NAMES = frozenset(
    {
        "libgobject-2.0-0",
        "libpango-1.0-0",
        "libharfbuzz-0",
        "libharfbuzz-subset-0",
        "libharfbuzz-vector-0",
        "libfontconfig-1",
        "libpangoft2-1.0-0",
    }
)


def library() -> Path | None:
    framework = HERE / "pangostack.fwork"
    if framework.exists():
        return Path(sys.executable).parent / framework.read_text().strip()
    built = HERE / "pangostack.so"
    return built if built.exists() else None


def prepare(cache: Path) -> bool:
    """Before WeasyPrint is imported. False where the app brings no Pango."""
    found = library()
    if found is None:
        return False
    cache.mkdir(parents=True, exist_ok=True)
    conf = cache / "fonts.conf"
    conf.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n'
        f"<fontconfig><dir>{HERE / 'fonts'}</dir>"
        f"<cachedir>{cache / 'fontconfig'}</cachedir></fontconfig>\n"
    )
    os.environ["FONTCONFIG_FILE"] = str(conf)

    import cffi

    original = cffi.FFI.dlopen

    def dlopen(self, name, flags=0):
        return original(self, str(found) if name in FIRST_NAMES else name, flags)

    cffi.FFI.dlopen = dlopen
    return True
