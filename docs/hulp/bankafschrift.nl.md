# Bankafschrift inlezen

Download het afschrift van je bankrekening en lees het in Huismus in. Huismus
koppelt wat erbij komt aan je facturen en wat eraf gaat aan je uitgaven. Wat
zeker is, boekt Huismus zelf.
Je bankgegevens blijven op je eigen computer: Huismus maakt geen verbinding
met je bank.

## Zo lees je een afschrift in

1. Download bij je bank een afschrift als **CAMT.053** of **MT940**. Heb je
   een particuliere rekening bij ING, dan download je de **kommagescheiden
   CSV**. Hieronder staat per bank waar dat zit.
2. Ga in Huismus naar **Bank**.
3. Sleep het bestand naar het vak, of klik op **Bestand kiezen**. Een zip
   met meer afschriften kan ook.
4. Klik op **Inlezen**.

Kies bij je bank de periode sinds de vorige keer. Overlapt die met een
afschrift dat je al inlas, dan is dat geen probleem: hetzelfde afschrift
nog een keer inlezen verandert niets.

## Wat Huismus doet

Elke bijschrijving legt Huismus naast je facturen die nog openstaan. Elke
afschrijving legt Huismus naast je uitgaven die nog geen bankregel hebben.

Bovenaan zie je wat er in het afschrift stond: hoeveel betalingen, hoeveel
daarvan bij je administratie horen, wat er bij kwam en wat er af ging.
Daaronder drie delen, die je elk in- en uitklapt. Bij en af staan door
elkaar, op datum, zoals op je afschrift.

Een regel die op je wacht, heeft één knop: **Verwerken**. Klik erop en je
ziet wat je kunt doen: een factuur of uitgave kiezen, **Privé**,
**Btw**, **Lening** of **Overslaan**. Stelt Huismus iets voor, dan klik je op **Bevestigen**. De
rest staat dan onder **Meer**.

- **Te doen.** Past er een factuur, maar niet zeker? Bijvoorbeeld het nummer
  klopt maar het bedrag niet, of het bedrag en de naam kloppen maar er staat
  geen nummer bij. Dan stelt Huismus die factuur voor. Klik op
  **Bevestigen**, of kies onder **Meer** een andere factuur. Passen er meer
  facturen? Klik dan op **Verwerken**, kies er zelf een en klik op
  **Boeken**. Of klik op **Overslaan**.
- **Geboekt.** Staat het factuurnummer in de omschrijving en is het bedrag
  precies wat er openstaat? Dan boekt Huismus de betaling zelf. Had je de
  betaling al zelf geregistreerd, dan staat er "stond al geboekt" en boekt
  Huismus hem niet nog een keer.
- **Niet herkend.** Past er geen enkele factuur of uitgave? Dit deel staat
  dicht: je hoeft er niets mee. Wil je er toch iets mee? Klap het open en
  klik bij die regel op **Verwerken**. Geld voor jezelf, of van jezelf? Klik
  op **Privé** (zie hieronder). Een betaling van een klant? Kies de factuur.
  Zakelijk iets betaald, maar staat de uitgave nog niet in Huismus? Klik op
  **Uitgave maken** (zie hieronder). Met **Alles**, **Bij** en **Af** zie je
  één kant.

**Privé.** Haal je geld van de zakelijke rekening voor jezelf, of stop je geld
van jezelf in de zaak? Klik dan bij die regel op **Privé**. Huismus boekt een
afschrijving als privé-opname en een bijschrijving als privéstorting. Dat telt
niet als omzet of kosten. Je boekhouder ziet het in de auditfile. Vergist?
Klik onder **Geboekt** op **Terugdraaien**. Sloeg je zo'n regel eerder over?
Onder **Overgeslagen** staat ook **Privé**.

