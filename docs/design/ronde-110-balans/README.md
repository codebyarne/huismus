# Ronde 110: balans en jaarrekening

Issue #110, deel 1. Een tab Balans in Rapporten, met 1 januari en 31 december naast elkaar, en een
jaarrekening als pdf (balans en winst-en-verliesrekening).

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — balans en jaarrekening (#110)" (de link staat in `huismus-intern/werkwijze.md`).
- Nog niet gekeurd: dit is een nieuwe flow, dus de eigenaar keurt hem voor het bouwen.
- De schermafbeeldingen zijn de artboards, in de volgorde van de taak:
  1. `Bank`: een betaling van btw aan de Belastingdienst krijgt een plek met de knop Btw, naast
     Privé. Zonder die knop loopt "Btw te betalen" op de balans elk jaar verder op.
  2. `Begin` en `Beginbalans`: de eerste keer vul je in wat je bedrijf had en schuldig was op de dag
     dat je balans begint. Huismus vult in wat het al weet en rekent het ondernemingsvermogen uit.
  3. `Main`: de balans van een gewoon jaar, met btw, een investering, twee bankrekeningen en privé.
  4. `Kor`: de balans met de KOR, zonder bankafschriften.
  5. `Verwerken`: er staan nog bankregels open.
  6. `Eerder`: een jaar vóór de beginbalans.
  7. `Pdf` en `PdfWinst`: de jaarrekening als pdf.
- De beginbalans vervangt de rij "Beginbalans, nog in te delen" uit het plan. Zonder beginbalans telt
  het beginsaldo van een afschrift dubbel met betalingen van daarvoor, die op "Bank, zonder afschrift"
  staan. Losse openstaande facturen invoeren bij een overstap blijft bij #126.
- Anders dan in het plan: onder Ondernemingsvermogen heten de rijen "Stand op 1 januari" en "Stand op
  31 december"; de volle naam brak op een telefoon over drie regels, en het kopje zegt hem al.
