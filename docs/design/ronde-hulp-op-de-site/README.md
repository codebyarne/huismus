# Ronde "Hulp op de site": een documentatiesectie

Alle hulppagina's op de site, snel te vinden: een zoekveld, alle onderwerpen in één overzicht
en bij elk onderwerp een vaste zijlijst.

- Gemaakt in Claude Design, op het Design System van Huismus en de CSS van de site, vóór het
  bouwen: het canvas "Huismus — documentatie op de site" (de link staat in
  `huismus-intern/werkwijze.md`).
- Stand: ligt sinds 2026-12-31 bij de eigenaar. Nog niet gekeurd, dus nog niet bouwen.

De stappen:

1. `Main`: je opent Hulp, zoekt of kiest een onderwerp.
2. `Zoeken`: je typt, en de resultaten staan er meteen, tot op het kopje.
3. `Onderwerp`: links alle onderwerpen, rechts wat er op deze pagina staat.
4. `TelefoonStart`, `TelefoonZoeken`, `TelefoonOnderwerp`: hetzelfde op een telefoon.
5. `TelefoonGeen`: niets gevonden, met de weg naar Stel een vraag.

Bij het bouwen:

- Zoeken gebeurt in de browser, met een klein script op de site; er gaat niets naar buiten. Zonder
  JavaScript is er geen zoekveld en staat het hele overzicht er gewoon.
- Zoeken vindt ook gewone woorden (laptop, bon, herinnering), niet alleen de termen van Huismus.
- De zeven groepen gelden ook voor Hulp in de app (`huismus/core/help.py`, `GROUPS`).
- Hulp in het bovenmenu wijkt af van het besluit van 2026-12-30 (vier pagina's en Download) en
  gebeurt alleen als de eigenaar daar ja op zegt.
