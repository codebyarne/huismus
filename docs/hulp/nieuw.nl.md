# Wat is er nieuw

Ongeveer elke twee weken komt er een nieuwe versie van Huismus. Hier lees je per versie
wat je er nu mee kunt. De nieuwste staat bovenaan.

Na een nieuwe versie wijst een melding op het overzicht je hierheen.

## 0.2.2, 30 december 2026

- **Je eigen briefpapier.** Kies je briefpapier als pdf bij **Instellingen →
  Huisstijl**. Huismus legt het onder elke nieuwe factuur, creditnota en
  offerte. Ernaast zie je meteen een voorbeeldfactuur, ook met je logo. Zie
  [Facturen](facturen.nl.md#je-eigen-briefpapier).
- **Akkoord op een offerte per mail.** In de mail met je offerte staat nu een
  link **Akkoord geven**. Je klant klikt erop en verstuurt de mail die al voor
  hem klaarstaat. Zie
  [Offertes](offertes.nl.md#je-klant-akkoord-laten-geven-per-mail).
- **Je algemene voorwaarden mee met een offerte.** Kies de pdf bij
  **Instellingen → Mailen**. Hij gaat als bijlage mee met elke offerte die je
  mailt. Zie [Mailen](mailen.nl.md#je-algemene-voorwaarden-meesturen).
- **Projecten.** Zet een project bij een regel van een uitgave, factuur of
  offerte. In het jaaroverzicht zie je per project je omzet, kosten en winst.
  Een artikel kan een vast project hebben. Zie
  [Uitgaven](uitgaven.nl.md#projecten).
- **Uitgaven die je nog moet betalen.** Kies bij een uitgave **Nog te
  betalen**. Huismus zet hem bij **Te doen** als hij bijna vervalt. Betalen in
  delen kan ook. Zie [Uitgaven](uitgaven.nl.md#nog-te-betalen).
- **Investeringen en afschrijving.** Maak van een uitgave, zoals een laptop,
  een investering. Huismus verdeelt de kosten over de jaren. Zie
  [Uitgaven](uitgaven.nl.md#investeringen).
- **Werk met en zonder btw.** Doe je allebei? Kies bij **Instellingen → Btw**
  voor **Deels, ik heb ook vrijgesteld werk**. Per regel kies je dan een tarief
  of **vrijgesteld**. Zie
  [KOR en btw](kor-en-btw.nl.md#werk-met-en-zonder-btw).
- **Je laatste factuur verwijderen.** Per ongeluk uitgegeven? Zolang hij niet
  gemaild of betaald is, kun je je laatste factuur verwijderen. Het nummer komt
  weer vrij. Zie [Facturen](facturen.nl.md#je-laatste-factuur-verwijderen).
- **De geboortedatum van je klant.** Vul hem in bij de klant, en hij staat op
  elke nieuwe factuur en creditnota. Zie
  [Facturen](facturen.nl.md#de-geboortedatum-van-je-klant).
- **Een korter klantformulier.** Wat je zelden nodig hebt, staat onder **Meer
  gegevens**. Het volgende klantnummer is al ingevuld.
- **"Vrijgesteld" en "verlegd" op je factuur.** Die woorden staken op de pdf
  buiten de tabel. Nu passen ze in de kolom **Btw**.
- **Een lange voettekst past op je factuur.** Een voettekst van meer dan een
  paar regels liep onderaan van de pdf af. Nu maakt Huismus er ruimte voor.
- **Een vervangen logo blijft staan.** Koos je een ander logo en sloeg je op,
  dan verdween het. Dat is opgelost.

## 0.2.1, 17 december 2026

- **Huismus op een tweede apparaat.** Zet je administratie ook op een tweede
  computer, of op Huismus in Docker. Eén apparaat is je hoofdapparaat. Een
  ander koppel je als meekijker: dat ziet de laatste stand, via een
  versleutelde kopie in je eigen Dropbox, WebDAV of map. Onderweg voeg je op
  een meekijker uitgaven, klanten, uren en ritten toe, en maak je offertes en
  facturen, ook zonder internet. Je hoofdapparaat neemt ze over. Begin bij
  **Instellingen → Apparaten**. Zie [Apparaten](apparaten.nl.md).
- **Nummers per apparaat.** Elk apparaat geeft zijn eigen nummers uit, zonder
  gaten. Een meekijker zet zijn letter vooraan, zoals B-2026-0003. Bij
  **Facturen** en **Offertes** kies je met **Reeks** de nummers van één
  apparaat. Zie [Facturen](facturen.nl.md#nummers-met-een-letter-vooraan).
- **Privé op Bank.** Haal je geld van de zakelijke rekening voor jezelf, of
  stop je er eigen geld in? Klik bij die regel op **Verwerken** en dan op
  **Privé**. Het telt niet als omzet of kosten. Je boekhouder ziet het in de
  auditfile. Zie [Bankafschrift inlezen](bankafschrift.nl.md#wat-huismus-doet).
- **Privé betaald en privé ontvangen.** Betaalde je iets voor de zaak met je
  eigen geld, of contant? Vink bij de uitgave **Privé betaald** aan. Kwam een
  betaling van een klant op je eigen rekening, of kreeg je hem contant? Kies
  bij **Betaling registreren** **Privé ontvangen**. Zie
  [Uitgaven](uitgaven.nl.md#een-uitgave-toevoegen) en
  [Facturen](facturen.nl.md#betalingen).
- **Een privérekening.** Betaalt een klant soms op je eigen rekening? Lees dat
  afschrift ook in, klik bij het saldo op **Privérekening?** en vink het aan.
  Huismus toont van die rekening alleen wat bij een open factuur of uitgave
  past. De rest blijft buiten je boekhouding. Zie
  [Bankafschrift inlezen](bankafschrift.nl.md#wat-huismus-doet).
- **Eén overboeking voor meer facturen.** Betaalt een klant meer facturen in
  één keer, dan krijgt elke factuur een eigen betaling. Noemt de klant de
  nummers niet, klik dan bij de regel op **Verwerken** en **Meer facturen
  tegelijk**. Zie
  [Bankafschrift inlezen](bankafschrift.nl.md#een-overboeking-voor-meer-facturen).
- **Een particuliere rekening bij ING.** Huismus leest nu ook de
  kommagescheiden CSV van een particuliere ING-rekening. Zie
  [Bankafschrift inlezen](bankafschrift.nl.md#waar-je-het-afschrift-vindt).
- **De e-factuur van je leverancier.** Kies het xml-bestand bij **Nieuwe
  uitgave**, of zet het in je bonnetjesmap. Huismus vult de uitgave zelf in,
  tot op de cent en zonder AI-dienst. Jij kiest de categorie en klikt op
  **Klopt**. Zie [Uitgaven](uitgaven.nl.md#een-e-factuur).
- **Een volgende herinnering.** Na de eerste herinnering begint het
  mailformulier met de tekst van **Volgende herinnering**. Op de factuur zie
  je hoeveel herinneringen er gingen. Is de laatste 14 dagen geleden, dan
  vraagt Huismus bij **Te doen** of het tijd is voor een volgende. Versturen
  doe je zelf. Zie [Mailen](mailen.nl.md#een-herinnering-sturen).
- **Regels en categorieën op volgorde.** Sleep een regel van een factuur of
  offerte aan de greep naar een andere plek, of gebruik de pijltjes. Bij
  **Categorieën** werkt het net zo. Zie
  [Facturen](facturen.nl.md#een-factuur-maken).

## 0.2.0, 30 november 2026

- **Uren bijhouden.** Houd bij hoeveel uur je voor een klant werkt, en
  tegen welk tarief. Aan het eind van de maand klik je op **Factuur
  maken…**: je uren staan dan op een conceptfactuur. Zet Uren aan bij
  **Instellingen › Menu**. Zie [Uren](uren.nl.md).
- **Kilometers.** Houd je zakelijke ritten bij: van waar naar waar, waarom
  en hoeveel kilometer. Het jaaroverzicht toont het totaal en wat je per
  kilometer mag aftrekken. Zet Kilometers aan bij **Instellingen › Menu**.
  Zie [Kilometers](kilometers.nl.md).
- **Artikelen.** Gebruik je dezelfde regel vaak, zoals een uur advies?
  Bewaar hem als artikel en kies hem in een factuur of offerte bij
  **Artikel toevoegen**. Zie [Facturen](facturen.nl.md#artikelen).
- **Prijzen inclusief btw.** Noem je je klant een prijs met btw erin? Zet
  **Prijzen inclusief btw** aan: het totaal is dan precies wat je invult.
  Zie [Facturen](facturen.nl.md#prijzen-inclusief-btw).
- **Je klant betaalt met een QR-code.** Staat je IBAN in je instellingen,
  dan staat er een QR-code op elke nieuwe factuur. Scant je klant hem met de
  bankapp, dan staan bedrag, IBAN en factuurnummer al ingevuld. Heb je een
  betaallink van je bank of betaalapp, vul die dan in bij **Instellingen →
  Facturen en nummering**: hij komt op de factuur en in de mail. Zie
  [Facturen](facturen.nl.md#een-betaallink-op-de-factuur).
- **E-factuur.** Bij elke factuur en creditnota maakt Huismus ook een
  e-factuur, die het boekhoudpakket van je klant zelf inleest. Hij gaat mee
  als tweede bijlage in je mail. Zie [Facturen](facturen.nl.md#e-factuur).
- **Btw-aangifte vastleggen.** Deed je aangifte, klik dan op **Ik heb
  aangifte gedaan**. Verander je daarna iets in die periode, dan zegt Huismus
  het voordat je opslaat, en zie je het verschil. Zie
  [Kleineondernemersregeling (KOR) en btw](kor-en-btw.nl.md#aangifte-gedaan).
- **Opgaaf ICP.** Factureer je diensten aan ondernemers in een ander EU-land,
  dan staat onder **Rapporten** nu **Opgaaf ICP**: per btw-nummer het
  totaal, klaar om over te nemen. Zie [Btw](kor-en-btw.nl.md#opgaaf-icp).
- **Winst-en-verliesrekening.** Onder **Rapporten → Winst en verlies** zie je
  per jaar je omzet, je kosten per categorie en je winst, als pdf of CSV
  voor je boekhouder. Zie [Voor je boekhouder](boekhouder.nl.md).
- **Soort kosten bij een categorie.** Bij **Bewerken** van een categorie
  kies je de soort kosten. Huismus stelt er een voor. Je boekhouder ziet hem
  in de auditfile. Zie [Uitgaven](uitgaven.nl.md#categorieen).
- **Je saldo op Bank.** Bovenaan **Bank** staat het saldo van je laatste
  afschrift, per rekening. Mist er een afschrift, dan zegt Huismus tussen
  welke dagen. Zie [Bankafschrift inlezen](bankafschrift.nl.md#je-saldo).
- **Overstappen uit Exact Online, SnelStart en MoneyMonk.** Voor elk staat
  een handleiding klaar. Zie [Overstappen](overstappen.nl.md).

## 0.1.8, 25 november 2026

- **Periodieke facturen.** Stuur je dezelfde factuur elke maand, elk kwartaal
  of elk jaar? Open een uitgegeven factuur en klik op **Periodiek maken…**.
  Op de dag die je kiest staat er een concept klaar, bij **Te doen** op het
  overzicht. Huismus geeft het nooit zelf uit: je kijkt het na en klikt op
  **Uitgeven…**. Onder **Facturen** › **Periodiek** wijzig of stop je wat
  terugkomt. Zie [Facturen](facturen.nl.md#periodiek).
- **Een bonnetje bij een uitgave die er al is.** Staat de uitgave al in
  Huismus en komt het bonnetje later? Klik bij het bonnetje op **Kies
  bestaande uitgave**, zoek de uitgave en klik op **Kiezen**. Verkeerd
  gekozen? Klik in de melding op **Ongedaan maken**. Zie
  [Bonnetjes](bonnetjes.nl.md#een-uitgave-maken-van-een-bonnetje).
- **Een auditfile voor je boekhouder.** In je export zit nu per jaar een
  auditfile (XAF 4.0), het bestand dat veel boekhoudprogramma's inlezen. Zie
  [Exporteren](exporteren.nl.md#de-auditfile).
- **Haal uit het menu wat je niet gebruikt.** Stuur je geen offertes, of
  gebruik je **Uitgaven** of **Bank** niet? Zet ze uit bij **Instellingen ›
  Menu**. Waar al iets in staat, blijft in het menu.
- **Je AI-assistent kan meer.** Een gekoppelde assistent leest nu ook wat
  onder **Te doen** staat, het jaaroverzicht en wat onder **Bank** staat. Hij
  kan klanten en uitgaven bijwerken, een offerte omzetten naar een
  conceptfactuur en een bonnetje aan een uitgave hangen. Een betaling
  registreren, een herinnering sturen of iets verwijderen doet hij pas als jij
  het goedkeurt. Zie
  [AI-assistenten](ai-assistenten.nl.md#wat-een-assistent-kan).
- **Windows: Huismus staat in de Microsoft Store.** Installeer je Huismus
  daar, dan waarschuwt Windows niet en houdt de Store de app bij. Gebruik je
  de installer al, dan kun je overstappen; je administratie blijft staan. Zie
  [De desktop-app](desktop-app.nl.md#van-de-installer-naar-de-microsoft-store).
- **Op de site** staat nu uitleg over facturen, btw en de
  kleineondernemersregeling (KOR), elk met de bron erbij: [mijnhuismus.nl/uitleg](https://mijnhuismus.nl/uitleg/). En
  voorbeelden van een factuur, een offerte en een urenstaat om te
  downloaden: [mijnhuismus.nl/voorbeelden](https://mijnhuismus.nl/voorbeelden/).

## 0.1.7, 22 november 2026

- **Je bankafschrift inlezen.** Onder **Bank** lees je een afschrift in als
  CAMT.053 of MT940. Huismus legt elke bijschrijving naast je facturen die nog
  openstaan, en elke afschrijving naast je uitgaven. Wat zeker is, boekt
  Huismus zelf. Twijfelt Huismus, dan staat het bij **Te doen**. Staat een
  uitgave nog niet in Huismus? Klik bij de regel op **Uitgave maken**. Huismus
  maakt geen verbinding met je bank. Zo werkt het:
  [Bankafschrift inlezen](bankafschrift.nl.md).
- **Geen btw om een andere reden.** Is je werk vrijgesteld van btw? Kies bij
  **Instellingen → Btw** voor **Nee, om een andere reden** en vul de tekst in
  die onder je facturen komt. Zie
  [Kleineondernemersregeling (KOR) en btw](kor-en-btw.nl.md#geen-btw-om-een-andere-reden).
- **Beginnen vraagt eerst naar je werk.** Bij **Stap voor stap beginnen**
  beantwoord je drie vragen: reken je btw, heb je klanten waarbij de btw
  verlegd wordt, en in welke taal maak je je facturen. Daarna komen alleen de
  stappen die bij jou passen.
- **Feedback geven vanaf elke pagina.** Rechtsonder staat de knop
  **Feedback**. Met **Wijs aan op het scherm** laat je zien waar het om gaat.
  Namen en bedragen worden grijze balken, en voor je verstuurt zie je alles
  wat meegaat.
- **Overstappen uit een ander pakket of Excel.** Bij **Importeren → Uit een
  ander pakket of Excel** download je een sjabloon, vul je het in en
  importeer je alles in één keer, eerst met een proefdraai. Hoe je je
  gegevens uit Rompslomp, Tellow, e-Boekhouden.nl, Jortt of Excel haalt, lees
  je bij [Overstappen](overstappen.nl.md), en die tab linkt ernaartoe. Een
  export uit Huismus lees je zo ook weer in.
- **Een nieuwe categorie bij je uitgave.** Typ de naam in het veld
  **Categorie**. Huismus maakt hem als je opslaat. Laat je bonnetjes lezen,
  dan kiest Huismus de categorie ook.
- **Op je telefoon** kies je bij een nieuwe uitgave eerst: **Foto maken**,
  **Foto of bestand kiezen** of **Zonder bonnetje**. Een foto maakt Huismus
  eerst kleiner, zodat hij snel verstuurd is.
- **Naar een nieuwe computer.** Een nieuwe hulppagina zegt wat je meeneemt en
  wat je opnieuw instelt: [Naar een nieuwe computer](nieuwe-computer.nl.md).
- **De mus huppelt** terwijl Huismus bezig is: als bonnetjes binnenkomen, een
  back-up loopt of de app start of bijwerkt.
- **Je mailwachtwoord ontbreekt.** Zet je een back-up terug op een andere
  computer, dan gaat je mailwachtwoord niet mee. Het mailscherm zegt dat nu,
  met een link naar **Instellingen → Mailen**. Eerder stond er dat mailen nog
  niet was ingesteld.
- **Je rechtsvorm kiezen.** Bij **Instellingen → Bedrijf** en bij **Stap voor
  stap beginnen** kies je je rechtsvorm: eenmanszaak, vof, bv en zo. Die komt
  niet op je facturen.
- **Veiliger inlezen.** Bij een import met het sjabloon wordt alleen een pdf
  of foto een bonnetje. Een zip met bankafschriften die uitgepakt groter is
  dan 200 MB, weigert Huismus met een melding.

## 0.1.5, 18 november 2026

- **Een nieuw, helder uiterlijk.** Huismus is lichter en rustiger: het menu staat
  los, je werk staat op één wit vel, en per scherm valt er één ding op. Met een
  nieuw logo: een witte mus op een petrol tegel.
- **Het overzicht zegt wat er te doen is.** Bovenaan staat **Te doen**: een
  factuur die te laat is, een offerte die op antwoord wacht, een concept dat
  klaarstaat. Daaronder je omzet per maand, wat je nog moet ontvangen, en bij de
  kleineondernemersregeling (KOR) hoeveel er nog onder je grens past.
- **Een betaalherinnering sturen.** Bij een factuur die te laat is kies je
  **Herinnering sturen**. De mail gaat via je eigen mail, met de factuur als
  bijlage. De factuur zegt ook hoeveel dagen hij te laat is.
- **Lijsten sorteren.** Facturen, Offertes, Uitgaven en Klanten sorteer je op
  elke kolom.
- **Verlopen offertes.** Een verzonden offerte waarvan de datum voorbij is, heet
  overal **Verlopen**.
- **Eerst de foto.** Werk je met Huismus op je telefoon, dan begint een nieuwe
  uitgave met de camera.
- **Je volgende nummer kiezen.** Bij **Instellingen → Facturen en nummering**
  zet je het volgende factuur- en offertenummer zelf, zolang Huismus er nog geen
  heeft uitgegeven. Handig als je ergens anders vandaan komt.
- **Alles wat Huismus kan** staat nu op de site, met wat er later bij komt. Je
  vindt de link onderaan **Hulp**.

## 0.1.4, 13 november 2026

- **Bonnetjes onderweg.** Bewaar een foto van een bonnetje op je telefoon in je
  bonnetjesmap. Huismus haalt hem op, en op het overzicht zie je bijvoorbeeld
  **2 nieuwe bonnetjes**. De map kies je bij **Instellingen → Bonnetjesmap**:
  een map in iCloud Drive, Google Drive, OneDrive of Dropbox, of in Docker
  Dropbox of WebDAV. Foto's van een iPhone (HEIC) werken ook. Zo werkt het:
  [Bonnetjes onderweg](bonnetjes.nl.md).
- **Alles in één keer verwerken.** Met **Verwerken** loop je de bonnetjes
  zonder uitgave een voor een door, met het bonnetje groot naast de velden.
  Na **Opslaan** of **Klopt** komt het volgende bonnetje.
- **Huismus leest je bonnetjes zelf**, als je dat wilt. Kies bij
  **Instellingen → Bonnetjes lezen met AI** een AI-dienst met je eigen
  sleutel, of Ollama op je eigen computer. Elk nieuw bonnetje wordt dan een
  uitgave met **Nakijken**. Ook wat een AI-assistent invult, krijgt
  **Nakijken**.
- **De btw-aangifte.** Onder **Rapporten → Btw-aangifte** zie je per kwartaal,
  maand of jaar wat je in elke rubriek invult, en wat je betaalt of
  terugkrijgt. Met **CSV downloaden** krijg je hetzelfde als bestand. Je neemt
  de bedragen zelf over; Huismus verstuurt niets. Zo werkt het:
  [Kleineondernemersregeling (KOR) en btw](kor-en-btw.nl.md#btw-aangifte).
- **Btw per uitgaveregel.** Staat de KOR uit, dan kies je bij elke
  uitgaveregel het btw-tarief. Het jaaroverzicht toont je kosten dan zonder
  btw en de voorbelasting apart. Bij een import uit Moneybird neemt Huismus
  het tarief mee als de naam ervan duidelijk is.
- **De hulp in groepen**, zodat je sneller vindt wat je zoekt.
- **Na een nieuwe versie** zegt het overzicht één keer dat Huismus is
  bijgewerkt, met een link naar deze pagina. **Nu zoeken** bij
  **Instellingen → Updates** kijkt meteen of er een nieuwe versie is.
- **De Mac-app heeft nu macOS 15 (Sequoia) of nieuwer nodig.** Heb je nog
  macOS 14? Werk je Mac dan bij via **Systeeminstellingen → Algemeen →
  Software-update**. Je administratie blijft staan.
- **Kleinere verbeteringen.** Een factuurregel staat op één rij. Een brede
  tabel scrolt binnen zijn kaart in plaats van afgeknipt te worden. Een
  foutpagina zegt in gewone woorden wat er mis is, zonder foutcode.

## 0.1.3, 4 november 2026

- **Kies het bonnetje meteen bij een nieuwe uitgave.** Je hoeft de uitgave niet
  eerst op te slaan. Het bonnetje staat nu bovenaan het formulier, want de rest
  typ je er meestal van over. Bij een bestaande uitgave staan de bonnetjes boven
  het formulier.
- **De + op je telefoon** opent nu een keuze: Factuur, Offerte, Klant of
  Uitgave, net als **Nieuw** op de computer. Eerst maakte hij alleen een
  factuur.
- **Wat is er nieuw** staat onder **Hulp**: per versie wat je ermee kunt, zoals
  deze pagina. De melding over een nieuwe versie linkt er ook naar.
- **Geen back-up kwijt in de cloud.** Werden er twee back-ups in dezelfde seconde
  naar Dropbox of WebDAV gestuurd, bijvoorbeeld als je de koppeling snel
  opnieuw maakte, dan overschreef de tweede de eerste. Nu blijven ze allebei.

## 0.1.2, 4 november 2026

- **De desktop-app werkt zichzelf bij.** Is er een nieuwe versie, dan haalt
  Huismus die op de achtergrond op. De volgende keer dat je de app opent, maakt
  hij eerst een back-up en installeert hij de nieuwe versie. Wil je niet
  wachten? Kies **Instellingen → Updates → Bijwerken**.
- **Huismus in Docker zegt het als er een nieuwe versie is**, op het overzicht
  en bij **Instellingen → Updates**. Je ziet er ook wat je moet typen om bij te
  werken. Zo werkt het: [Huismus in Docker](docker.nl.md#bijwerken).
- **Eerst een back-up, dan de nieuwe versie.** Voordat een nieuwe versie in
  Docker je administratie bijwerkt, maakt Huismus een back-up. Gaat er iets
  mis, dan heb je die nog.

## 0.1.1, 4 november 2026

- **Stap voor stap beginnen** is nu de grote knop als je Huismus voor het eerst
  opent. Importeren uit Moneybird staat ernaast.
- **Hulp voor het dagelijkse werk.** Onder Hulp lees je nu hoe je facturen,
  offertes en uitgaven maakt, hoe mailen werkt en hoe je exporteert.
- **Een back-up terugzetten is veiliger.** Huismus neemt dan nooit de geheime
  sleutels uit het back-upbestand over. Die van je eigen installatie blijven.
- **Exporteren naar een spreadsheet is veiliger.** Tekst die begint als een
  formule, zoals `=SOM(…)`, blijft in Excel of Numbers gewoon tekst.
- **Op de Mac gaan menu's weer dicht** nadat je iets gekozen hebt.

## 0.1.0, 2 november 2026

De eerste versie. Je maakt offertes, facturen en creditnota's als pdf en mailt
ze naar je klant. Je houdt je uitgaven bij, met bonnetjes. Onder **Rapporten**
zie je per jaar je omzet en hoe ver je van de KOR-grens af zit. Kom je van
Moneybird, dan neem je je hele export mee. En Huismus maakt elke dag een
back-up: zie [Back-ups](back-ups.nl.md).
