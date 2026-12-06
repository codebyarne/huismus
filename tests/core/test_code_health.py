# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the code health pass of 2026-12 (docs/desloppify.md, PR #461) put right,
kept right by the gate instead of by the next pass.

Each check has a list of places that still break it. A list only shrinks: a
place that no longer breaks the rule must come off it, and a new one never
goes on (the same as mypy's list in pyproject.toml)."""

import ast
from pathlib import Path

from django.conf import settings

ROOT = Path(settings.BASE_DIR)

# --- core is the base, not the app around the apps ---------------------------

# What huismus/core may import of Huismus: itself, the business details every
# document carries, and the project settings (config.secret_key). The apps sit on
# core, so core importing one of them makes a circle.
CORE_MAY_IMPORT = {"core", "business", "config"}

# Core modules that still import an app, with the apps. Came in with the
# devices series (#74) after the pass; move the code to devices, then take
# the line out.
CORE_IMPORTS_STILL_ALLOWED = {
    "huismus/core/backup_views.py": {"devices"},
    "huismus/core/cloud_backups.py": {"devices"},
    "huismus/core/cloud_views.py": {"devices"},
}


def _huismus_packages_imported(path: Path) -> set[str]:
    """The Huismus packages a module imports, at the top or inside a function."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module]
        elif isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        else:
            continue
        for name in names:
            parts = name.split(".")
            if parts[0] == "huismus" and len(parts) > 1:
                found.add(parts[1])
    return found


def _core_imports() -> dict[str, set[str]]:
    result = {}
    for path in sorted((ROOT / "huismus" / "core").rglob("*.py")):
        apps = _huismus_packages_imported(path) - CORE_MAY_IMPORT
        if apps:
            result[path.relative_to(ROOT).as_posix()] = apps
    return result


def test_core_imports_no_app():
    new = {
        module: apps - CORE_IMPORTS_STILL_ALLOWED.get(module, set())
        for module, apps in _core_imports().items()
    }
    new = {module: apps for module, apps in new.items() if apps}
    assert not new, (
        f"huismus/core importeert een app: {new}. Zet de code in die app, of geef "
        "core een haak die de app invult (zoals core.background)."
    )


def test_core_import_list_only_shrinks():
    actual = _core_imports()
    stale = {
        module: apps - actual.get(module, set())
        for module, apps in CORE_IMPORTS_STILL_ALLOWED.items()
    }
    stale = {module: apps for module, apps in stale.items() if apps}
    assert not stale, f"Dit importeert core niet meer; haal het van de lijst: {stale}"


# --- no module grows past what one person reads ------------------------------

MAX_LINES = 800

# Modules that were longer when the check came in. Split one, take its line out.
LONGER_STILL_ALLOWED = {
    "huismus/core/cloud_backups.py",
    "huismus/demo/history.py",
    "huismus/documents/views.py",
}


def _line_counts() -> dict[str, int]:
    counts = {}
    for folder in ("huismus", "desktop"):
        for path in (ROOT / folder).rglob("*.py"):
            if "migrations" in path.parts:
                continue
            with path.open(encoding="utf-8") as file:
                counts[path.relative_to(ROOT).as_posix()] = sum(1 for _ in file)
    return counts


def test_no_module_longer_than_the_limit():
    too_long = {
        name: lines
        for name, lines in _line_counts().items()
        if lines > MAX_LINES and name not in LONGER_STILL_ALLOWED
    }
    assert not too_long, (
        f"Langer dan {MAX_LINES} regels: {too_long}. Splits per onderwerp, "
        "zoals assistants/tools/ (docs/desloppify.md)."
    )


def test_long_module_list_only_shrinks():
    counts = _line_counts()
    stale = sorted(name for name in LONGER_STILL_ALLOWED if counts.get(name, 0) <= MAX_LINES)
    assert not stale, f"Niet meer te lang of weg; haal van de lijst: {stale}"
