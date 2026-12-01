# Ronde 74: je administratie onderweg

Issue #74, stap 3, 4 en 5 van het plan (`docs/plannen/74-synchroniseren.md`): de letter
in nummers, het hoofdapparaat met de pagina Apparaten, de meekijker, en onderweg
toevoegen.

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het
  canvas "Huismus — Je administratie onderweg" (de link staat in
  `huismus-intern/werkwijze.md`). Het canvas gebruikt de echte `huismus.css` uit het
  Design System; wat daar niet in staat, staat apart op de artboard
  "Nieuwe-onderdelen" (letter-tegel, koppelcode met QR-code, de iconen `devices` en
  `wifi-off`, en de plek van de stand onder een lijstregel).
- Keuring door de product-owner-agent (`huismus-intern/besluiten.md`):
  - **Stap 3 goedgekeurd op 2026-12-01** (S3-Facturen, S3-Nummering). Bouwen wacht nog
    op de uitkomst van de proef in het plan.
  - **Stap 4 en 5 goedgekeurd op 2026-12-01**, na één ronde aanpassingen, met vijf
    eisen erbij (hieronder, 8 tot en met 12).
- Telefoon 390 px, desktop 1440 px, iPad 1024 px voor de meekijker; licht en donker voor
  de belangrijkste standen; één Engelse (H07-Devices-English). Alle data is verzonnen.
- De schermafbeeldingen zijn de artboards. De gestippelde vakken met "Ontwerp:" zijn
  annotaties, geen onderdeel van de app.

## Eisen voor het bouwen (PO-agent, 2026-12-01)

1. Bestaande schermen, formulieren en dialogen hergebruiken (uitgave, factuur-editor,
   bevestiging bij uitgeven met de bestaande teksten, ook "met btw" alleen zonder KOR).
   Alle formulieren werken zonder JS.
2. Met en zonder KOR door elk scherm met bedragen (O01, O02, O06, K09): zonder KOR btw
   verplicht en per regel, met KOR geen btw-veld; tests zoals in het plan, aanpassing (d).
3. Het bewijsstuk blijft vast: een uitgave van onderweg met zijn bonnetje, een factuur van
   onderweg met de pdf zoals de klant hem kreeg, ook in het bestand van K08.
4. Elk scherm in `docs/design/schermen.toml` naar deze map; nieuwe pagina's in
   `test_every_page.py`; Engels voor alles.
5. `review-veiligheid` voor stap 4 kijkt ook naar het ontkoppelen van een verloren
   apparaat: dat haalt de toegang tot je cloud niet weg; de hulp zegt hoe je die in Dropbox
   of je WebDAV-dienst intrekt.
6. Stap 4 is een grote wijziging met UI: de gebouwde flow gaat naar de eigenaar vóór `main`.
7. Gebouwd werkt alles op 360 px: `verify-e2e` op 360 px en desktop, licht en donker, voor
   elk scherm uit deze ronde. `.onderweg` en de rijen van O08 en S3-Nummering breken af in
   plaats van af te kappen.

## Gekozen teksten

- Vaste woorden "hoofdapparaat" / "main device" en "meekijker" / "viewer", één keer
  uitgelegd op Apparaten (H02). Waar het helpt met de naam erachter: "je hoofdapparaat,
  Huismus thuis". Naam: in de desktop-app de computernaam, in Docker standaard "Huismus
  thuis"; te wijzigen op "Dit apparaat" (H16). "Je laptop" staat nergens.
- Factuur op de meekijker: "Bewerken, een creditnota of een betaling doe je op je
  hoofdapparaat, Huismus thuis."
- Stand van een item: "Nog niet in je cloud" (`state-attention`, driehoek), "Nog niet op je
  hoofdapparaat" (`state-wait`, klok), "Alleen op dit apparaat" (`state-off`, slot).
  `wifi-off` alleen in de standbalk bovenaan. Niet over te nemen: "Je hoofdapparaat kon dit
  niet overnemen. Bekijk het daar."
- Klantnummer: "Deze klant krijgt zijn klantnummer op je hoofdapparaat. Geef de factuur uit
  als je hoofdapparaat hem heeft overgenomen."
- O07: "1 ding van je iPad is niet overgenomen." / "%(n)s dingen van je iPad zijn niet
  overgenomen.", met "Bekijken".
