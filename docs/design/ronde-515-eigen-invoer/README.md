# Ronde 515: eigen invoer wijzigen op een begonnen telefoon

Issue #515. Op een iPhone of iPad die via "Hier beginnen" begon (stap 6e van #74,
`docs/design/ronde-74-telefoon/`), kun je wat je zelf toevoegde bewerken en verwijderen, tot
je een computer koppelt. Besluiten: de eigenaar 2026-12-17, de PO-agent 2026-12-17
(`huismus-intern/besluiten.md`).

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — Eigen invoer wijzigen op je telefoon" (de link staat in
  `huismus-intern/werkwijze.md`). Alleen bestaande componenten uit `huismus.css`
  (`.state`, `.hint-banner`, `.file-item`, `.kor-note`, `.btn-danger-quiet`, `.dialog`,
  `.toast`); geen nieuwe onderdelen.
- iPhone (390 px), één scherm op iPad (1024 px), één donker, één Engels. Alle data is verzonnen.
- De gestippelde vakken met "Ontwerp:" zijn annotaties, geen onderdeel van de app.

## Stappen

1. **E01** (`E01-uitgave-kor-iphone`, `E01-iphone-donker`, `E01-ipad`): je eigen uitgave opent
   als gewoon formulier, met de KOR: Bonnetjes bovenaan, Opslaan, Uitgave verwijderen. De chip
   "Alleen op dit apparaat" blijft; "Wijzigen doe je op je hoofdapparaat" is weg.
2. **E02** (`E02-uitgave-btw-iphone`): hetzelfde zonder KOR, met btw-tarief en btw per regel.
3. **E03** (`E03-verwijderen-iphone`): de bestaande verwijderdialoog.
4. **E04** (`E04-lijst-iphone`): terug in Uitgaven met "Uitgave verwijderd."
5. **E05** (`E05-klant-iphone`, `E05-English-iphone`): een klant bewerken, met Klant
   verwijderen als niets hem gebruikt. Geen Archiveren.
6. **E06** (`E06-klant-in-gebruik-iphone`): een klant op uren of een concept: geen knop, wel
   "Deze klant staat op uren of een concept. Verwijder die eerst."
7. **E07** (`E07-uren-iphone`) en **E08** (`E08-rit-iphone`): uren en een rit bewerken, met
   Opslaan, Annuleren en Verwijderen, zoals thuis.

Na het koppelen met je computer is alles weer alleen lezen, zoals op elke meekijker.

## Keuring

Goedgekeurd door de PO-agent op 2026-12-17, met twee teksten zoals op E05: de dialoog heet
"Deze klant verwijderen?" (zoals die van uitgave, uren en rit), en onder Klant verwijderen staat
"Er staan nog geen uren of concepten op."
