# Auditfile Financieel (XAF 4.0)

Naslag voor de auditfile die Huismus in de export zet (issue #123, `SPEC.md`
M26). Hier staat wat de Belastingdienst over het formaat publiceert, met de
bron erbij, en welke rekeningen Huismus gebruikt. **Dit is geen
boekhoudkundig of fiscaal advies.** Wat hier niet staat, beweert Huismus niet,
in de app, de hulp of de site: niet vanaf wanneer een versie verplicht is, en
niet welke pakketten een versie inlezen. Daar is geen officiële bron voor
gevonden.

Gelezen op 23 november 2026.

## 1. De bron: XAF 4.0.3

De Belastingdienst publiceert de auditfile op ODB (Ondersteuning Digitaal
Berichtenverkeer). Bij de auditfiles staat als actuele documentatie van de
Auditfile Financieel alleen versie 4.0.3:

- [XML Auditfile Financieel (XAF) 4.0.3](https://odb.belastingdienst.nl/documentatie/xml-auditfile-financieel-xaf-4-0-3/),
  met één zip:
  `https://odb.belastingdienst.nl/wp-content/uploads/2025/04/XMLAuditfile-Financieel-XAF-v-4.0.3.zip`
  (sha256 `49ba39862d10277130b170002933bfdfe804b33c145a5b4f975341c7578c9f1c`).
- [Achtergrond informatie XAF4.0](https://odb.belastingdienst.nl/auditfiles/achtergrond-informatie-xaf4-0/)
  (publicatiedatum 20-02-2025): "Deze versie is een doorontwikkeling van
  versie 3.2, die dateert uit 2014." en "Een significant verschil tussen XAF 4.0
  en XAF 3.2 is de reductie van het aantal datavelden van 250 naar 90."

Uit de zip, volgens het productoverzicht daarin (versie 4.0.3, 10-04-2025):

- `XmlAuditfileFinancieel4.0.xsd` (versie 4.0, 06-02-2025). Een kopie staat in
  `tests/fixtures/xaf/`, ongewijzigd (sha256
  `a6f35d4639deb3c4a4dc1b060cbf946558c8d3291a84ff6a75de2a0f6590dd82`). De tests
  valideren elke auditfile van Huismus ertegen.
- `XMLAuditfileFinancieelVersie_4.0_Toelichting.pdf` (29-01-2025): de uitleg
  hieronder.
- `XAF_4_0_Test_100425.XAF`: een testbestand. Het valideert tegen het XSD.

Het testbestand en het XSD gebruiken de namespace
`http://www.odb.belastingdienst.nl/Belastingdienst/BCPP/1.1/structures/XmlauditfileXAF_4.0`.
De toelichting noemt in paragraaf 3.7 een andere
(`http://www.odb.belastingdienst.nl/XAF/4.0`); Huismus volgt het XSD en het
testbestand, want daartegen wordt gevalideerd.

## 2. Wat een XAF 4.0 bevat

Uit de toelichting, paragraaf 3.2 "Structuur Auditfile Financieel" (R =
verplicht, O = facultatief):

```
Header 1..1, R
Company 1..1, R
  Street Address 0..*, O
  Customers Suppliers 0..1, O
    Customer Supplier 0..*, O
  General Ledger 0..1, O
    Ledger Account 1..*, R
  VAT Codes 0..1, O
  Periods 0..1, O
  Opening Balance 0..1, O
  Transactions 0..1, O
    Journal 0..*, O
      Transaction 0..*, O
        Transaction Line 0..*, O
          VAT 0..99, O
```

En daaronder, letterlijk:

- "Een bericht bevat informatie over 1 bedrijf (company)."
- "Een bericht bevat altijd stamgegevens (klanten/leveranciers,
  grootboekrekeningen, Btw codes, periodes)."
- "Een bericht bevat altijd een openingsbalans."
- "Een bericht bevat een of meerdere transacties. Transacties worden onder het
  betreffende journaal opgenomen. Een transactie bestaat uit een of meerdere
  transactieregels."

Verder uit de toelichting:

- **Tekenset** (3.3): UTF-8 of ISO-8859-1. Huismus schrijft UTF-8.
- **Datum** (3.5): `YYYY-MM-DD`.
- **Getallen** (3.6): "een punt als decimaal scheidingsteken.
  Duizendtal scheidingstekens (komma) en spaties zijn niet toegestaan."
  Bedragen hebben in het XSD twee decimalen (`TypeAmount2decimals`); of een
  bedrag debet of credit is, zegt een eigen veld (`amntTp`: `D` of `C`).
  Huismus schrijft daarom elk bedrag positief met de kant erbij.
- **Adres** (3.11): "Wanneer in het adres de straat en huisnummer niet
  gescheiden kunnen worden doorgegeven is het toegestaan deze gegevens in
  straatnaam te plaatsen. Het huisnummer wordt dan meegeleverd door hier NA in
  te vullen." Huismus bewaart een adresregel, geen los huisnummer, en doet dat.
- **RGS** (3.12): "Ten behoeve van koppeling met RGS is in de header van de
  auditfile het veld RGSversion opgenomen en onder het General Ledger element
  de RGScode van die is gekoppeld aan de grootboekrekening."
- **Btw-codes** (3.13): per btw-soort een id, een omschrijving en de rekeningen
  voor af te dragen en te vorderen btw. "Btw percentage en btw bedrag worden bij
  de transacties vermeld."
- **Openingsbalans** (3.15): "Een openingsbalans regel (obLine) bevat het saldo
  van de grootboekrekening op de openingsbalans." In het testbestand van de
  Belastingdienst is het totaal debet van de openingsbalans gelijk aan het
  totaal credit.

Verplicht volgens het XSD, en wat Huismus erin zet:

| Veld | Huismus |
|---|---|
| `header/fiscalYear`, `startDate`, `endDate` | het jaar, 1 januari, 31 december |
| `header/curCode` | de valuta van de instellingen (EUR) |
| `header/dateCreated` | de dag van de export |
| `header/softwareDesc`, `softwareVersion` | Huismus en zijn versie |
| `company/companyName` | de bedrijfsnaam |
| `company/taxRegistrationCountry` | het land van het bedrijf |
| `company/taxRegIdent` | het btw-nummer, leeg als het er niet is |
| `ledgerAccount/accID`, `accDesc`, `accTp` | zie sectie 3 |
| `transaction/nr`, `periodNumber`, `trDt` | volgnummer per dagboek, de maand, de datum |
| `trLine/nr`, `accID`, `docRef`, `effDate`, `amnt`, `amntTp` | per regel |

## 3. Rekeningschema

Een vast schema, met per rekening een code uit het Referentie Grootboekschema
(RGS). Bron: de definitieve versie
[RGS 3.8](https://www.referentiegrootboekschema.nl/definitieve-versie-rgs-38),
bestand `RGS 3.8-def.xlsx` (sha256
`5c47edd7a2dd23900e85f392dea9dd027ea45d44bf6973bf6400d4760e48e07a`), blad
`MKB-RGS3.8-def`. De omschrijving in de laatste kolom staat zo in dat blad.
`header/RGSVersion` is `3.8`.

| Rekening | Naam in Huismus | Soort | RGS-code | Omschrijving in RGS 3.8 |
|---|---|---|---|---|
| 0500 | Eigen vermogen | B | BEivKapOnd | Ondernemingsvermogen exclusief fiscale reserves fiscaal |
| 0510 | Privé-opnamen | B | BEivKapPro | Privé-opnamen |
| 0520 | Privé-stortingen | B | BEivKapPrs | Privé-stortingen |
| 0590 | Resultaat lopend jaar | B | BEivOreRvh | Resultaat van het boekjaar |
| 0600 en verder | de naam van de lening, langer dan een jaar | B | BLasOlsOsl | Hoofdsom overige schulden (langlopend) |
| 0600 en verder | de naam van de lening, een jaar of korter | B | BSchOvsOvs | Overige schulden |
| 0700 | Voorraad | B | BVrdHanVoo | Handelsgoederen, bruto handelsgoederen |
| 1100 | Debiteuren | B | BVorDebHad | Handelsdebiteuren nominaal |
| 1200 | Bank | B | BLimBanRba | Rekening-courant bank |
| 1201 en verder | Bank en de IBAN | B | BLimBanRba | Rekening-courant bank |
| 1290 | Beginbalans, nog in te delen | B | BVorTusTov | Tussenrekeningen overig |
| 1291 | Bankregels nog te verwerken | B | BVorTusTbt | Tussenrekeningen betalingen |
| 1510 | Btw 1a hoog tarief | B | BSchBepBtwOla | 1a. Omzetbelasting leveringen/diensten belast met hoog tarief |
| 1520 | Btw 1b laag tarief | B | BSchBepBtwOlv | 1b. Omzetbelasting leveringen/diensten belast met laag tarief |
| 1530 | Btw 2a verlegd naar jou | B | BSchBepBtwOlw | 2a. Omzetbelasting leveringen/diensten waarbij de omzetbelasting naar u is verlegd |
| 1540 | Btw 4a uit landen buiten de EU | B | BSchBepBtwOlb | 4a. Omzetbelasting leveringen/diensten uit landen buiten de EU |
| 1550 | Btw 4b uit landen binnen de EU | B | BSchBepBtwOlu | 4b. Omzetbelasting leveringen/diensten uit landen binnen EU |
| 1560 | Voorbelasting | B | BSchBepBtwVoo | 5b. Voorbelasting |
| 1590 | Btw, niet in een rubriek | B | BSchBepBtwOvm | Overige mutaties omzetbelasting |
| 1600 | Crediteuren | B | BSchCreHac | Handelscrediteuren nominaal |
| 8010 | Omzet 1a hoog tarief | P | WOmzNodOdh | 1a. Netto-omzet uit verleende diensten belast met hoog tarief |
| 8020 | Omzet 1b laag tarief | P | WOmzNodOdl | 1b. Netto-omzet uit verleende diensten belast met laag tarief |
| 8050 | Omzet 1e 0% of niet bij jou belast | P | WOmzNodOdg | 1e. Netto-omzet uit verleende diensten belast met 0% of niet bij u belast |
| 8080 | Omzet 3b binnen de EU | P | WOmzNodOdi | 3b. Netto-omzet uit verleende diensten naar landen binnen de EU |
| 8090 | Omzet, niet in een rubriek | P | WOmzNoo | Overige netto-omzet |
| 40001 en verder | de naam van de uitgavencategorie | P | de soort kosten van de categorie | zie `docs/rgs.md`, sectie 6 |
| 4980 | Rente op leningen | P | WFbeRlsRle | Rentelasten overige leningen |
| 7000 | Verandering van je voorraad | P | WKprVomVom | Voorraadmutatie inkoopwaarde handels- en productiegoederen |
| 4999 | Kosten zonder categorie | P | WBedAlkOal | Algemene kosten |

Soort: B = balans, P = winst en verlies (`accTp`). Elke uitgavencategorie
krijgt een eigen rekening, in de volgorde van de lijst. Het nummer komt van de
categorie zelf (4, dan het nummer van de categorie in vier cijfers), zodat het
over de jaren gelijk blijft (`docs/rgs.md`, sectie 3). Vóór het grootboek waren het
4001, 4002 en verder, op volgorde van de lijst: een eerdere auditfile heeft dus
andere nummers voor dezelfde categorie.
Het rekeningschema is dat van het grootboek (`huismus/ledger/`, issue #397);
eigen vermogen, privé-opnamen, privé-stortingen, resultaat lopend jaar en
crediteuren staan erin, nog zonder boekingen (`docs/rgs.md`). De RGS-code van een
categorie kies je zelf uit een vaste lijst ("Soort kosten"); kies je niets, dan
stelt Huismus er een voor bij de naam (`docs/rgs.md`, sectie 6; product-owner-agent
2026-11-29, dat verving "allemaal Algemene kosten" van 2026-11-23). "Kosten zonder
categorie" blijft Algemene kosten.

Welke omzet en btw in welke rubriek vallen, volgt het btw-aangifterapport
(`huismus/reports/vat_return.py`, bron `docs/belastingregels.md`, "Rubrieken
in detail"). Wat dat rapport onder "Niet meegeteld" zet (een factuur met
KOR-tekst, een import zonder btw per tarief, een ander tarief, btw verlegd naar
een klant buiten de EU of zonder land), staat op "Omzet, niet in een rubriek"
en "Btw, niet in een rubriek".

## 4. Wat Huismus boekt

Huismus slaat geen boekingen op. Bij elke export leidt hij ze af uit wat vastligt
(product-owner-agent 2026-11-13), in het grootboek (`huismus/ledger/journal.py`,
issue #397), waar ook de winst-en-verliesrekening uit leest. Bedragen komen uit de opgeslagen totalen en
de opgeslagen btw per tarief van een uitgegeven document (harde regel 4), en
uit de bedragen van een uitgave zoals de gebruiker ze invoerde (harde regel 7).

| Dagboek | Wat | Debet | Credit |
|---|---|---|---|
| Verkoop (`VK`) | factuur, op de factuurdatum | Debiteuren: totaal incl. btw | Omzet en btw per rubriek |
| Verkoop (`VK`) | creditnota | andersom | |
| Bank (`BNK`) | betaling, op de betaaldatum | Bank, of "Bankregels nog te verwerken" als hij van een bankregel komt | Debiteuren |
| Inkoop (`IK`) | uitgave, op de datum van de uitgave | Kosten per categorie, voorbelasting | Bank, of "Bankregels nog te verwerken" als hij van een bankregel komt: het bruto bedrag |
| Bank (`BNK`) | uitgave waarvan de bankregel op een andere dag staat, op de dag van die regel | Crediteuren: daar stond hij sinds de datum van de uitgave (#110) | "Bankregels nog te verwerken" |
| Bank (`BNK`) | bankregel van een afschrift, op de boekdatum | Bank van die IBAN (bij geld erin) | "Bankregels nog te verwerken" (andersom bij geld eruit) |
| Bank (`BNK`) | bankregel van een lening, op de boekdatum (#110) | Bank van die IBAN (geleend geld) | de lening; bij een aflossing andersom, met de rente op "Rente op leningen" |
| Memoriaal (`MEM`) | btw die je betaalde zonder afschrift, op de dag die je invult (#110) | "Btw betaald en teruggekregen" | Bank, of Privé-stortingen |
| Memoriaal (`MEM`) | voorraad, op 31 december (#110) | Voorraad (bij meer voorraad) | "Verandering van je voorraad" |
| Bank (`BNK`) | beginsaldo van het eerste afschrift van een IBAN, op de begindatum | Bank van die IBAN | "Beginbalans, nog in te delen" |

Zo staat elke regel van een afschrift precies één keer op de bank van zijn
IBAN, en is die rekening het saldo van het afschrift (#397, deel 3).
"Bankregels nog te verwerken" loopt op nul voor een regel waarvan Huismus de
betaling of uitgave kent; wat er overblijft, is een regel die nog niemand boekte
(overgeslagen of niet herkend, vaak privé: #160) of het verschil tussen een
uitgave en zijn bankregel. Een betaling of uitgave zonder bankregel staat op
"Bank" zonder IBAN.

Bij een uitgave met btw verlegd (2a, 4a, 4b) boekt Huismus de btw twee keer,
zoals het btw-aangifterapport hem telt: als voorbelasting (debet) en als af te
dragen btw in de rubriek (credit). De kosten zijn dan het bruto bedrag.

Met de KOR, of zonder btw om een andere reden, telt de btw op uitgaven nergens
(harde regel 7): de kosten zijn bruto en er is geen voorbelasting. Dat geldt dan
voor elk jaar, net als in het jaaroverzicht en het btw-aangifterapport.

Wat niet in een rubriek valt, maakt de boeking toch sluitend:

- Een factuur zonder btw per tarief zet zijn omzet op "Omzet, niet in een
  rubriek" en de rest van het totaal op "Btw, niet in een rubriek". Zo ook een
  import waarvan het totaal één cent afwijkt van subtotaal plus btw (een
  afronding van het pakket waar hij vandaan kwam): dat verschil staat daar.
- Een uitgave waarvan de regels samen minder zijn dan het bedrag: het verschil
  staat op "Kosten zonder categorie", met de omschrijving "Bedrag zonder
  uitgaveregel". Het jaaroverzicht telt het bedrag van de uitgave, dus de kosten
  blijven gelijk.

Een rij in rubriek 3b staat op de factuurdatum. Het btw-aangifterapport telt
hem op de leverdatum als die er is; valt die in een ander jaar, dan staat de
rij in de auditfile in een ander jaar dan in het rapport.

De stamgegevens (je bedrijf, je klanten als relatie) zijn zoals ze nu zijn,
net als in `klanten.csv`. De omschrijving van een boeking noemt de klant zoals
op het document (de snapshot).

De openingsbalans op 1 januari: per klant wat er openstond, uit alle facturen,
creditnota's en betalingen van vóór dat jaar, op Debiteuren; de bank van elke
IBAN en "Bankregels nog te verwerken" zoals ze eindigden op 31 december ervoor;
alles tegenover "Beginbalans, nog in te delen". Het totaal van Debiteuren is
het eindsaldo van Debiteuren in de auditfile van het jaar ervoor.

Heeft de gebruiker een beginbalans ingevuld (#110), dan opent elk jaar vanaf het
jaar van die dag met de hele balans: alle balansrekeningen, tegenover Eigen vermogen (0500).
Begint de balans in de loop van een jaar, dan opent dat jaar met wat het grootboek
toen had, en staat de beginbalans er op die dag als boeking in het memoriaal.

## 5. Wat er niet in staat

Eigen vermogen, zolang de gebruiker geen beginbalans invulde (#110). Het
banksaldo staat er wel in voor elke rekening waarvan je afschriften inlas (#397);
zonder afschriften niet. Een
uitgave zonder bankregel staat tegenover Bank, of tegenover Privé-stortingen als de
gebruiker zegt dat die privé betaald is. Investeringen (#124) staan erin: de
aanschaf op de rekening van de soort, de afschrijving per maand in het memoriaal
(MEM), en beide in de beginbalans (`docs/rgs.md`, sectie 7).
