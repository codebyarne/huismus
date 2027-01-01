# Voor je boekhouder

Werkt er een boekhouder met je mee, bijvoorbeeld voor je aangifte
inkomstenbelasting? Dan geef je je boekhouder bestanden uit Huismus. Huismus
heeft één gebruiker, dus je boekhouder logt niet zelf in, maar werkt met wat
jij downloadt.

## Wat je meegeeft

- **De export**: één ZIP met je facturen, creditnota's, offertes, klanten en
  uitgaven als CSV, met elke pdf en elk bonnetje erbij. Open
  **Instellingen → Exporteren**, kies het jaar en klik op **ZIP downloaden**.
  Zie [Exporteren](exporteren.nl.md).
- **Het jaaroverzicht**: je omzet, je kosten en wat je overhoudt, ook per
  kwartaal. Open **Rapporten → Jaaroverzicht**, kies het jaar en klik op
  **CSV downloaden**.
- **De winst-en-verliesrekening**: je omzet, je bedrijfskosten per categorie
  en je winst, zoals een boekhouder hem kent. Open **Rapporten → Winst en
  verlies**, kies het jaar en klik op **Pdf downloaden** of **CSV
  downloaden**. Heb je een [investering](uitgaven.nl.md#investeringen), dan
  staat wat in dat jaar valt onder **Afschrijvingen**. Rente op een
  [lening](#leningen) en een verandering van je [voorraad](#voorraad) staan er
  apart in. De andere uitgaven staan onder bedrijfskosten, in je eigen
  categorieën.
- **De jaarrekening**: je balans en je winst-en-verliesrekening in één pdf.
  Zie [De balans en de jaarrekening](#de-balans-en-de-jaarrekening).
- **De btw-aangifte**, als je btw rekent: de bedragen per rubriek. Open
  **Rapporten → Btw-aangifte**, kies de periode en klik op **CSV downloaden**.
  Zie [Kleineondernemersregeling (KOR) en btw](kor-en-btw.nl.md#btw-aangifte).

De pdf's in de export zijn dezelfde als die je klant kreeg. Bij elke uitgave
zit het bonnetje, met het nummer van de uitgave ervoor.

## De balans en de jaarrekening

Op je balans staat wat je bedrijf bezit en wat het schuldig is, op 1 januari
en op 31 december. Open **Rapporten → Balans**.

De eerste keer vul je je **beginbalans** in. Dat doe je één keer:

1. Klik op **Beginbalans invullen**.
2. Kies de dag waarop je balans begint. Huismus stelt de eerste dag van je
   eerste bankafschrift voor.
3. Kijk na wat er op je bank stond en welke btw je nog moest betalen. Je open
   facturen, uitgaven en investeringen weet Huismus al.
4. Klik op **Opslaan**.

Huismus rekent zelf uit wat je ondernemingsvermogen is. Klopt er later iets
niet, dan wijzig je de beginbalans onder aan de pagina **Balans**.

Klik op **Jaarrekening (pdf)** voor de balans en de winst-en-verliesrekening
in één bestand. Verander je daarna nog iets in dat jaar, dan verandert de
balans mee. Daarom staat op de pdf wanneer je hem maakte.

Staat er iets bij **Bankregels nog te verwerken**? Verwerk die regels dan op
**Bank**. Betaalde je btw? Klik bij die regel op
[**Btw**](bankafschrift.nl.md#wat-huismus-doet). Past een
betaling bij je aangifte, dan stelt Huismus dat zelf voor. Lees je geen
afschriften in, of betaalde je vanaf een privérekening? Vul de betaling dan in
bij **Rapporten → Btw-aangifte**, onder **Betaling**.

### Leningen

Leende je geld voor je bedrijf? Klik onder je balans bij **Leningen** op
**Toevoegen**. Had je de lening al toen je balans begon, vul dan in wat je toen
nog moest aflossen.

Het geld dat binnenkomt en wat je aflost, boek je op **Bank**. Klik bij de regel
op **Verwerken** en dan op **Lening**. Bij een aflossing vul je in welk deel
rente is. De rente komt in **Winst en verlies**, de rest gaat van je schuld af.

### Voorraad

Verkoop je spullen? Tel dan aan het eind van het jaar wat je nog hebt liggen en
klik onder je balans bij **Voorraad** op **Invullen**. Reken met wat je ervoor
betaalde, zonder btw als je btw aftrekt. Heb je meer liggen dan op 1 januari, dan gaat het verschil van je
kosten af.

### Een jaar afsluiten

Is het jaar voorbij, klik dan onder je balans op **Afsluiten**. Huismus laat
zien wat er nog open staat, zoals bankregels, concepten en uitgaven zonder
bonnetje. Je kunt ook afsluiten als nog niet alles klaar is.

Verander je daarna een uitgave, een factuur of je balans van dat jaar, dan zegt
Huismus het voordat je opslaat. Opslaan mag gewoon. Op **Balans** zie je wat er
anders is dan toen je afsloot. Met **Heropenen** maak je het afsluiten
ongedaan.

## De auditfile

In de export zit per jaar een auditfile (XAF 4.0), het bestand dat veel
boekhoudprogramma's inlezen. Wat erin staat en wat niet, lees je bij
[Exporteren](exporteren.nl.md#de-auditfile). Wat Huismus verder kan en wat
later komt, lees je op [mijnhuismus.nl/functies](https://mijnhuismus.nl/functies/).
