# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app for iPhone and iPad points the names WeasyPrint opens its
libraries by at its one pangostack (ios/src/huismus_ios/pdf.py, issue #74,
step 6f). Those must be the first names WeasyPrint tries, else a WeasyPrint
of a newer uv.lock opens nothing in the app."""

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_the_names_are_the_first_weasyprint_tries():
    sys.path.insert(0, str(ROOT / "ios" / "src"))
    try:
        from huismus_ios import pdf
    finally:
        sys.path.remove(str(ROOT / "ios" / "src"))
    folder = Path(importlib.util.find_spec("weasyprint").submodule_search_locations[0])
    text = (folder / "text" / "ffi.py").read_text()
    first = set(re.findall(r"_dlopen\(\s*ffi,\s*'([^']+)'", text))

    assert first == pdf.FIRST_NAMES
