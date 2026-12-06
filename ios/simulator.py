# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The newest simulator of a kind (iPhone or iPad), from
`xcrun simctl list devices available -j` on stdin (.github/workflows/ios.yml)."""

import json
import sys

kind = sys.argv[1]
runtimes = json.load(sys.stdin)["devices"]
for runtime, devices in sorted(runtimes.items(), reverse=True):
    if "iOS" not in runtime:
        continue
    for device in devices:
        if device["name"].startswith(kind):
            print(device["udid"])  # noqa: T201
            sys.exit(0)
sys.exit(f"geen simulator voor {kind}")
