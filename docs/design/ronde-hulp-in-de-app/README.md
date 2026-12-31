# Ronde "Hulp in de app": zoeken en alle onderwerpen in beeld

De hulp in de app net zo makkelijk te doorzoeken als op de site
(`docs/design/ronde-hulp-op-de-site/`), met dezelfde teksten en hetzelfde zoeken.

- Gemaakt in Claude Design, op het Design System van Huismus en de echte schermen van de app,
  vóór het bouwen: de rijen "App" op het canvas "Huismus — documentatie op de site" (de link
  staat in `huismus-intern/werkwijze.md`).
- Stand: goedgekeurd door de eigenaar op 2026-12-31, met één wijziging: de knop bij "Niets
  gevonden" rustiger.

De stappen:

1. `Hulp`: je opent Hulp, zoekt of kiest een onderwerp.
2. `Zoeken` en `Geen`: je typt en ziet meteen de resultaten, of een weg naar Feedback geven.
3. `Onderwerp` en `OnderwerpZoeken`: rechts "Op deze pagina" en het zoekveld; de resultaten
   klappen naar links open, over de tekst.
4. `Telefoon`, `TelefoonZoeken`, `TelefoonGeen`, `TelefoonOnderwerp`: hetzelfde op een telefoon.

Bij het bouwen:

- De kaarten met samenvatting maken plaats voor de lijst per groep.
- Naast een onderwerp staat geen lijst van alle onderwerpen: links staat het menu van de app al.
- Eén zoekcode en één woordenlijst voor app en site (`huismus/core/help_search.py`, `help.js`).
  Zoeken werkt zonder internet, ook op een meekijker. Zonder JavaScript is er geen zoekveld.
- Bij "Niets gevonden" is de knop naar Feedback geven een gewone knop, geen primaire (eigenaar,
  2026-12-31); op de site krijgt Stel een vraag daar dezelfde.
- Overstappen loopt per kolom door (Moneybird direct onder "stap voor stap"), ook op de site.
- Gelijk in Docker, de Mac-app en de Windows-app.
