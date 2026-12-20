# Ronde 550: projecten op facturen en offertes (M53 deel 2)

Issue #550: een factuur-, offerte- en creditnotaregel krijgt een project, zoals een uitgaveregel
sinds #234, en het jaaroverzicht toont per project omzet, kosten en winst.

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — projecten op facturen (#550)" (de link staat in `huismus-intern/werkwijze.md`).
- Gekeurd door de product-owner-agent op 2026-12-20, met eisen (`huismus-intern/besluiten.md`):
  bedragen via het gewone geldformaat, voorbeelden met de KOR onder de grens, de link op het
  kostenbedrag met een toegankelijke naam, de bestaande dialoog van #234, de regelknoppen
  blijven, en een browsertest op 360 px.
- De schermafbeeldingen zijn de artboards, in de volgorde van de taak:
  - `Main` (desktop): factuur bewerken, Project op een tweede rij onder de omschrijving; een
    regel met een project, een met Geen project en een met een gearchiveerd project.
  - `Telefoon` (360 px): dezelfde factuur, Project als laatste rij van de regel.
  - `Offerte` (desktop): offerte bewerken met het veld.
  - `Jaar` (desktop): jaaroverzicht met btw, blok Per project (Omzet, Kosten zonder btw, Winst).
  - `JaarKor` (desktop): met de KOR, kolom Kosten.
  - `JaarTelefoon` (360 px): de tabel scrolt in zijn eigen vak.
  - `JaarDonker` (desktop, donker): als `Jaar`.
  - `Projecten` (desktop): de nieuwe uitleg en de weigering "Dit project is in gebruik".
  - `Engels` (desktop): de factuurregel en By project in het Engels.
