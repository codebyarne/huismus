# Code gezond houden: desloppify

[desloppify](https://github.com/peteromallet/desloppify) kijkt naar de hele
code tegelijk: dubbele code, te grote bestanden, onduidelijke namen,
fouten die stil verdwijnen, verkeerde verdeling over apps. Dat zie je niet bij
één wijziging, en de reviewers kijken alleen naar één wijziging.

De eerste ronde was PR #461 (2026-12). Daarna geldt:

1. **Wat meetbaar is, staat in de poort.** Een ronde hoeft niet nog eens te
   vinden wat een test of ruff al tegenhoudt.
2. **Wat oordeel vraagt, staat bij `review-uitlegbaarheid`.** Die kijkt bij
   elke wijziging.
3. **Elke vijf releases een nieuwe ronde.** Die vindt wat 1 en 2 nog niet
   kenden. Elke ronde maakt 1 en 2 langer, zodat de volgende ronde korter is.

## Wat de poort al tegenhoudt

| Les uit een ronde | Waar |
|---|---|
| `huismus/core` is de basis en importeert geen app (behalve `business`) | `tests/core/test_code_health.py` |
| Geen module langer dan 800 regels | `tests/core/test_code_health.py` |
| Elke pagina vraagt een login, behalve een lijst met reden | `tests/core/test_every_route_needs_a_login.py` |
| Typen kloppen | mypy in `scripts/verify.sh` |
| Geen `except Exception` die de fout verbergt | ruff `BLE` |
| Geen `except: pass` | ruff `S110` |
| Geen `assert` als controle in de app (een geoptimaliseerde build haalt hem weg) | ruff `S101`, niet in `tests/` |
| Geen programma op alleen zijn naam starten (dan draait wat als eerste op PATH staat) | ruff `S607`, niet in `tests/` |

Bij de twee tests in `test_code_health.py` hoort een lijst plekken die de regel
nog breken. Die lijst wordt alleen korter: los je een plek op, haal hem eraf.
Een nieuwe plek komt er nooit op.

## Wanneer

Elke vijf releases. `docs/desloppify.toml` zegt na welke release de vorige
ronde kwam. `scripts/desloppify_ronde.py` telt de releases die sindsdien uitkwamen.
Zijn het er vijf, dan stopt de job `security` in `release.yml` de zesde release,
met de reden erbij. Draai hetzelfde script vóór je een release-PR maakt, zodat het
niet pas bij de tag blijkt:

```
python3 scripts/desloppify_ronde.py
```

Een ronde mag eerder, bijvoorbeeld na een groot stuk werk. De teller begint
dan opnieuw.

## Een ronde

Op een eigen branch, als één onderwerp, zoals elke mijlpaal:

```
pip install --upgrade "desloppify[full]"
desloppify update-skill claude
desloppify exclude <map>        # wat geen broncode is: data/, .venv/, docs/site/
desloppify scan --path .
desloppify review --prepare     # het oordeel; volg de skill: subagents per groep
desloppify next                 # één bevinding: oplossen of beantwoorden, dan weer next
```

`.desloppify/` en `scorecard.png` blijven buiten git (`.gitignore`).

- Elke bevinding wordt opgelost of beantwoord, in kleine commits, één onderwerp
  per commit. Raakt een fix import, nummering of uitgeven: `review-invarianten`.
- Is een bevinding meetbaar, voeg dan een test of ruff-regel toe en zet hem in
  de tabel hierboven. Vraagt hij oordeel, voeg dan een regel toe aan
  `.claude/agents/review-uitlegbaarheid.md`.
- Zet in de PR `docs/desloppify.toml` op de laatste release op dat moment.
  De ronde gaat met de volgende release mee.
- Is een bevinding te groot voor de ronde, maak er dan een issue van en noem het in de PR.
