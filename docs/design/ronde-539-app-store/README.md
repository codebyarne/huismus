# Ronde 539: waar je de app voor iPhone en iPad haalt

Issue #539. Huismus op je computer (Docker, Mac-app, Windows-app) zegt waar je de app voor
iPhone en iPad haalt, op de plekken waar je hem nodig hebt. Er komt geen banner.

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — App Store-link op je computer (#539)". De link staat in
  `huismus-intern/werkwijze.md`.
- De schermen zijn de echte pagina's van de app, met het nieuwe blok erin. De badge is de
  officiële van Apple (`huismus/core/static/core/app-store/`), zolang er geen Nederlandse is de Engelse.
  De QR-code en de link zijn fictief.
- Gekeurd door de PO-agent op 2026-12-18 (`huismus-intern/besluiten.md`), met eisen voor de bouw: de QR-code alleen op een breed scherm met een muis (CSS), een zichtbare focusrand op de badge en de tekstlink, `target="_blank"` met `rel="noopener"`, en de browsertest op 360 px.

## Artboards

1. **A01** (`A01-leeg-desktop.png`): Apparaten zonder gekoppeld apparaat. Onder Apparaat
   toevoegen en "Zo werkt het", na een lijn: QR-code naar de App Store, "Huismus voor iPhone
   en iPad", "Scan met de camera van je iPhone of iPad." en Apples badge.
2. **A02** (`A02-donker.png`): hetzelfde in donker. De QR-code blijft donker op wit.
3. **A03** (`A03-telefoon.png`): op een telefoon (390 px): alleen de kop en de badge.
   Dezelfde stand op een iPad of ander aanraakscherm.
4. **A04** (`A04-toevoegen.png`): Apparaat toevoegen, stap 1: onder de kaart "Nog geen app
   op je iPhone of iPad? Huismus in de App Store →".
5. **A05** (`A05-zonder-map.png`): stap 1 na "Ik ben op mijn iPhone of iPad begonnen": geen
   regel, want je hebt de app al.
6. **A06** (`A06-English.png`): A01 in het Engels.
7. **A07** (`A07-zonder-link.png`): zolang de App Store-link leeg is: Apparaten zoals nu.

Niet op het scherm met de koppelcode (stap 3): daar staat al een QR-code.

## Aanvulling: de melding op het Overzicht (2026-12-19)

Op verzoek van de eigenaar: een melding op het Overzicht die je wegklikt, ook in Docker. Hij
vervangt voor het Overzicht het eerdere "geen banner". Plan gekeurd door de PO-agent op
2026-12-19, design gekeurd dezelfde dag (`huismus-intern/besluiten.md`). De artboards staan op
hetzelfde canvas, in de tweede rij. Ze tonen de nepdata; in het echt verschijnt de melding
daar niet (niet met nepdata, niet met een gekoppeld apparaat).

8. **B01** (`B01-overzicht.png`): het Overzicht met "Huismus is er ook voor iPhone en iPad.",
   "Bekijken →" (naar Instellingen › Apparaten) en een kruisje.
9. **B02** (`B02-donker.png`): hetzelfde in donker.
10. **B03** (`B03-telefoon.png`): op een telefoon (390 px). De link loopt mee op de tweede regel.
11. **B04** (`B04-na-update.png`): na een update, onder "Huismus is bijgewerkt".
12. **B05** (`B05-English.png`): in het Engels.
13. **B06** (`B06-weggeklikt.png`): weggeklikt of gekoppeld: het Overzicht zoals nu.