- H08: "2 meekijkers · kopie bijgewerkt om 14:32".
- H10/H11: de bestaande zinnen van Back-ups ("De opslag in Dropbox is vol.", "Dropbox
  weigert de toegang. Koppel Dropbox opnieuw.") in dezelfde melding als een mislukte
  back-up.
- K03: "Deze code klopt niet of is verlopen. …", "Deze herstelcode past niet bij de kopie
  in je cloud. Gebruik dezelfde als voor je back-ups." en "In deze cloud staat geen kopie
  van Huismus. Kies dezelfde cloud als op je hoofdapparaat."
- O01 na Opslaan offline: "Uitgave bewaard. Hij gaat mee zodra je online bent."
- K08: "Wat je hier deed, staat in je cloud. Je hoofdapparaat neemt het nog over." Zonder
  cloud: "%(n)s dingen staan nog niet in je cloud. Bewaar ze als bestand en lees dat op je
  hoofdapparaat in bij Apparaten.", met de knop "Bewaren als bestand".
- H14: "De iPad krijgt geen nieuwe kopie meer en kan daarna niets meer toevoegen. Wat hij al
  deed, komt nog binnen zodra hij online is."
- H06: "Open Huismus op je andere apparaat en kies "Koppelen met een code"."; verlopen:
  "Deze code is verlopen." met "Nieuwe code"; zonder JS "Kijk of hij gekoppeld is".
- Meekijker-instellingen: "Je andere instellingen wijzig je op je hoofdapparaat, Huismus
  thuis."

## Stappen

**Stap 3, de letter in nummers (hoofdapparaat)**
- S3-Facturen-desktop, -donker, -telefoon: facturen uit twee reeksen (2026-014 en
  B-2026-003) in één lijst, met het filter Reeks.
- S3-Nummering-desktop, -telefoon: Instellingen › Facturen en nummering, met Reeksen per
  apparaat.

**Stap 4, hoofdapparaat**
- H01: Instellingen, kaart Apparaten "Uit". H08: dezelfde kaart "Aan".
- H02: Apparaten, leeg.
- H03: Apparaat toevoegen, stap 1: waar komt de kopie. Het pad alleen bij Map; in Docker
  onder `/backups` (`/backups/Apparaten`), geen "Kiezen…". H03b: een map buiten de
  gekoppelde schijf wordt geweigerd.
- H04: stap 2: de herstelcode krijgen (voor wie alleen een back-upmap had).
- H05: stap 3: "Eerste kopie wegzetten…" met voortgang.
- H06 (ook donker): koppelcode met QR-code, met "Kijk of hij gekoppeld is".
  H06b: "Deze code is verlopen." met "Nieuwe code".
- H07 (ook donker, telefoon donker, en H07-Devices-English met dezelfde opmaak): de lijst met letter, naam en "Laatst gezien",
  "Kopie bijgewerkt om 14:32".
- H09: "Kopie wordt bijgewerkt…" en inhalen na openen.
- H10: mislukt, cloud vol. H11: mislukt, koppeling verlopen.
- H12: overzicht na 24 uur, met link naar Apparaten.
- H13: "Je administratie staat nu op een ander apparaat."
- H14: apparaat ontkoppelen, de bestaande dialoog met achtergrond.
- H15: de pagina van een meekijker: letter, naam, laatst gezien, deze week overgenomen,
  "Bestand inlezen" en ontkoppelen.
- H16: "Dit apparaat" op het hoofdapparaat: naam, cloud wijzigen, Uitzetten.
  H17: de dialoog bij Uitzetten.

**Stap 4, meekijker (iPad en telefoon)**
- K00: de eerste start van een lege installatie, met "Koppelen met je hoofdapparaat" naast
  "Een back-up terugzetten".
- K01 (ook desktop): koppelen, kies je cloud (ook Map). K02: koppelen met de code.
  K03: code verkeerd of verlopen. K03b: herstelcode past niet. K03c: geen kopie in deze
  cloud.
- K04: "Kopie ophalen…" met voortgang.
- K05 (ook donker): bovenaan "Stand van 14:32".
- K06: offline, stand met datum. K07: "Werk Huismus bij om de nieuwste stand te zien."
- K08: "Dit apparaat is ontkoppeld.": wat je deed, staat in je cloud.
  K08b: de cloud is niet bereikbaar, met "Bewaren als bestand".
- K09 (ook telefoon donker): een factuur bekijken, zonder Bewerken, Creditnota en Betaling.
- K10: Instellingen op de meekijker: Dit apparaat en taal.

**Stap 5, onderweg toevoegen**
- O01: een uitgave met bonnetje (het bestaande formulier, btw per regel). O01b: bewaard
  terwijl je offline bent. O02: een factuur uitgeven als B-2026-003.
  O03: uitgegeven terwijl je offline bent.
- O04 (ook telefoon donker): de lijst met een concept "Alleen op dit apparaat" en de twee
  standen "Nog niet in je cloud" en "Nog niet op je hoofdapparaat".
- O05: een item dat het hoofdapparaat niet kon overnemen (op de meekijker).
- O06: uitgeven voor een nieuwe klant als het nummerformaat {customer} bevat (knop uit,
  met uitleg).
- O07: op het hoofdapparaat: "1 ding van je iPad kon niet verwerkt worden."
  O08: wat niet overgenomen is, met de reden ("Dit apparaat" bovenaan).

### Erbij na de tweede keuring (PO-agent, 2026-12-01)

8. **Uitzetten (H17):** Huismus neemt eerst over wat de meekijkers al in de cloud zetten
   en kijkt daarna niet meer in de cloud. Tekst: "Huismus neemt eerst over wat je iPad en
   iPhone al in Dropbox zetten. Daarna zet hij geen kopie meer weg en worden ze
   ontkoppeld. Hebben ze daarna nog iets, dan bewaren ze het als bestand; dat lees je hier
   in bij Apparaten." Is er ooit een letter uitgedeeld, dan staat "Bestand inlezen" ook
   op Apparaten als het uit staat. Een meekijker die ziet dat Apparaten uit staat, toont
   K08b.
9. **Instellingen op de meekijker (K10):** de naam alleen te lezen ("Naam wijzig je op je
   hoofdapparaat"); Updates blijft, en in de desktop-app ook Wachtwoord. "Dit apparaat
   ontkoppelen…" opent de dialoog van H14 met: "Dit apparaat ontkoppelen? Huismus zet
   eerst alles wat je hier deed in je cloud. Daarna krijgt dit apparaat geen nieuwe kopie
   meer." Daarna K08.
10. **Verlopen code (H06b):** de server weigert hem altijd; de afbeelding beslist niets.
11. **H11:** de rij "Dit apparaat" met "Mislukt" staat er ook, zoals in H10.
12. **O07 en H13 op de telefoon:** het bestaande meldingscomponent, met een spatie of de
    link op een eigen regel.

