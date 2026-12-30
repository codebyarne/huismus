# Licenses

Huismus is free software under the AGPL-3.0-or-later. It builds on the work of
others, each with a license of its own. This page says what is in your
installation, under which license, and where the source is.

## Huismus

Huismus is under the [GNU Affero General Public License, version 3 or
later](https://www.gnu.org/licenses/agpl-3.0.html). The source code is on
[GitHub](https://github.com/codebyarne/huismus), with the full text in
[LICENSE](https://github.com/codebyarne/huismus/blob/main/LICENSE).

## Pango and what it builds on

WeasyPrint makes the PDFs with Pango. Pango and the libraries below it are in
every installation, but each platform takes them from somewhere else:

- **Docker:** Debian's packages, installed in the image with `apt-get`
  (the [Dockerfile](https://github.com/codebyarne/huismus/blob/main/Dockerfile)).
  The source and license of each package are on
  [packages.debian.org](https://packages.debian.org/stable/libpango-1.0-0) and in
  the image under `/usr/share/doc/`.
- **Mac app:** Homebrew's packages ([Homebrew](https://formulae.brew.sh/formula/pango)),
  taken into the app ([`docs/desktop.md`](https://github.com/codebyarne/huismus/blob/main/docs/desktop.md), `scripts/build-mac.sh`).
- **Windows app:** MSYS2's packages ([MSYS2](https://packages.msys2.org/base/mingw-w64-pango)),
  taken into the app ([`docs/desktop.md`](https://github.com/codebyarne/huismus/blob/main/docs/desktop.md), `scripts/build-windows.sh`).
- **App for iPhone and iPad:** built by Huismus into one library,
  `pangostack.so`. Each source is fixed by version and checksum in
  [`ios/pango/`](https://github.com/codebyarne/huismus/tree/main/ios/pango),
  with the script that builds it.

| Library | License |
|---|---|
| [Pango](https://gitlab.gnome.org/GNOME/pango) | LGPL-2.0-or-later |
| [GLib](https://gitlab.gnome.org/GNOME/glib) | LGPL-2.1-or-later |
| [FriBidi](https://github.com/fribidi/fribidi) | LGPL-2.1-or-later |
| [proxy-libintl](https://github.com/frida/proxy-libintl) (only in the app for iPhone and iPad) | LGPL-2.0-or-later |
| [HarfBuzz](https://github.com/harfbuzz/harfbuzz) | MIT ("Old MIT") |
| [FreeType](https://freetype.org) | FreeType License (FTL) |
| [Fontconfig](https://gitlab.freedesktop.org/fontconfig/fontconfig) | HPND-sell-variant |
| [PCRE2](https://github.com/PCRE2Project/pcre2) | BSD-3-Clause WITH PCRE2-exception |
| [libffi](https://github.com/libffi/libffi) | MIT |

How Pango and the libraries below it get into Huismus is above, per
platform.

The FreeType License asks for this credit:

> Portions of this software are copyright © 2026 The FreeType Project
> (https://freetype.org). All rights reserved.

## The letters

The PDFs use [Liberation Sans](https://github.com/liberationfonts/liberation-fonts),
under the [SIL Open Font License 1.1](https://openfontlicense.org). In Docker it comes
from Debian's package `fonts-liberation`; the app for iPhone and iPad takes the
same files (`ios/pango/letters.sh`).

## Python

The Mac app, the Windows app and the app for iPhone and iPad bring Python itself,
under the [Python Software Foundation License](https://docs.python.org/3/license.html).
The app for iPhone and iPad is built with [BeeWare](https://beeware.org) (Briefcase,
Toga and Rubicon, BSD-3-Clause); Python for iOS brings OpenSSL (Apache-2.0).

## Python packages

Not every package is on every platform: pywebview and PyInstaller only in the
desktop apps, `pyobjc` only on the Mac, `pythonnet` only on Windows.

| Package | License |
|---|---|
| [asgiref](https://pypi.org/project/asgiref/) | BSD-3-Clause |
| [bottle](https://pypi.org/project/bottle/) | MIT |
| [certifi](https://pypi.org/project/certifi/) | MPL-2.0 |
| [cffi](https://pypi.org/project/cffi/) | MIT-0 |
| [clr-loader](https://pypi.org/project/clr-loader/) | MIT |
| [cryptography](https://pypi.org/project/cryptography/) | Apache-2.0 OR BSD-3-Clause |
| [cssselect2](https://pypi.org/project/cssselect2/) | BSD |
| [defusedxml](https://pypi.org/project/defusedxml/) | PSF-2.0 |
| [django](https://pypi.org/project/django/) | BSD-3-Clause |
| [et-xmlfile](https://pypi.org/project/et-xmlfile/) | MIT |
| [fonttools](https://pypi.org/project/fonttools/) | MIT |
| [gunicorn](https://pypi.org/project/gunicorn/) | MIT |
| [lxml](https://pypi.org/project/lxml/) | BSD-3-Clause |
| [markdown](https://pypi.org/project/markdown/) | BSD-3-Clause |
| [openpyxl](https://pypi.org/project/openpyxl/) | MIT |
| [pillow](https://pypi.org/project/pillow/) | MIT-CMU |
| [pillow-heif](https://pypi.org/project/pillow-heif/) | BSD-3-Clause |
| [proxy-tools](https://pypi.org/project/proxy-tools/) | MIT |
| [pycparser](https://pypi.org/project/pycparser/) | BSD-3-Clause |
| [pydyf](https://pypi.org/project/pydyf/) | BSD |
| [pyinstaller](https://pypi.org/project/pyinstaller/) | GPL-2.0-or-later, with an exception for the bootloader |
| [pyobjc-core](https://pypi.org/project/pyobjc-core/) | MIT |
| [pyobjc-framework-cocoa](https://pypi.org/project/pyobjc-framework-cocoa/) | MIT |
| [pyobjc-framework-quartz](https://pypi.org/project/pyobjc-framework-quartz/) | MIT |
| [pyobjc-framework-security](https://pypi.org/project/pyobjc-framework-security/) | MIT |
| [pyobjc-framework-uniformtypeidentifiers](https://pypi.org/project/pyobjc-framework-uniformtypeidentifiers/) | MIT |
| [pyobjc-framework-webkit](https://pypi.org/project/pyobjc-framework-webkit/) | MIT |
| [pypdf](https://pypi.org/project/pypdf/) | BSD-3-Clause |
| [pypdfium2](https://pypi.org/project/pypdfium2/) | BSD-3-Clause, Apache-2.0 and the licences of PDFium |
| [pyphen](https://pypi.org/project/pyphen/) | GPL-2.0-or-later, LGPL-2.1-or-later or MPL-1.1 |
| [pyrage](https://pypi.org/project/pyrage/) | MIT |
| [pythonnet](https://pypi.org/project/pythonnet/) | MIT |
| [pywebview](https://pypi.org/project/pywebview/) | BSD-3-Clause |
| [pywin32-ctypes](https://pypi.org/project/pywin32-ctypes/) | BSD-3-Clause |
| [qtpy](https://pypi.org/project/qtpy/) | MIT |
| [segno](https://pypi.org/project/segno/) | BSD |
| [sqlparse](https://pypi.org/project/sqlparse/) | BSD |
| [tinycss2](https://pypi.org/project/tinycss2/) | BSD |
| [tinyhtml5](https://pypi.org/project/tinyhtml5/) | MIT |
| [typing-extensions](https://pypi.org/project/typing-extensions/) | PSF-2.0 |
| [tzdata](https://pypi.org/project/tzdata/) | Apache-2.0 |
| [weasyprint](https://pypi.org/project/weasyprint/) | BSD |
| [webencodings](https://pypi.org/project/webencodings/) | BSD |
| [whitenoise](https://pypi.org/project/whitenoise/) | MIT |
