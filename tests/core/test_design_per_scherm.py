# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""No new screen without a design, or the pattern it is built on (owner, 2026-12-28).

docs/design/schermen.toml names every URL of the app: a screen with the
folder of its design from Claude Design (approved before the build), a
screen built on a pattern that is already there, with that pattern, or no
screen at all (an action, a download) with the reason. A URL that is in
none fails here, so a new page can't reach main before someone asked
whether it needs a design (/mijlpaal, step 2).
"""

import tomllib
from pathlib import Path

from django.urls import URLPattern, URLResolver, get_resolver

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "design"
REGISTER = DESIGN / "schermen.toml"

# The URLs from before the rule. This number only goes down: an existing screen
# that gets a new design moves to [schermen]. Raising it to make a new screen
# pass skips the design, which is exactly what this test is for.
BESTAAND_MAX = 139

IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def _routes(resolver: URLResolver, namespace: str = "", prefix: str = ""):
    for pattern in resolver.url_patterns:
        if isinstance(pattern, URLResolver):
            inner = f"{namespace}{pattern.namespace}:" if pattern.namespace else namespace
            yield from _routes(pattern, inner, prefix + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            # A URL without a name is known by its path, so it can't slip through.
            yield f"{namespace}{pattern.name}" if pattern.name else f"/{prefix}{pattern.pattern}"


def _app_routes():
    # Django's own admin is not a screen of Huismus.
    return {r for r in _routes(get_resolver()) if not r.startswith(("admin:", "/admin/"))}


def _register():
    data = tomllib.loads(REGISTER.read_text(encoding="utf-8"))
    return data["schermen"], data["opgebouwd"], data["geen_scherm"], data["bestaand"]["adressen"]


def test_every_url_is_in_the_register():
    screens, built, no_screen, existing = _register()
    known = set(screens) | set(built) | set(no_screen) | set(existing)
    missing = sorted(_app_routes() - known)
    assert not missing, (
        f"Nieuw adres dat niet in docs/design/schermen.toml staat: {missing}. Is het een "
        "pagina, doe dan de toets van CLAUDE.md, Design vóór bouwen: een nieuwe flow of een "
        "nieuw onderdeel krijgt eerst een design en komt onder [schermen] met de map; een "
        "pagina op een bestaand patroon komt onder [opgebouwd], met dat patroon. "
        "Is het een actie of download zonder eigen pagina: onder [geen_scherm], met de reden."
    )


def test_no_url_twice_and_none_gone():
    screens, built, no_screen, existing = _register()
    listed = [*screens, *built, *no_screen, *existing]
    doubles = sorted({r for r in listed if listed.count(r) > 1})
    assert not doubles, f"Staat in meer dan één tabel van schermen.toml: {doubles}"
    gone = sorted(set(listed) - _app_routes())
    assert not gone, f"Staat in schermen.toml maar bestaat niet meer: {gone}"


def test_every_screen_has_a_design_from_claude_design():
    screens, _, _, _ = _register()
    for route, folder in screens.items():
        path = DESIGN / folder
        assert path.is_dir(), f"{route}: docs/design/{folder} bestaat niet"
        readme = path / "README.md"
        assert readme.is_file() and "Claude Design" in readme.read_text(encoding="utf-8"), (
            f"{route}: docs/design/{folder}/README.md ontbreekt of noemt het canvas in "
            "Claude Design niet (/mijlpaal, stap 3)"
        )
        images = [f for f in path.rglob("*") if f.suffix.lower() in IMAGES]
        assert images, f"{route}: docs/design/{folder} heeft geen schermafbeeldingen"


def test_every_built_screen_names_its_pattern():
    _, built, _, _ = _register()
    for route, pattern in built.items():
        assert isinstance(pattern, str) and pattern.strip(), f"{route}: geen patroon in [opgebouwd]"


def test_every_no_screen_has_a_reason():
    _, _, no_screen, _ = _register()
    for route, reason in no_screen.items():
        assert isinstance(reason, str) and reason.strip(), f"{route}: geen reden in [geen_scherm]"


def test_existing_list_never_grows():
    _, _, _, existing = _register()
    assert len(existing) <= BESTAAND_MAX, (
        "[bestaand] in docs/design/schermen.toml is gegroeid. Een nieuw scherm gaat onder "
        "[schermen] of [opgebouwd]."
    )
