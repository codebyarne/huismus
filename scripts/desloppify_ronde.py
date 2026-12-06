# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Is a code health pass with desloppify due before this release?

Every five releases, one pass (docs/desloppify.md). docs/desloppify.toml says which
release the last pass came after. Five releases out since then: the next
release waits for a new pass. Run by the job `security` in release.yml, and
before a release PR:

    python3 scripts/desloppify_ronde.py

Exit 0 when the release may go; 1, with the reason, when a pass is due.
Standard library only, so it runs without the project's environment."""

import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVERY = 5

Version = tuple[int, ...]


def parse(text: str) -> Version:
    return tuple(int(part) for part in text.removeprefix("v").split("."))


def releases_since(last_pass: Version, releasing: Version, released: list[Version]) -> int:
    """Releases out after the pass and before the one being made now. Its own
    tag may exist already (in release.yml it does), so it doesn't count."""
    return sum(1 for version in released if last_pass < version < releasing)


def released_versions() -> list[Version]:
    """The version tags on GitHub, so a shallow checkout sees them all."""
    output = subprocess.run(
        ["git", "ls-remote", "--tags", "origin", "v*"],  # noqa: S607 (git as on PATH, like CI)
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    tags = re.findall(r"refs/tags/(v\d+(?:\.\d+)*)$", output, re.M)
    return [parse(tag) for tag in tags]


def main() -> int:
    last_pass = parse(tomllib.loads((ROOT / "docs/desloppify.toml").read_text())["na_release"])
    releasing = parse(tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"])
    since = releases_since(last_pass, releasing, released_versions())
    shown = ".".join(map(str, last_pass))
    if since >= EVERY:
        print(  # noqa: T201
            f"Eerst een ronde desloppify: {since} releases sinds de vorige ronde "
            f"(na {shown}), en elke {EVERY} releases hoort er een. "
            "Hoe: docs/desloppify.md.",
            file=sys.stderr,
        )
        return 1
    left = EVERY - since
    print(  # noqa: T201
        f"Desloppify: {since} releases sinds de vorige ronde (na {shown}); "
        f"deze mag. Daarna nog {left - 1} zonder ronde."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
