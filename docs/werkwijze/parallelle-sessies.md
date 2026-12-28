# Parallelle sessies

Er draaien vaak meerdere sessies tegelijk. Zonder afspraken botsen die: half-af
werk van de een maakt de poort van de ander rood, en mijlpaal- of migratienummers
worden twee keer uitgedeeld.

- **Elke sessie werkt in een eigen worktree** (`.claude/worktrees/`, eigen branch
  vanaf de nieuwste `origin/main`). Nooit in de hoofdmap van de repo werken als een
  andere sessie daar bezig is, en nooit op de lokale `main` committen.
- **Eén onderwerp per sessie.** Merk je dat een andere sessie hetzelfde onderwerp of
  hetzelfde scherm (template, view) aanpakt, stop dan en stem af: stuur die sessie
  een bericht of vraag het de eigenaar. Twee sessies op hetzelfde scherm werken na elkaar,
  niet tegelijk.
- **Gedeelde nummers pas vlak voor gebruik.** Een mijlpaalnummer in `SPEC.md` of een
  migratienummer kies je pas na `git fetch origin` en met de nieuwste `origin/main`
  erbij. Rebase vlak voor de PR nog een keer; botst een migratienummer, hernummer dan
  die van jou (nog niet uitgerold), nooit een die al op `main` staat.
- **Klein en snel terug naar `main`.** Een PR die groen is wordt dezelfde dag
  gemerged (zie `CLAUDE.md`, "Mergen"; een grote wijziging met UI wacht op de eigenaar), zodat de volgende sessie vanaf de nieuwste stand
  begint. Werk dat dagen naast `main` blijft liggen, wordt later een grote rebase.
- **Vertaalbestanden** (`locale/*/django.po`) botsen bijna altijd bij een rebase.
  Neem dan de versie van `main`, draai `makemessages` opnieuw en vul je eigen
  vertalingen weer in; voeg niet beide kanten blind samen.
