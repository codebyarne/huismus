# Ronde 74 (telefoon): beginnen op je telefoon

Issue #74, stap 6e van het plan (`docs/plannen/74-synchroniseren.md`, "Stap 6e: het plan"):
de app voor iPhone en iPad wordt de eerste kennismaking. Je begint in de app zonder
hoofdapparaat; je computer zet je later op en koppel je dan. Besluiten: de eigenaar
2026-12-03 en 2026-12-06 (een concept van de telefoon gaat bij het koppelen naar de computer),
de PO-agent 2026-12-06 (`huismus-intern/besluiten.md`).

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — Beginnen op je telefoon" (de link staat in `huismus-intern/werkwijze.md`).
  Alleen bestaande componenten uit `huismus.css` (`.empty`, `.file-item`, `.hint-banner`,
  `.state`, `.actionbar-why`, `.settings-section`, `.steps`, `.device-letter`); geen nieuwe
  onderdelen.
- De app op iPhone (390 px) en iPad (1024 px); de computer op 1440 en smal. Licht, donker en
  Engels. Alle data is verzonnen.
- De gestippelde vakken met "Ontwerp:" zijn annotaties, geen onderdeel van de app.

## Stappen

In de app:

1. **T01** (`T01-iphone`, `-ipad`, `-iphone-donker`, `-English-iphone`): K00 met onder de lijn
   "Nog geen Huismus op een computer? Begin dan hier. Je computer koppel je later." en
   **Hier beginnen**. Koppelen blijft bovenaan.
2. **T02** (`T02-iphone`, `-fout-iphone`, `-English-iphone`): drie vragen (bedrijfsnaam, de
   btw-vraag van Je werk, wat je naast je facturen bijhoudt) en "Tot je je computer koppelt,
   staat alles alleen op dit apparaat en niet in iCloud." Pas Beginnen maakt de app
   "begonnen".
3. **T03** (`T03-iphone`, `-ipad`, `-iphone-donker`): het overzicht met de balk "Alles staat
   alleen op dit apparaat. Zet Huismus op je computer →"; wat je toevoegt met "Alleen op dit
   apparaat".
4. **T04** (`T04-factuur-kor-iphone`, `-factuur-btw-iphone`, `-offerte-iphone`): een concept;
   Uitgeven of Verzenden staat uit met "… kan zodra je computer je hoofdapparaat is."
5. **T05** (`T05-iphone`, `-iphone-donker`, `-English-iphone`): Zet Huismus op je computer,
   met **Stuur de link naar je computer** (het deelvenster) en **Koppelen met je computer**.
6. **T09** (`T09-iphone`): Instellingen op een begonnen telefoon: Apparaten "Alleen op dit
   apparaat" en "Je antwoorden".

Op de computer (Docker, Mac, Windows):

7. **T06** (`T06-desktop`, `-smal`, `-desktop-donker`): K00; onder de lijn drie links in plaats van knoppen (opmerking van de eigenaar op het canvas, 2026-12-06), met de nieuwe **Ik ben op mijn
   iPhone of iPad begonnen**.
8. **T07** (`T07-desktop`, `-smal`): Apparaat toevoegen met de uitleg en zonder Map; daarna
   H04 tot H06 zoals nu.
9. **T08** (`T08-wachten-desktop`, `-wachten-smal`, `-English-desktop`, `-laat-desktop`,
   `-ingevuld-desktop`, `-werk-desktop`): "De app is gekoppeld. Je antwoorden komen binnen…",
   na twee minuten "Zonder antwoorden verder", en de welkomstvragen met "Ingevuld met je
   antwoorden uit de app."

## Keuring

- 2026-12-06, product-owner-agent: **goedgekeurd met eisen** (`huismus-intern/besluiten.md`,
  "#74 stap 6e: design"), geen nieuwe ronde: de bestaande foutmeldingen op T02 ("Vul dit in."),
  de bestaande Engelse btw-keuzes, een spatie in de balk op een smal scherm, T05 stap 2 met de
  knopnaam tussen aanhalingstekens, T06 smal zonder knoppen buiten de kaart, T08 zonder de
  dubbele zin en met de stappen uit `STEPS`, T09 "Naast je facturen", en niets achter de
  onderbalk.
