# Apparaten

Zet je administratie ook op een tweede computer, of op Huismus in Docker.
Eén apparaat is je hoofdapparaat: daar staat je hele administratie, zoals
nu. Een ander apparaat koppel je als meekijker: dat ziet alles van de
laatste stand, via een versleutelde kopie in je eigen cloud.

## Hoofdapparaat en meekijker

- **Je hoofdapparaat** doet alles wat Huismus kan. Na elke wijziging zet het
  een nieuwe kopie in je cloud, hoogstens eens per minuut.
- **Een meekijker** haalt die kopie op en laat hem zien: facturen,
  offertes, klanten, uitgaven, rapporten. Bovenaan staat **Stand van 14:32**:
  zo ver is hij bij.
- Wijzigen doe je op je hoofdapparaat: bewerken, creditnota's, betalingen,
  de btw-aangifte, Bank, Importeren en de instellingen. Een meekijker toont
  die knoppen niet, en weigert ze ook.
- Dingen toevoegen op een meekijker (een uitgave, uren, een klant, een
  offerte of factuur) komt in een volgende versie van Huismus.

## Een apparaat koppelen

Op je hoofdapparaat:

1. Open **Instellingen → Apparaten** en kies **Apparaat toevoegen**.
2. Kies waar de kopie komt: **Dropbox** of **WebDAV** (dezelfde koppeling als
   bij [Back-ups](back-ups.nl.md)), of een **Map** die een ander programma
   met je cloud synchroniseert.
3. Heb je nog geen herstelcode, dan krijg je hem nu. Bewaar hem in je
   wachtwoordmanager: het is dezelfde code als voor je back-ups in de cloud.
4. Huismus zet de eerste kopie weg. Met veel bonnetjes duurt dat even; je
   kunt Huismus gewoon gebruiken.
5. Je krijgt een **koppelcode** met een QR-code. Die werkt 10 minuten en één
   keer.

Op het andere apparaat, met een lege Huismus:

1. Kies op het welkomstscherm **Koppelen met je hoofdapparaat**.
2. Kies dezelfde cloud als op je hoofdapparaat.
3. Vul de koppelcode en je herstelcode in.
4. Huismus haalt de kopie op. Sluit je Huismus halverwege, dan gaat het de
   volgende keer verder.

Elk apparaat krijgt een letter: de eerste meekijker B, de volgende C. Een koppelcode werkt alleen zolang hij de nieuwste is en niet verlopen; anders weigert je hoofdapparaat hem. Die
letter komt later vooraan in de nummers van dat apparaat (`B-2026-001`) en
wordt nooit opnieuw uitgedeeld.

## Een map in Docker

Huismus in Docker ziet alleen mappen die je eraan koppelt. Gebruik een map
op dezelfde schijf als je back-ups, bijvoorbeeld `/backups/Apparaten`. Een
map die niet op een gekoppelde schijf staat, weigert Huismus: wat daar
staat, is weg zodra je Huismus bijwerkt.

## Welk apparaat als hoofdapparaat?

Een Raspberry Pi of een andere server met Docker die altijd aan staat, is een
goed hoofdapparaat: hij zet elke wijziging meteen in de kopie. De Mac-app en
de Windows-app doen dat alleen als de app open is. Open je de app, dan haalt
hij eerst in wat er nog niet in de kopie stond.

Een meekijker in de Mac-app of de Windows-app haalt de nieuwste kopie op als
je hem opent, en daarna elke minuut zolang hij open is. In Docker doet hij
dat altijd.

## Als er iets misgaat

- **De kopie lukt niet**, bijvoorbeeld omdat je cloud vol is of de koppeling
  verlopen is: dan staat het rood op **Apparaten**, met dezelfde zin als bij
  Back-ups. Lukt het een dag lang niet, dan staat het ook op het overzicht.
- **Een meekijker is offline**: hij laat de laatste stand zien die hij had,
  met de datum erbij.
- **Je hoofdapparaat heeft een nieuwere versie van Huismus**: de meekijker
  zegt **Werk Huismus bij om de nieuwste stand te zien.**
- **Je zet een back-up terug** terwijl er in je cloud een nieuwere kopie
  staat: dan zegt Huismus dat, en zet hij de kopie terug in plaats van de
  back-up. Zo krijgt geen factuurnummer twee keer een factuur.
- **Je administratie staat nu op een ander apparaat**: zet je een back-up
  terug op een nieuwe computer en zet je daar Apparaten aan, dan neemt die
  het over. Het oude hoofdapparaat zet dan geen kopie meer weg en geeft
  niets meer uit, zodat er nooit twee hoofdapparaten zijn.

## Een apparaat ontkoppelen

Op je hoofdapparaat: **Instellingen → Apparaten**, kies het apparaat en dan
**Ontkoppelen**. Het krijgt geen nieuwe kopie meer. Op de meekijker zelf kan
het ook: **Instellingen → Dit apparaat ontkoppelen…**.

Met **Dit apparaat → Uitzetten…** zet je Apparaten helemaal uit: geen kopie
meer, en al je meekijkers worden ontkoppeld. Je administratie op je
hoofdapparaat verandert niet.

## Een apparaat kwijt?

Ontkoppelen is een seintje in de kopie: het apparaat leest het en stopt
zelf. Het neemt het apparaat niet de toegang tot je cloud af: wie het in
handen heeft, met je herstelcode, kan de kopie die daar staat nog lezen.
Daar staat ook je mailwachtwoord in. Trek dus ook in je cloud de toegang
in, en verander je mailwachtwoord bij je mailprovider (en daarna in
Huismus bij Instellingen → Mailen):

- **Dropbox:** log in op dropbox.com, ga naar **Instellingen →
  Verbonden apps** en verwijder Huismus. Koppel Dropbox daarna opnieuw bij
  Back-ups op je hoofdapparaat.
- **WebDAV** (Nextcloud, kDrive, Koofr en andere): verwijder bij je
  opslagdienst het app-wachtwoord dat je voor Huismus maakte. Maak een
  nieuw aan en vul dat in bij Back-ups op je hoofdapparaat.
- **Een map:** haal het apparaat weg uit je cloud-programma, of log daar uit.
