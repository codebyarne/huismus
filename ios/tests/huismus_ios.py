# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What `briefcase run iOS --test` starts instead of the app: the tests in
this folder, inside the app, in the simulator (.github/workflows/ios.yml)."""

import os
import sys
from pathlib import Path

import pytest

if __name__ == "__main__":
    here = Path(__file__).parent
    os.chdir(here.parent)
    code = pytest.main(
        ["-vv", "-rA", "--no-header", "-p", "no:cacheprovider", str(here)] + sys.argv[1:]
    )
    print(f">>>>>>>>>> EXIT {code} <<<<<<<<<<")
