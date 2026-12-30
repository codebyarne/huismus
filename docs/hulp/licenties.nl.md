# Licenties

Huismus is vrije software onder de AGPL-3.0-or-later. Hij bouwt op werk van
anderen, elk met een eigen licentie. Hier staat wat er in je installatie zit,
onder welke licentie, en waar de bron staat.

## Huismus

Huismus valt onder de [GNU Affero General Public License, versie 3 of
later](https://www.gnu.org/licenses/agpl-3.0.html). De broncode staat op
[GitHub](https://github.com/codebyarne/huismus), met de volledige tekst in
[LICENSE](https://github.com/codebyarne/huismus/blob/main/LICENSE).

## Pango en wat eronder ligt

WeasyPrint maakt de pdf's met Pango. Pango en de bibliotheken eronder zitten in
elke installatie, maar elk platform haalt ze ergens anders vandaan:

- **Docker:** de pakketten van Debian, in het image geïnstalleerd met `apt-get`
  (de [Dockerfile](https://github.com/codebyarne/huismus/blob/main/Dockerfile)).
  De bron en de licentie van elk pakket staan op
  [packages.debian.org](https://packages.debian.org/stable/libpango-1.0-0) en in
  het image onder `/usr/share/doc/`.
- **Mac-app:** de pakketten van [Homebrew](https://formulae.brew.sh/formula/pango),
  meegenomen in de app ([`docs/desktop.md`](https://github.com/codebyarne/huismus/blob/main/docs/desktop.md), `scripts/build-mac.sh`).
- **Windows-app:** de pakketten van [MSYS2](https://packages.msys2.org/base/mingw-w64-pango),
  meegenomen in de app ([`docs/desktop.md`](https://github.com/codebyarne/huismus/blob/main/docs/desktop.md), `scripts/build-windows.sh`).
- **App voor iPhone en iPad:** zelf gebouwd tot één bibliotheek,
  `pangostack.so`. Elke bron staat vast op versie en controlegetal in
  [`ios/pango/`](https://github.com/codebyarne/huismus/tree/main/ios/pango),
  met het script dat hem bouwt.

| Bibliotheek | Licentie |
|---|---|
| [Pango](https://gitlab.gnome.org/GNOME/pango) | LGPL-2.0-or-later |
| [GLib](https://gitlab.gnome.org/GNOME/glib) | LGPL-2.1-or-later |
| [FriBidi](https://github.com/fribidi/fribidi) | LGPL-2.1-or-later |
| [proxy-libintl](https://github.com/frida/proxy-libintl) (alleen in de app voor iPhone en iPad) | LGPL-2.0-or-later |
| [HarfBuzz](https://github.com/harfbuzz/harfbuzz) | MIT ("Old MIT") |
| [FreeType](https://freetype.org) | FreeType License (FTL) |
| [Fontconfig](https://gitlab.freedesktop.org/fontconfig/fontconfig) | HPND-sell-variant |
| [PCRE2](https://github.com/PCRE2Project/pcre2) | BSD-3-Clause WITH PCRE2-exception |
| [libffi](https://github.com/libffi/libffi) | MIT |

Hoe Pango en de bibliotheken eronder in Huismus komen, staat per platform
hierboven.

De FreeType License vraagt deze vermelding:

> Portions of this software are copyright © 2026 The FreeType Project
> (https://freetype.org). All rights reserved.

## De letters

De pdf's gebruiken [Liberation Sans](https://github.com/liberationfonts/liberation-fonts),
onder de [SIL Open Font License 1.1](https://openfontlicense.org). In Docker komt hij
uit het Debian-pakket `fonts-liberation`; de app voor iPhone en iPad neemt
dezelfde bestanden mee (`ios/pango/letters.sh`).

## Python

De Mac-app, de Windows-app en de app voor iPhone en iPad nemen Python zelf mee,
onder de [Python Software Foundation License](https://docs.python.org/3/license.html).
De app voor iPhone en iPad is gebouwd met [BeeWare](https://beeware.org) (Briefcase,
Toga en Rubicon, BSD-3-Clause); Python voor iOS neemt OpenSSL mee
(Apache-2.0).

## Python-pakketten

Niet elk pakket zit op elk platform: pywebview en PyInstaller alleen in de
desktop-apps, `pyobjc` alleen op de Mac, `pythonnet` alleen op Windows.

| Pakket | Licentie |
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
| [pyinstaller](https://pypi.org/project/pyinstaller/) | GPL-2.0-or-later, met een uitzondering voor de bootloader |
| [pyobjc-core](https://pypi.org/project/pyobjc-core/) | MIT |
| [pyobjc-framework-cocoa](https://pypi.org/project/pyobjc-framework-cocoa/) | MIT |
| [pyobjc-framework-quartz](https://pypi.org/project/pyobjc-framework-quartz/) | MIT |
| [pyobjc-framework-security](https://pypi.org/project/pyobjc-framework-security/) | MIT |
| [pyobjc-framework-uniformtypeidentifiers](https://pypi.org/project/pyobjc-framework-uniformtypeidentifiers/) | MIT |
| [pyobjc-framework-webkit](https://pypi.org/project/pyobjc-framework-webkit/) | MIT |
| [pypdf](https://pypi.org/project/pypdf/) | BSD-3-Clause |
| [pypdfium2](https://pypi.org/project/pypdfium2/) | BSD-3-Clause, Apache-2.0 en de licenties van PDFium |
| [pyphen](https://pypi.org/project/pyphen/) | GPL-2.0-or-later, LGPL-2.1-or-later of MPL-1.1 |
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
