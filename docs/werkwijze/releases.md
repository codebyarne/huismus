# Releases

Een merge naar `main` rolt niets uit. Gebruikers krijgen een nieuwe versie pas bij
een release: een tag `vX.Y.Z` bouwt in `.github/workflows/release.yml` de
desktop-apps (die werken zichzelf bij) en het Docker-image
`ghcr.io/codebyarne/huismus` (Docker-gebruikers werken zelf bij, en Huismus zegt het
als er een nieuwe versie is). Hoe: `docs/desktop.md`, "Een release maken".

De Raspberry Pi van de eigenaar is een gewone Docker-installatie (besluit
2026-11-04): Compose met `:latest`, en de eigenaar werkt met de hand bij volgens
`docs/hulp/docker.nl.md`. Huismus zelf is nooit vanaf internet bereikbaar.
Adres van de Pi: `huismus-intern/werkwijze.md`.

Eerder proberen dan een release kan met de voorproef (besluit eigenaar
2026-11-20): bij elke merge naar `main` bouwt CI het image terwijl de tests lopen
(`voorproef-bouwen` in `ci.yml`), nog zonder naam. Pas als alles groen is, maakt de job
`voorproef` er `ghcr.io/codebyarne/huismus:main` van. Dat is
geen release: `:latest` en de versietags blijven van `release.yml`. De
eigenaar draait de voorproef op de echte administratie en gaat bij een
release door naar die versie; ernaast draaien, op een kopie, kan ook
(`docs/hulp/docker.nl.md`, "Een voorproef draaien").

We streven naar **een release ongeveer elke twee weken**, zonder vaste dag en
zonder harde frequentie (besluit eigenaar 2026-11-12; verving "elke woensdag"):
Claude maakt dan zelf een release van wat er sinds de vorige release op `main` kwam
(het laatste cijfer omhoog, 0.2.x; 0.2.0 was een grote stap, besluit eigenaar 2026-11-30) en meldt welke versie klaarstaat en wat erin zit, in gewone taal.
Eerst: `verify-e2e` op die `main`, de WebKit- en Firefox-jobs op `main` groen, en
`review-veiligheid` over alles sinds de vorige release: een bevinding met ernst
hoog of middel houdt de release tegen tot hij opgelost is, een lage wordt een
issue. Elke vijf releases ook eerst een ronde desloppify
(`docs/desloppify.md`); `python3 scripts/desloppify_ronde.py` zegt of het zover is. De release zelf stopt ook: de job `security` in `release.yml` (bekende
kwetsbaarheden in de pakketten van `uv.lock`, en Django's `check --deploy`)
moet groen zijn voordat er een image of app online komt. Die job weigert ook
de zesde release zonder ronde desloppify.
De release-PR (versie in `pyproject.toml`) zet bovenaan `docs/hulp/nieuw.nl.md` en
`nieuw.en.md` wat de gebruiker er nu mee kan, volgens `docs/schrijfwijzer.md`:
wat je ziet of doet, niet hoe het gebouwd is; interne wijzigingen (tests, CI) laat
je weg. Die pagina staat onder Hulp in elke installatie. Dezelfde PR werkt het
functieoverzicht van de site bij (`huismus/website/features.py`): wat af is,
gaat van `COMING` naar `FEATURES`, en de vergelijking (`huismus/website/compare.py`)
krijgt een nieuwe datum als je hem opnieuw nakijkt.
Kwam er sinds de vorige release alleen documentatie bij, dan is er geen release.

Een release is een eigen, verse sessie; hij hoort niet bij een mijlpaal. Ook de
iOS-workflow op `main` moet groen zijn. Na het taggen wacht je tot de workflow
Release groen is en de release op GitHub staat. Mislukt hij: oplossen en een nieuwe
patch, niet de tag verplaatsen. Meld de eigenaar daarna welke versie klaarstaat, wat
er nieuw is, en hoe de Pi bijwerkt (`docker compose pull && docker compose up -d`).

Tussendoor alleen een release voor een bug die facturen, nummers of gegevens
raakt, of die de app onbruikbaar maakt; meld waarom die niet tot de volgende release kon
wachten.

Omdat werk een paar weken op `main` kan liggen voordat iemand het krijgt, moet `main`
altijd uit te brengen zijn: merge alleen wat af is. Een groot stuk knip je in
delen die elk los werken; een scherm dat nog niet af is, krijgt pas een link in
het menu als het af is. Geen feature flags: één gebruiker per installatie, en
elke schakelaar verdubbelt wat er getest moet worden. Wat wel mag (besluit eigenaar
2026-11-21): dat de gebruiker zelf een heel onderdeel uit het menu haalt
(`SPEC.md` principe 7). Dat is een instelling van de gebruiker, geen schakelaar per functie.

Werk als agent altijd op een eigen branch en lever via een pull request. Push nooit
rechtstreeks naar `main` (`.claude/settings.json` weigert het ook).
