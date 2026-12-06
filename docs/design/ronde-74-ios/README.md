# Ronde 74 (iOS): de app voor iPhone en iPad

Issue #74, stap 6c van het plan (`docs/plannen/74-synchroniseren.md`, "Stap 6"): de app
voor iPhone en iPad is altijd een meekijker. Wat daar anders is dan op een andere
meekijker, volgens het besluit van de PO-agent over stap 6 (2026-12-03, punten C en D):
vier schermen. De rest is de meekijker die er al is (`ronde-74-onderweg/`,
`ronde-74-ipad/`).

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het
  canvas "Huismus — De app voor iPhone en iPad" (de link staat in
  `huismus-intern/werkwijze.md`). Alleen bestaande componenten uit `huismus.css`
  (`.empty`, `.file-item`, `.hint-banner`, `.settings-section`, `.kpi-hero`); geen
  nieuwe onderdelen.
- Telefoon 390 px en iPad 1024 px (de app draait alleen daar); licht, donker (K00,
  K01, K07 iPad, K10) en Engels (K00, K07, K10). Alle data is verzonnen.
- De gestippelde vakken met "Ontwerp:" zijn annotaties, geen onderdeel van de app.
- Keuring door de product-owner-agent: zie hieronder.

## Stappen

1. **K00-Eerste-start-telefoon**, **K00-ipad**, **K00-telefoon-donker**,
   **K00-English-ipad**: de eerste start in de app. Alleen "Koppelen met je
   hoofdapparaat"; geen Stap voor stap, Importeren, Back-up terugzetten of Probeer met
   nepdata, en geen menu. Onder de lijn: "Nog geen Huismus op een computer? …" met
   "Zo begin je →" (de hulp op de site, in Safari). Daar komt later, in stap 6e,
   "Nog niet" als tweede weg.
2. **K01-telefoon**, **K01-ipad**, **K01-telefoon-donker**: koppelen, alleen Dropbox
   en WebDAV; geen Map en geen veld voor een pad. Dropbox opent zijn toestemming in
   Safari (de bestaande stap met de code). Daarna K02 tot K04 zoals op elke meekijker.
3. **K07-telefoon**, **K07-ipad-donker**, **K07-English-telefoon**: je hoofdapparaat
   heeft een nieuwere Huismus. "Je hoofdapparaat heeft een nieuwere Huismus. Werk de
   app bij in de App Store. Tot dan zie je de stand van …", zonder link naar Updates.
4. **K10-telefoon**, **K10-ipad**, **K10-English-telefoon-donker**: Instellingen in de
   app, zonder Updates en Wachtwoord, met onderaan één grijze regel met de versie:
   "Huismus 0.2.9 voor iPhone en iPad. Bijwerken gaat via de App Store."

## Keuring

- 2026-12-06, product-owner-agent: **goedgekeurd met eisen** (`huismus-intern/besluiten.md`,
  "#74 stap 6c"). K00: "Daarna koppel je deze app op je computer, bij Instellingen ›
  Apparaten." K01: in donker het lege rondje als het bestaande radio-onderdeel. K07: de
  bestaande balk in de oranje stand (`is-warn`), zonder extra "Stand van …" en zonder
  Bijwerken. K10: de regel met de versie boven de onderbalk te lezen, ook op 375 px.
