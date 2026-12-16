# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The gist of an iOS crash report (.ips) for the log of ios.yml: the
exception, its reason, and the frames of the thread that crashed and of the
last exception. Only the standard library: it runs on the Mac of GitHub.

    python3 ios/crashrapport.py <report.ips>
"""

import json
import sys
from pathlib import Path


def main(path: Path) -> None:
    text = path.read_text(errors="replace")
    header, _newline, body = text.partition("\n")
    report = json.loads(body)
    print("Crashrapport:", json.loads(header).get("app_version"), report.get("exception"))  # noqa: T201
    print("Reden:", report.get("exceptionReason", {}).get("composed_message"))  # noqa: T201
    # What iOS itself says about the abort (often the exception's message).
    for line in report.get("asi", {}).values():
        print("Uitleg van iOS:", line)  # noqa: T201
    images = report.get("usedImages", [])

    def frames(stack):
        for frame in stack[:30]:
            image = images[frame["imageIndex"]] if frame.get("imageIndex") is not None else {}
            print("  ", image.get("name"), frame.get("symbol"))  # noqa: T201

    if report.get("lastExceptionBacktrace"):
        print("Laatste exception:")  # noqa: T201
        frames(report["lastExceptionBacktrace"])
    crashed = report.get("faultingThread")
    if crashed is not None:
        print("Draad die crashte:")  # noqa: T201
        frames(report["threads"][crashed]["frames"])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
