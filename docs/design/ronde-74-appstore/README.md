# Ronde 74 (App Store): de app op de site

Issue #74, stap 6d-3 (`docs/plannen/74-synchroniseren.md`): wie op een iPhone of iPad op
mijnhuismus.nl komt, ziet als eerste de App Store; op een computer blijft de download voor
de computer eerst. Gekeurd door de PO-agent op 2026-12-09 (`huismus-intern/besluiten.md`),
met eisen; de link in de voet kwam van de eigenaar zelf.

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — App Store-knop op de site" (de link staat in `huismus-intern/werkwijze.md`).
- De foto in de kop is een vlak met "Foto: werkplaats": die bestaat al op de site. De badge
  op het canvas is nagetekend; de site gebruikt de officiële van Apple
  (`huismus/core/static/core/app-store/`).

## Artboards

1. **S01** (`S01-iphone.png`): de kop op een iPhone. De badge eerst, dan "Voor iPhone en
   iPad. Begin hier, je computer koppel je later.", de film, en Mac en Windows rustig.
2. **S02** (`S02-ipad.png`): dezelfde volgorde op een iPad, naast de foto.
3. **S03** (`S03-computer.png`): op een computer zoals nu, met de regel "Ook voor iPhone en
   iPad: Huismus in de App Store →". Android krijgt dit ook.
4. **S04** (`S04-iphone-slot.png`): de band onderaan op een iPhone.
5. **S05** (`S05-zonder-link.png`): zolang er geen App Store-link is: de site zoals hij was.
6. **S06** (`S06-voet-computer.png`): de voet, met "App voor iPhone en iPad" na Installeren.

Eisen bij de keuring: de officiële badge per taal, minstens 40 px hoog, met alt-tekst en
een zichtbare focusrand; één zin op iPhone en iPad; op Installeren de badge als derde route
(op iPhone en iPad eerst); de downloadpagina's niet; geen "↗" in de voet; beide standen
getest, ook in WebKit (Safari op de Mac krijgt de computervariant).
