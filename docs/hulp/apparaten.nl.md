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
- Onderweg voeg je op een meekijker een **uitgave**, een **klant**, **uren**
  en een **rit** toe, en maak je een **offerte** of **factuur**, ook zonder
  internet.

## Onderweg een uitgave toevoegen

Op de meekijker: **Uitgaven → Nieuwe uitgave**. Het is hetzelfde formulier
als op je hoofdapparaat, met het bonnetje erbij. Op een telefoon met Huismus
in Docker kies je het bonnetje als foto in het uploadveld.

Na **Opslaan** staat de uitgave in de lijst, met wat er nog moet gebeuren:

- **Nog niet in je cloud**: hij staat alleen op dit apparaat. Ben je offline,
  dan gaat hij mee zodra je internet hebt. Een meekijker in de Mac-app of de
  Windows-app die dicht is, zet niets in je cloud; bij openen probeert hij het
  meteen.
- **Nog niet op je hoofdapparaat**: hij staat veilig in je cloud.
- Zodra je hoofdapparaat hem heeft overgenomen, is die regel weg.

Een uitgave van onderweg wijzig je daarna op je hoofdapparaat.

Je hoofdapparaat neemt hem over zoals jij hem zou opslaan, met dezelfde
controles. Past hij niet, bijvoorbeeld omdat de categorie daar niet meer
bestaat of omdat hij in een btw-periode valt die je al aangaf, dan staat hij op
je hoofdapparaat bij **Apparaten → Niet overgenomen**, met de reden. Kies
**Overnemen**: je krijgt het gewone formulier, met het bonnetje er al aan.
Op de meekijker staat dan **Je hoofdapparaat kon dit niet overnemen.**

## Onderweg een klant, uren of een rit toevoegen

Op de meekijker werkt het zoals thuis: **Klanten → Nieuwe klant**, en bovenaan
**Uren** en **Kilometers** het formulier met **Toevoegen**. Daarna staan ze in
de lijst met dezelfde standen als een uitgave.

- Een nieuwe klant krijgt zijn **klantnummer op je hoofdapparaat**. Laat het
  veld leeg, of typ zelf een nummer.
- Uren schrijf je ook op een klant die je net onderweg maakte. Je
  hoofdapparaat neemt de klant altijd eerst over, en daarna zijn uren.
- Past een klant niet, dan staat hij bij **Niet overgenomen**. De uren voor
  die klant wachten op hem: kies **Overnemen** bij de klant, dan volgen de
  uren vanzelf.

## Onderweg een offerte of factuur maken

Op de meekijker: **Facturen → Nieuwe factuur** of **Offertes → Nieuwe
offerte**. Het is dezelfde editor als thuis.

- Een concept staat **alleen op dit apparaat**. Het blijft daar tot je het
  uitgeeft of verzendt, ook als er een nieuwe kopie binnenkomt. Koppel je dit
  apparaat opnieuw of zet je een back-up terug, dan gaan de concepten weg.
- **Uitgeven** geeft de factuur een nummer uit de reeks van dit apparaat,
  bijvoorbeeld `B-2026-003`. Daarna ligt hij vast, ook hier. Offline mag het;
  hij gaat mee zodra je internet hebt.
- Daarna kun je de pdf openen en hem **mailen**. Mailen kan alleen met
  internet. Wat je mailt, komt ook op je hoofdapparaat te staan. Je algemene
  voorwaarden kunnen mee zodra die pdf ook op dit apparaat staat.
- De pdf maakt dit apparaat zelf, ook als je hoofdapparaat uit staat. Hij ziet
  er precies zo uit als een pdf van thuis.
- Staat `{customer}` in je nummerformaat, dan geef je een factuur voor een
  klant zonder klantnummer pas uit als die klant een nummer heeft. Een klant
  die je onderweg maakte, krijgt dat op je hoofdapparaat.
