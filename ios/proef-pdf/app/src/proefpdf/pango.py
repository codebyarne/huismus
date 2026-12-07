# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f (#74): WeasyPrint vindt Pango op iOS.

Alles (Pango, GLib, HarfBuzz, FriBidi, FreeType, Fontconfig) zit in één
bibliotheek, pangostack.so, die Briefcase als framework in de app zet (met een
.fwork-bestand op zijn plaats, PEP 730). WeasyPrint opent elk onderdeel bij een
eigen naam; die wijzen hier allemaal naar dat ene bestand. De letters
(Liberation Sans, dezelfde als in Docker) en een fonts.conf komen mee.
"""

import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
NAMES = ("gobject", "pango", "harfbuzz", "fontconfig", "pangoft2")


def library() -> Path:
    fwork = HERE / "pangostack.fwork"
    if fwork.exists():
        return Path(sys.executable).parent / fwork.read_text().strip()
    return HERE / "pangostack.so"


def prepare() -> None:
    folder = Path(tempfile.gettempdir())
    conf = folder / "fonts.conf"
    conf.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n'
        f"<fontconfig><dir>{HERE / 'fonts'}</dir>"
        f"<cachedir>{folder / 'fontconfig'}</cachedir></fontconfig>\n"
    )
    os.environ["FONTCONFIG_FILE"] = str(conf)

    import cffi

    path = str(library())
    original = cffi.FFI.dlopen

    def dlopen(self, name, flags=0):
        if isinstance(name, str) and any(part in name for part in NAMES):
            return original(self, path, flags)
        return original(self, name, flags)

    cffi.FFI.dlopen = dlopen
