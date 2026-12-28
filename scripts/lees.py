#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Zoeken in de grote documenten, zonder ze helemaal te lezen.

SPEC.md is ruim 300 kB en huismus-intern/besluiten.md ruim 1 MB: helemaal
lezen past niet in een sessie en maakt elke volgende stap trager. Dit script
laat zien welke stukken over je onderwerp gaan, en daarna alleen die.

    scripts/lees.py spec                         alle koppen van SPEC.md
    scripts/lees.py spec briefpapier             stukken met dat woord
    scripts/lees.py besluiten offerte mail       besluiten met beide woorden
    scripts/lees.py besluiten --eigenaar btw     alleen besluiten van de eigenaar
    scripts/lees.py besluiten --toon 12 80       de stukken op regel 12 en 80, heel

Een stuk is een kop (## of ###) met wat eronder staat. Stukken met alle woorden
in de kop staan bovenaan; daarna telt hoe vaak ze voorkomen.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
MAX_REGELS = 40


class Stuk(NamedTuple):
    regel: int
    kop: str
    tekst: str


def intern_map() -> Path:
    """De privé-repo staat naast de hoofdmap, ook vanuit een worktree."""
    git_map = subprocess.run(
        [shutil.which("git") or "git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return Path(git_map).parent.parent / "huismus-intern"


def bestand(naam: str) -> Path:
    if naam == "spec":
        return ROOT / "SPEC.md"
    return intern_map() / {"besluiten": "besluiten.md", "status": "STATUS.md"}[naam]


def stukken(tekst: str) -> list[Stuk]:
    gevonden: list[Stuk] = []
    regels = tekst.splitlines()
    begin = [i for i, regel in enumerate(regels) if re.match(r"#{2,3} ", regel)]
    for start, einde in zip(begin, [*begin[1:], len(regels)], strict=True):
        inhoud = "\n".join(regels[start:einde]).rstrip()
        gevonden.append(Stuk(start + 1, regels[start].lstrip("# "), inhoud))
    return gevonden


def van_de_eigenaar(stuk: Stuk) -> bool:
    """Wie besloot, staat in de regel "Door:"; oude besluiten hebben die niet
    en tellen mee, want van wie ze zijn is dan niet te zien."""
    door = re.search(r"^- \*\*Door:\*\*(.*)$", stuk.tekst, re.M)
    return door is None or not door[1].strip().startswith("PO-agent")


def zoek(alle: list[Stuk], woorden: list[str]) -> list[Stuk]:
    klein = [woord.lower() for woord in woorden]
    raak = [s for s in alle if all(w in s.tekst.lower() for w in klein)]
    if not klein:
        return raak

    def volgorde(stuk: Stuk) -> tuple[bool, int]:
        in_kop = all(w in stuk.kop.lower() for w in klein)
        return (not in_kop, -sum(stuk.tekst.lower().count(w) for w in klein))

    return sorted(raak, key=volgorde)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("document", choices=["spec", "besluiten", "status"])
    parser.add_argument("woorden", nargs="*")
    parser.add_argument("--toon", nargs="+", type=int, metavar="REGEL")
    parser.add_argument("--eigenaar", action="store_true", help="geen besluiten van de PO-agent")
    keuze = parser.parse_args()

    pad = bestand(keuze.document)
    if not pad.exists():
        print(f"{pad} staat er niet (CLAUDE.md, Privé: huismus-intern).", file=sys.stderr)
        return 1
    alle = stukken(pad.read_text(encoding="utf-8"))

    if keuze.toon:
        per_regel = {stuk.regel: stuk for stuk in alle}
        onbekend = [regel for regel in keuze.toon if regel not in per_regel]
        print("\n\n".join(per_regel[r].tekst for r in keuze.toon if r in per_regel))
        if onbekend:
            print(f"Geen kop op regel: {onbekend}. Zoek opnieuw.", file=sys.stderr)
        return 1 if onbekend else 0

    if keuze.eigenaar:
        alle = [stuk for stuk in alle if van_de_eigenaar(stuk)]
    raak = zoek(alle, keuze.woorden)
    # Zonder zoekwoord is het de inhoudsopgave: die is alleen heel iets waard.
    getoond = raak[:MAX_REGELS] if keuze.woorden else raak
    for stuk in getoond:
        print(f"{stuk.regel:>6}  {len(stuk.tekst) / 1000:5.1f} kB  {stuk.kop[:110]}")
    if len(raak) > len(getoond):
        print(f"… en nog {len(raak) - len(getoond)}; zoek met een woord erbij.")
    if not raak:
        print("Niets gevonden. Probeer een ander woord of een deel ervan.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
