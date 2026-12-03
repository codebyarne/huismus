# Ronde 74 (iPad): een meekijker zonder pdf

Issue #74, stap 6b van het plan (`docs/plannen/74-synchroniseren.md`, "Stap 6"): de
app voor iPhone en iPad kan geen pdf, e-factuur of Word-bestand maken. Het
hoofdapparaat maakt de pdf uit de snapshot en mailt op verzoek. Dit zijn de standen die
je op de iPhone en iPad ziet (besluiten PO-agent 2026-12-01, terugvalpad met zeven
standen, en 2026-12-03, plan stap 6, punten A en B).

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het
  canvas "Huismus — Een meekijker zonder pdf" (de link staat in
  `huismus-intern/werkwijze.md`). Alleen bestaande componenten uit `huismus.css`:
  `.hint-banner`, `.toast`, `.flash-error`, `.dialog`, `.timeline`, `.file-item`,
  `.state`; geen nieuwe onderdelen.
- Telefoon 390 px en iPad 1024 px (de app draait alleen daar); licht, één donker
  (P05), één Engels (P11). Alle data is verzonnen.
- De gestippelde vakken met "Ontwerp:" zijn annotaties, geen onderdeel van de app.
- Keuring door de product-owner-agent: zie hieronder.

## Stappen

1. **P01-Uitgeven-telefoon** (stand 1): de bestaande bevestiging, met de regel "De pdf
   maakt je hoofdapparaat, Huismus thuis. Mailen kan daarna."
2. **P02-Uitgegeven-telefoon** (stand 2): uitgegeven, nog niet in de cloud. Geen knop
   Pdf; op die plek "De pdf maakt je hoofdapparaat, Huismus thuis." Mailen staat er.
3. **P03-Mailen-ipad**: het bestaande mailformulier, met erboven "Je hoofdapparaat,
   Huismus thuis, maakt de pdf en verstuurt deze mail."
4. **P04-Opdracht-telefoon** (stand 3): "Je hoofdapparaat mailt hem zodra hij de pdf
   heeft gemaakt." Geen knop Mailen zolang de opdracht klaarstaat.
5. **P05-Gemaild-telefoon-donker** (stand 4): de pdf en de mail zijn er; knop Pdf, en
   "Gemaild naar …" in de tijdlijn.
6. **P06-Pdf-er-ipad** (stand 5): pdf er, niet gemaild: Pdf en Mailen. Met KOR. Bij
   Bestanden alleen de pdf, geen e-factuur.
7. **P07-Mislukt-telefoon** en **-ipad** (stand 6): "Mailen is niet gelukt: <reden>.
   Probeer het opnieuw." met "Opnieuw mailen".
8. **P08-Van-thuis-ipad** (punt A): een factuur van thuis waarvan de pdf nog niet in
   de kopie staat: dezelfde zin als stand 2, Mailen als opdracht.
9. **P09-Voorbeeld-telefoon**: het voorbeeld van een concept als pagina, met "Zo ziet
   hij er ongeveer uit. De pdf maakt je hoofdapparaat, Huismus thuis."
10. **P10-Rapport-ipad** (punt B): wat de app niet kan, is geen knop (hier: geen "Pdf
    downloaden" bij een rapport).
11. **P11-English-ipad**: stand 6 in het Engels, met de andere Engelse zinnen.

Stand 7 (hoofdapparaat is een Mac- of Windows-app die dicht is) heeft geen eigen
scherm: stand 3 blijft staan. Op het hoofdapparaat verandert niets wat je ziet: een
gelukte mail staat in de tijdlijn, een mislukte zoals elke mislukte mail.

## Keuring

**Goedgekeurd met eisen** door de product-owner-agent op 2026-12-03
(`huismus-intern/besluiten.md`). P01, P07 en P11 zijn daarna op het canvas aangepast
(eis 2 en 3); de schermafbeeldingen hier zijn van na die aanpassing. Eisen voor het bouwen:

1. "Huismus thuis" is overal de naam van het hoofdapparaat (`main_device_name`), nooit
   een vaste tekst.
2. P01: "Nummer uit de reeks van dit apparaat (B)".
3. P07 en P11: vet "Mailen is niet gelukt op je hoofdapparaat, %(name)s." / "Emailing
   didn't work on your main device, %(name)s.", daaronder de bestaande zin van de
   mislukte mail, dan "Opnieuw mailen" / "Email again".
4. P03 en P06: gebouwd zoals de bestaande schermen (`mail.html`, K09/P08); het canvas
   laat alleen zien wat er anders is.
5. Documenten van onderweg en met een mailopdracht krijgen hun pdf in dezelfde ronde,
   vóór en buiten de 25 per ronde; daarna nieuwste eerst.
6. De pdf's in `devices-pdf/`: versleuteld in de kopie zoals bonnetjes, niet in de
   back-up; geen meekijker zonder pdf meer: geen nieuwe, de map mag weg.
7. Met de instelling uit kan de installatie nooit hoofdapparaat worden (getest).
8. `verify-e2e` ook op 360 px en P07 donker.
9. De gebouwde flow gaat vóór `main` naar de eigenaar.
