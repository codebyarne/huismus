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