**Btw.** Betaalde je btw aan de Belastingdienst, of kreeg je btw terug? Klik
dan bij die regel op **Btw**. Huismus verwerkt het bedrag dan in **Btw te
betalen** op je [balans](boekhouder.nl.md#de-balans-en-de-jaarrekening).
Scheelt het minder dan € 6 met wat Huismus voor die periode telde? Dan boekt
Huismus het verschil als **Afronding btw**. Je ziet de knop als je btw rekent
of dat eerder deed, en niet bij een privérekening.

Past een betaling aan de Belastingdienst bij een aangifte? Dan staat de regel bij
**Te doen**, met die aangifte erbij. Klik op **Bevestigen** als het klopt.

**Lening.** Leende je geld voor je bedrijf, of los je af? Klik bij die regel op
**Lening**. Bij een aflossing vul je in welk deel rente is. Zie
[Leningen](boekhouder.nl.md#leningen).

Geld tussen twee rekeningen van je zaak, zoals naar een zakelijke
spaarrekening, boekt Huismus nog niet. Sla die regel over.

**Privérekening.** Heb je naast de rekening van je zaak een eigen rekening, en
betaalt een klant daar soms op, of betaal je er iets voor je zaak van? Lees dat afschrift dan ook in en klik bij het saldo van
die rekening op **Privérekening?** en vink aan dat het je eigen rekening is,
niet die van je zaak. Huismus toont van die rekening alleen nog
wat bij een open factuur of uitgave past, en dat bevestig je zoals altijd. De
factuur staat dan op Privé ontvangen, de uitgave op Privé betaald. De andere
regels laat Huismus buiten je boekhouding en buiten het saldo van je zaak. Zet
je het vinkje later uit, dan staan alle regels weer op Bank. Ook de rekening op je
facturen kan een privérekening zijn: dan boekt Huismus betalingen van klanten
erop als Privé ontvangen. Heb je helemaal geen zakelijke rekening, dan
[stel je dat in één keer in](uitgaven.nl.md).

Wat onder **Te doen** staat, blijft op de pagina, ook als je later terugkomt.
Op het overzicht staat het bovenaan bij **Te doen**.

## Afschrijvingen en je uitgaven

Huismus kijkt bij een afschrijving naar je uitgaven die nog geen bankregel
hebben, met precies hetzelfde bedrag (met btw, tot op de cent). Alleen
uitgaven van 45 dagen voor tot 7 dagen na de datum op je afschrift tellen
mee.

- **Geboekt.** Is er precies één zo'n uitgave, past de naam van de
  leverancier en liggen de datums hooguit 7 dagen uit elkaar? Dan koppelt
  Huismus de afschrijving zelf aan die uitgave.
- **Te doen, met een voorstel.** Past de naam, maar betaalde je de rekening
  later? Of kloppen bedrag en datum, maar geeft de bank een andere naam, zoals
  bij pinnen? Dan stelt Huismus die uitgave voor. Klik op **Bevestigen**, of
  kies onder **Meer** een andere uitgave.
- **Te doen, zelf kiezen.** Is er een uitgave met hetzelfde bedrag, maar past
  verder niets? Dan staat ze bovenaan de keuzelijst. Is het die? Klik op
  **Boeken**. Zo maak je geen tweede uitgave voor hetzelfde bonnetje.

Alleen het bedrag is voor Huismus nooit genoeg. En Huismus maakt nooit zelf
een uitgave.

### Een uitgave maken van een afschrijving

Klik op **Uitgave maken**. Je krijgt een nieuwe uitgave met de datum, de
naam, de omschrijving en het bedrag van je bank. Vul de categorie aan, en
zonder de kleineondernemersregeling (KOR) de btw en het tarief: die kent de
bank niet. Voeg het bonnetje
toe, nu of later. Klik op **Opslaan**: je bent terug op **Bank** en de
afschrijving staat bij **Geboekt**.

Op de pagina van de uitgave staat daarna "Afgeschreven op …", met de naam
uit je afschrift.

Is een afschrijving geen uitgave? Is het geld voor jezelf, klik dan op
**Privé**. Anders laat je hem staan onder **Niet herkend**, of klik je op
**Overslaan**.

## Eén overboeking voor meer facturen

Betaalt een klant twee of meer facturen in één keer? Noemt de omschrijving die
facturen en klopt het bedrag precies met wat er samen openstaat, dan boekt
Huismus het zelf: elke factuur krijgt een eigen betaling.

Klopt het bedrag niet, of noemt de klant de nummers niet, dan kies je ze zelf.
Klik bij de regel op **Verwerken** en dan op **Meer facturen tegelijk**. Vink de
facturen aan en klik op **Boeken op deze facturen**. Elke factuur krijgt eerst
wat erop openstaat, de oudste eerst. Is het bedrag te klein, dan blijft de rest
open op de laatste. Is het te groot, dan gaat het meer naar de nieuwste.

**Terugdraaien** haalt de betalingen van alle facturen van die overboeking weg,
ook als je het doet op de pagina van één factuur. Daar zie je bij de betaling
met welke facturen hij samen binnenkwam.

## Je saldo

Elk afschrift zegt wat er aan het begin en aan het eind op je rekening stond.
Huismus neemt dat over. Bovenaan **Bank** zie je het laatste saldo: **Saldo
op** met de datum van het afschrift. Heb je meer rekeningen, dan krijgt elke
rekening een eigen vak. Je hoeft zelf niets in te vullen.

Begint een afschrift met een ander saldo dan het vorige eindigde? Dan mist er
een afschrift. Huismus zegt tussen welke dagen. Lees dat afschrift ook in, dan
verdwijnt de melding.

Het saldo is altijd het bedrag dat je bank op het afschrift zette. Huismus
kijkt wel of de regels van elk afschrift optellen tot dat saldo. Zo niet, dan
zegt hij bij welk afschrift het begint, met een link ernaartoe. Meestal staat er
dan een betaling in een andere munt of een terugboeking in: die leest Huismus
niet als regel. Mist er een afschrift, dan zegt Huismus alleen dat.

## Terugdraaien

Klopt een betaling toch niet? Klik op **Terugdraaien**, op de pagina van het
afschrift of op de factuur zelf. De betaling verdwijnt en de regel staat weer
bij **Te doen**. Een betaling die je zelf had geregistreerd, draait
Huismus nooit terug.

Bij een afschrijving kan het ook, op **Bank** of op de pagina van de uitgave.
Dan gaat alleen de koppeling weg: de uitgave blijft staan. Verwijder je een
uitgave met een afschrijving, dan staat die afschrijving weer op **Bank**.

Een regel die je oversloeg, vind je onder **Overgeslagen**. Met
**Terugzetten** staat hij weer op de pagina.

**Contant geld.** Contant geld staat niet op je afschrift. Betaalde een klant
contant en hield je het geld zelf? Kies bij **Betaling registreren** **Privé
ontvangen**. Betaalde je iets voor de zaak contant? Maak een uitgave met het
bonnetje en vink **Privé betaald** aan. Pinde je geld van de zakelijke
rekening, of stortte je contant geld erop? Klik bij die regel op **Privé**.

Las je een afschrift in voordat Huismus afschrijvingen kende? Lees hetzelfde
bestand dan nog een keer in. Huismus voegt alleen de afschrijvingen toe.

Huismus bewaart elk afschrift dat je inleest. Het gaat mee in je back-ups.

## Waar je het afschrift vindt

Zo heet het bij de banken zelf (nagekeken op 20 november 2026). Kies
**CAMT.053** als je bank het heeft, anders **MT940**.

- **ING:** bij een zakelijke rekening, in Mijn ING Zakelijk: kies CAMT.053.
  Een particuliere rekening geeft geen CAMT.053: kies in Mijn ING dan de
  kommagescheiden CSV. Open het bestand niet eerst in Excel; lees het in zoals
  je het downloadde.
- **Rabobank:** **Transacties downloaden** › je rekening › kies het
  downloadformaat CAMT.053 en de periode › **Downloaden**. "Vanaf de laatste
  download" kan ook.
- **ABN AMRO:** **Zelf regelen** › **Bij- en afschrijvingen downloaden** ›
  rekening › periode › CAMT.053. In de app: Profiel › Rekeningen en betalen ›
  Afschriften en jaaroverzicht.
- **bunq:** Profiel › Accounting › **Export Statement**, en kies MT940. bunq
  heeft geen CAMT.053.
- **Knab, Triodos:** download de transacties als CAMT.053.
- **SNS, ASN, RegioBank:** **transacties downloaden** (RegioBank: **Bij- en
  afschrijvingen downloaden**) › CAMT.053 › **Downloaden**. Je krijgt een zip;
  uitpakken is niet nodig.
- **Revolut Business:** Statements › Account statement › kies je
  euro-rekening, de periode en XML (CAMT.053) › **Generate**.

Huismus leest alleen bedragen in euro's. Geeft je bank voor een particuliere
rekening geen CAMT.053 of MT940, en is het geen ING? Registreer betalingen van
klanten dan zelf op de factuur.