- Je hoofdapparaat neemt de factuur over **precies zoals je hem uitgaf**, met
  hetzelfde nummer en de pdf die je klant kreeg. Een creditnota, een betaling
  of **Toch bewerken** doe je daarna op je hoofdapparaat.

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

## De app voor iPhone en iPad

De app voor iPhone en iPad is altijd een meekijker. Je administratie blijft op je
hoofdapparaat, de app heeft hem bij zich.

- **Koppelen:** open de app en kies **Koppelen met je hoofdapparaat**. Daarna gaat
  het zoals hierboven, met Dropbox of WebDAV. Een map kan de app niet gebruiken.
- **Beginnen in de app:** nog geen Huismus op een computer? Kies onderaan **Hier
  beginnen**. Na een paar vragen voeg je meteen uitgaven, klanten, uren, ritten en
  concepten toe. Alles blijft op je iPhone of iPad, niet in iCloud, tot je je computer
  koppelt. Tot dan wijzig en verwijder je wat je toevoegde zoals thuis; daarna doe je
  dat op je computer. Een klant verwijder je alleen als er nog geen uren of concept op
  staan. Een factuur uitgeven of een offerte verzenden kan pas als je computer je
  hoofdapparaat is.
- **Een bonnetje:** bij **Nieuwe uitgave** maak je een foto of kies je er een uit je
  foto's.
- **De pdf** opent over het hele scherm. Met de deelknop bewaar je hem in Bestanden,
  stuur je hem door of druk je hem af. De app maakt hem zelf, ook zonder internet.
- **Mailen** gaat via dezelfde mailserver als op je hoofdapparaat. Die instelling komt
  mee in de kopie; je vult hem in de app niet opnieuw in.
- **Bijwerken** doet de App Store. Heeft je hoofdapparaat een nieuwere Huismus, dan
  zegt de app dat je hem bijwerkt.
- Niet in de app: importeren, een back-up terugzetten en de voorbeeldadministratie.
  Dat doe je op je hoofdapparaat.

## Een map in Docker

Huismus in Docker ziet alleen mappen die je eraan koppelt. Gebruik een map
op dezelfde schijf als je back-ups, bijvoorbeeld `/backups/Apparaten`. Een
map die niet op een gekoppelde schijf staat, weigert Huismus: wat daar
staat, is weg zodra je Huismus bijwerkt.

## Welk apparaat als hoofdapparaat?

Een Raspberry Pi of een andere server met Docker die altijd aan staat, is een
goed hoofdapparaat: hij zet elke wijziging meteen in de kopie en neemt meteen
over wat je onderweg toevoegde. De Mac-app en de Windows-app doen dat alleen
als de app open is. Open je de app, dan haalt hij eerst in wat er nog niet in
de kopie stond en wat je onderweg deed.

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
**Ontkoppelen**. Het krijgt geen nieuwe kopie meer en kan niets meer
toevoegen. Wat het al deed, komt nog binnen zodra het online is. Op de
meekijker zelf kan het ook: **Instellingen → Dit apparaat ontkoppelen…**; die
zet eerst alles wat je er deed in je cloud.

Kan een ontkoppelde meekijker je cloud niet bereiken, dan zegt hij hoeveel
dingen er nog niet in staan. Kies **Bewaren als bestand** en lees dat bestand
op je hoofdapparaat in: **Apparaten**, kies de meekijker, **Bestand inlezen**.
Staat Apparaten daar al uit, dan vind je de meekijker onder **Eerdere
meekijkers**. **Opnieuw koppelen** of **Een back-up terugzetten** kan op de
meekijker pas als niets meer verloren gaat: alles staat in je cloud of in dat
bestand.

Een e-factuur (xml) lees je in op je hoofdapparaat, niet op een meekijker.

Met **Dit apparaat → Uitzetten…** zet je Apparaten helemaal uit: geen kopie
meer, en al je meekijkers worden ontkoppeld. Huismus neemt eerst over wat
ze al in je cloud zetten. Je administratie op je hoofdapparaat verandert
verder niet.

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
