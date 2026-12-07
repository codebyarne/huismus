# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The iOS builds of BeeWare beside the versions the app takes (issue #74,
step 6d; ios/maak.py, IOS_BUILDS), and what PyPI knows of their
vulnerabilities. For the summary of .github/workflows/ios.yml:

    python3 ios/ios_builds.py

Fails when the version in IOS_BUILDS has a known vulnerability and BeeWare
has a newer iOS build (then raise IOS_BUILDS), or when it finds no iOS build
at all (the check would be blind). With no newer build it only
says so; whether the app may go out then is for review-veiligheid.
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

from packaging.version import Version

sys.path.insert(0, str(Path(__file__).resolve().parent))
from maak import IOS_BUILDS  # noqa: E402

BEEWARE = "https://pypi.anaconda.org/beeware/simple/{name}/"
PYPI = "https://pypi.org/pypi/{name}/{version}/json"


def ios_versions(name: str) -> list[Version]:
    with urllib.request.urlopen(BEEWARE.format(name=name), timeout=30) as page:
        html = page.read().decode()
    found = re.findall(rf"{name}-([0-9][0-9.]*)-[^\"'#<]*ios[^\"'#<]*\.whl", html)
    return sorted({Version(v) for v in found})


def vulnerabilities(name: str, version: str) -> list[str]:
    with urllib.request.urlopen(PYPI.format(name=name, version=version), timeout=30) as page:
        data = json.load(page)
    # One advisory often comes as a GHSA and a PYSEC with each other as alias:
    # counted once.
    found: dict[str, set[str]] = {}
    for vulnerability in data.get("vulnerabilities", []):
        names = {vulnerability["id"], *vulnerability.get("aliases", [])}
        if not any(names & seen for seen in found.values()):
            found[vulnerability["id"]] = names
    return sorted(found)


def main() -> int:
    failed = False
    print("## Pakketten met een eigen iOS-build (BeeWare)")
    for name, pinned in IOS_BUILDS.items():
        versions = ios_versions(name)
        if not versions:
            # BeeWare's page changed, or the package is gone: blind, so fail.
            print(f"- {name}: geen iOS-build gevonden op {BEEWARE.format(name=name)}")
            failed = True
            continue
        newest = versions[-1]
        known = vulnerabilities(name, pinned)
        print(f"- {name} {pinned} in de app; nieuwste iOS-build: {newest}")
        if known:
            print(f"  - bekende meldingen voor {pinned}: {', '.join(known)}")
        if known and newest > Version(pinned):
            print(f"  - **Zet IOS_BUILDS in ios/maak.py op {newest}.**")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
