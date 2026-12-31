# Instellingen

Alles wat je in Huismus kunt instellen, per pagina: wat elke keuze doet, wat
de standaard is en wanneer je hem verandert.

Open **Instellingen** in het menu. Op je telefoon staat dat onder **Meer**.
Bij elke pagina zie je meteen hoe het ervoor staat, zoals **Compleet**,
**Aan** of **Uit**.

Een wijziging geldt voor je concepten en voor nieuwe documenten. Een factuur
die je al uitgaf, houdt de gegevens van toen. Klik op **Opslaan** om een
wijziging te bewaren. Met **Herstellen** zet je de velden terug naar wat er
was opgeslagen.

Kijk je mee op een tweede apparaat? Dan zie je daar maar een paar
instellingen. Zie [Instellingen op een meekijker](#instellingen-op-een-meekijker).

## Bedrijf

Je eigen gegevens. Ze staan op elke factuur en offerte.

- **Bedrijfsnaam**, **adresregel 1**, **adresregel 2**, **postcode**,
  **plaats** en **land:** je naam en adres bovenaan je facturen. Land is een
  code van twee letters. Standaard is dat NL.
- **Rechtsvorm:** eenmanszaak, vof, bv, stichting, vereniging of anders. Dit
  staat niet op je facturen. Je mag het leeg laten.
- **E-mail**, **telefoon** en **website:** staan op je facturen. Naar je
  e-mailadres sturen klanten ook hun antwoord, als je bij Mailen geen andere
  afzender kiest.
- **KvK-nummer:** laat het leeg als je niet bent ingeschreven bij de KvK.
- **Btw-nummer:** komt op je facturen als je het invult. Zonder btw-nummer kan
  Huismus soms geen [e-factuur](facturen.nl.md#e-factuur) maken.
- **IBAN** en **BIC:** de rekening waarop je klanten betalen. Uit je IBAN
  maakt Huismus ook de [QR-code](facturen.nl.md#betalen-met-een-qr-code) op je
  factuur. Een BIC is niet nodig. Vul je hem in, dan staat hij achter je IBAN.
- **Naam op de rekening:** staat je rekening op een andere naam dan je bedrijf,
  bijvoorbeeld je eigen naam? Vul die naam hier in. Hij komt achter t.n.v. op
  elke nieuwe factuur, en in de QR-code. Laat je het leeg, dan staat je
  bedrijfsnaam er. Een factuur die je al uitgaf, verandert niet, ook niet met
  Toch bewerken.
- **Alleen een privérekening, geen zakelijke rekening:** standaard uit. Zet
  het aan als je geen aparte rekening voor je zaak hebt. Huismus boekt nieuwe
  uitgaven en betalingen dan als privé. Wat er al in staat, verandert niet.
  Meer bij [Uitgaven](uitgaven.nl.md#een-uitgave-toevoegen).

## Btw

Eén vraag bepaalt de rest: **Reken je btw op je facturen?** Welke keuze bij
jou past, lees je bij [KOR en btw](kor-en-btw.nl.md).

- **Ja:** je kiest per regel 21%, 9%, 0% of verlegd. Dit is de standaard.
- **Deels, ik heb ook vrijgesteld werk:** hetzelfde, en je kunt een regel of
  [artikel](facturen.nl.md#een-artikel-dat-vrijgesteld-is-van-btw) ook op
  **vrijgesteld** zetten.
- **Nee, ik gebruik de KOR:** geen btw op je facturen, met je KOR-tekst
  eronder.
- **Nee, om een andere reden:** geen btw op je facturen, met je eigen tekst
  eronder.

Verander je je antwoord, dan geldt dat voor wat je vanaf nu uitgeeft.
Afhankelijk van je antwoord zie je deze velden:

- **KOR-tekst:** komt onder elke nieuwe factuur zolang je de KOR gebruikt.
  Huismus vult een voorstel in. Je mag het aanpassen, maar niet leeg laten.
- **KOR-grens:** het omzetbedrag waar je op let. Standaard € 20.000,00. Het
  overzicht laat zien hoe ver je bent.
- **Waarschuw vanaf (%):** vanaf welk deel van je KOR-grens je een melding
  krijgt. Standaard 80%.
- **Tekst bij geen btw:** verplicht bij **Nee, om een andere reden**. Komt
  onder elke nieuwe factuur.
- **Tekst bij vrijgesteld werk:** hoort bij **Deels**. Komt onder een factuur,
  offerte of creditnota met een vrijgestelde regel.
- **Eigen percentage per jaar:** ook alleen bij **Deels**. Laat het leeg, tenzij
  je de btw op gedeelde kosten anders verdeelt dan naar omzet. Vul dan het
  **jaar** in, en bij **aftrekbaar** het percentage. Lees eerst
  [Werk met en zonder btw](kor-en-btw.nl.md#werk-met-en-zonder-btw).
- **Tekst bij btw verlegd:** komt onder een document met een regel
  **verlegd**. Alleen nodig als je de btw wel eens verlegt.
- **Prijzen standaard inclusief btw:** standaard uit. Zet het aan als je je
  klanten prijzen met btw noemt, bijvoorbeeld als je aan particulieren
  verkoopt. Per factuur kun je het nog veranderen.

## Facturen en nummering

- **Standaard betalingstermijn:** hoeveel dagen een klant krijgt om te
  betalen. Standaard 14. Heeft één klant een andere afspraak? Zet die dan bij
  [de klant](klanten.nl.md#meer-gegevens).
- **Betaallink:** een link van je bank of betaalapp, die op elke nieuwe
  factuur komt. Standaard leeg. Zie
  [Een betaallink op de factuur](facturen.nl.md#een-betaallink-op-de-factuur).
- **Factuurnummerformaat** en **offertenummerformaat:** hoe je nummers eruit
  zien. Onder het veld staat het nummer dat je volgende document krijgt.
- **Nummering elk jaar opnieuw beginnen:** standaard aan. In een nieuw jaar
  begin je dan weer bij 1. Zet je het uit, haal dan ook `{year}` uit je
  formaten, want de nummers lopen dan door.
- **Volgnummer van je volgende factuur** en **volgnummer van je volgende
  offerte:** voor als je uit een ander pakket komt. Je ziet het veld tot je
  eerste factuur of offerte in Huismus. Daarna loopt het nummer vanzelf door.
- **Standaardtaal voor documenten:** Nederlands of Engels, voor nieuwe
  facturen en offertes. Per document kun je een andere taal kiezen. De taal
  van Huismus zelf kies je bij [Weergave](#weergave).

Zo bouw je een nummerformaat:

- `{year}`: het jaar, zoals 2026
- `{seq:04d}`: het volgnummer met vier cijfers, zoals 0042
- `{customer}`: het klantnummer

Standaard is dat `{year}-{seq:04d}` voor een factuur, dus 2026-0042, en
`OFF-{year}-{seq:04d}` voor een offerte. `{seq}` moet er altijd in staan.

Gebruik je Huismus op meer apparaten, dan staat hier ook **Reeksen per
apparaat**: de letter en de laatste nummers van elk apparaat. Zie
[Nummers met een letter vooraan](facturen.nl.md#nummers-met-een-letter-vooraan).

## Huisstijl

Hoe je facturen, creditnota's en offertes eruitzien. Naast de instellingen
staat een voorbeeldfactuur, op je telefoon erboven. Met **Groter** zie je hem
helemaal.

- **Logo:** een PNG, JPG of SVG. Komt bovenaan elk document. Met het
  prullenbakje en **Opslaan** haal je hem weer weg.
- **Briefpapier:** een pdf op A4, hoogstens 5 MB, die achter elk nieuw
  document ligt. Zie [Je eigen briefpapier](facturen.nl.md#je-eigen-briefpapier).
- **Tekst onderaan:** je voettekst, bijvoorbeeld je openingstijden of een
  bedankje. Standaard leeg.

## Mailen

Standaard uit. Zet het aan om facturen en offertes vanuit Huismus te mailen.
Stap voor stap lees je het bij [Mailen](mailen.nl.md).

- **Mailen via:** **Gmail**, **Anders** voor je eigen mailserver, of **Niet
  ingesteld**. Kies je dat laatste, dan wist Huismus ook je wachtwoord.
- **Gebruikersnaam** en **wachtwoord:** bij Gmail je Gmail-adres en een
  app-wachtwoord. Laat je het wachtwoord later leeg, dan blijft het oude staan.
- **Afzender:** het adres waarvandaan je mailt. Leeg: het e-mailadres van je
  bedrijf.
- **SMTP-server**, **poort** en **beveiliging:** krijg je van je
  hostingpartij. Bij Gmail vult Huismus ze zelf in.
- **Testmail sturen:** stuurt een mail naar jezelf, met de instellingen die je
  hebt opgeslagen.
- **Standaardteksten:** het onderwerp en de tekst waarmee elke mail begint. Je
  hebt er een voor een **factuur**, **creditnota**, **offerte**,
  **herinnering** en **volgende herinnering**. Bij elk vul je **onderwerp in
  het Nederlands**, **tekst in het Nederlands**, **onderwerp in het Engels** en
  **tekst in het Engels** in. De taal van het document bepaalt welke meegaat. Maak je een veld leeg, dan gebruikt Huismus zijn eigen tekst. De
  invulplekken staan bij
  [De standaardtekst aanpassen](mailen.nl.md#de-standaardtekst-aanpassen).
- **Algemene voorwaarden:** een pdf van hoogstens 10 MB, die meegaat als je een
  offerte mailt. Zie
  [Je algemene voorwaarden meesturen](mailen.nl.md#je-algemene-voorwaarden-meesturen).

## Bonnetjesmap

Een map waar Huismus zelf je bonnetjes ophaalt. Standaard uit. Handig als je
onderweg bonnetjes op je telefoon bewaart.

- **In de Mac-app en de Windows-app** kies je een map op je computer. Huismus
  stelt de mappen van iCloud Drive, Google Drive, OneDrive en Dropbox voor die
  het vindt. Met **Andere map…** vul je zelf het **pad naar de map** in.
- **In Docker** kies je **Dropbox**, **WebDAV** of een map die je aan Huismus
  koppelde. Dropbox en WebDAV stel je eerst in bij [Back-ups](#back-ups).
- **Nu ophalen** kijkt meteen, in plaats van bij de volgende ronde.
- **Uitzetten:** Huismus haalt niets meer op. Wat er al is, blijft.

Deze pagina en de volgende zie je niet als **Uitgaven** uit het menu is. Zie
[Bonnetjes onderweg](bonnetjes.nl.md).

## Bonnetjes lezen met AI

Laat een AI-dienst elk nieuw bonnetje lezen. Huismus maakt er een uitgave van,
en jij kijkt hem na. Standaard uit.

- **Dienst:** Anthropic (Claude), Google Gemini, Mistral, OpenAI, Ollama of een
  andere dienst.
- **Adres** en **model:** vult Huismus in zodra je een dienst kiest. Verander
  ze alleen bij Ollama of een andere dienst.
- **API-sleutel:** maak je op de site van de dienst. Je betaalt de dienst zelf.
  Bij Ollama heb je er geen nodig.
- **Verbinding testen:** kijkt of de dienst antwoordt.
- **Uitzetten:** Huismus vergeet de dienst en je sleutel.

Je bonnetjes gaan dan naar die dienst, behalve bij Ollama op je eigen computer.
Zie [Bonnetjes lezen](bonnetjes.nl.md#bonnetjes-lezen).

## Back-ups

Waar Huismus elke dag een kopie van je administratie neerzet. Standaard is er
nog geen plek gekozen: doe dit als eerste.

- **Map:** een map op je computer, een NAS of een USB-schijf. In Docker koppel
  je die map eerst aan Huismus.
- **Dropbox** of **WebDAV:** rechtstreeks naar de cloud, versleuteld met je
  herstelcode. Je gebruikt één cloud tegelijk.
- **Nu back-up maken:** meteen een back-up, op elke plek die aan staat.
- **Beheren:** je herstelcode bekijken, de cloud opnieuw instellen of
  ontkoppelen.
- **Een back-up terugzetten…:** je administratie terug naar een eerder moment.

Alles staat bij [Back-ups](back-ups.nl.md).

## Apparaten

Je administratie ook op een tweede computer, tablet of telefoon. Standaard uit.

- **Apparaat toevoegen:** koppelt een apparaat met een koppelcode.
- **Dit apparaat:** de **naam** van je hoofdapparaat, waar de kopie staat, en
  **Uitzetten…** om alles te ontkoppelen.
- **Een meekijker in de lijst:** zijn naam wijzigen, een bestand van hem
  inlezen, of hem ontkoppelen.

Zie [Apparaten](apparaten.nl.md).

## Exporteren

Hier valt niets aan te zetten. Bij **Wat wil je exporteren?** kies je **Alles**
of één jaar, en met **ZIP downloaden** krijg je je facturen, offertes, klanten
en uitgaven als bestanden. Zie [Exporteren](exporteren.nl.md).

## Menu

Welke onderdelen je in het menu ziet. Zet uit wat je niet gebruikt.

- **Offertes**, **Uitgaven** en **Bank** staan standaard aan.
- **Uren** en **Kilometers** staan standaard uit. Wil je je uren of ritten
  bijhouden, zet ze dan hier aan.

Staat er al iets in een onderdeel, dan blijft het in het menu en kun je het
vinkje niet weghalen. Zet je **Uitgaven** uit, dan verdwijnen ook de
categorieën en de instellingen voor bonnetjes die je niet gebruikt.

## AI-assistenten

Laat ChatGPT, Claude of een andere assistent met je administratie werken.
Standaard uit.

- **Koppel met Claude:** alleen in de Mac-app en de Windows-app. Koppelt de
  Claude-app op dezelfde computer.
- **Andere assistenten (voor technische gebruikers):** het adres en de sleutel
  voor elk ander programma. Met **Nieuwe sleutel** of **Ontkoppelen** werkt de
  oude sleutel niet meer.

Zie [AI-assistenten](ai-assistenten.nl.md).

## Updates

Welke versie je hebt, en hoe je een nieuwe krijgt. Dat verschilt per
installatie:

- **Mac-app, en Windows-app via de installer:** **Automatisch bijwerken** staat
  standaard aan. Huismus downloadt een nieuwe versie en installeert die als je
  hem opnieuw opent. Zie
  [Bijwerken](desktop-app.nl.md#bijwerken-naar-een-nieuwe-versie).
- **Windows-app uit de Microsoft Store:** de Store werkt Huismus bij. Er is
  niets in te stellen.
- **Docker:** **Zoeken naar nieuwe versies** staat standaard aan. Huismus zegt
  het als er een nieuwe versie is. Bijwerken doe je zelf. Zie
  [Bijwerken in Docker](docker.nl.md#bijwerken).

Met **Nu zoeken** kijkt Huismus meteen.

## Wachtwoord

Alleen in de Mac-app en de Windows-app. Standaard opent Huismus zonder
wachtwoord. Zet **Vraag een wachtwoord als Huismus opent** aan als anderen ook
op je computer kunnen. Vul bij **Nieuw wachtwoord** je wachtwoord in, en bij
**Nieuw wachtwoord, nog een keer** hetzelfde. Bewaar het goed: Huismus kan het
niet terughalen. Zie
[Een wachtwoord instellen](desktop-app.nl.md#een-wachtwoord-instellen).

In Docker log je altijd in, met een gebruikersnaam en een wachtwoord. Die maak
je bij het [installeren](docker.nl.md#installeren). Een pagina om dat
wachtwoord te wijzigen is er in Docker niet.

## Weergave

Hoe Huismus er voor jou uitziet. Je facturen veranderen hier niet van.

- **Taal:** Nederlands of Engels.
- **Thema:** **Systeem**, **Licht** of **Donker**. Standaard is Systeem: dan
  volgt Huismus de instelling van je telefoon of computer.

## Instellingen op een meekijker

Een meekijker neemt de instellingen van je hoofdapparaat over. Daarom zie je
er alleen wat bij dat apparaat hoort: **Dit apparaat**, **Taal** en
**Weergave**. Op een computer staat er ook **Updates**, en in de Mac-app en de
Windows-app **Wachtwoord**. De rest wijzig je op je hoofdapparaat.
