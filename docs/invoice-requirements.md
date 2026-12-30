# Factuureisen

Dit document verzamelt de wettelijke factuureisen zoals de Belastingdienst
die publiceert, als referentie voor wie aan de PDF-template of
factuurformulieren in deze codebase werkt. **Dit is geen boekhoudkundig of
fiscaal advies.** Controleer bij twijfel de bronpagina's zelf of raadpleeg
een boekhouder — regels kunnen wijzigen na het schrijven van dit document
(25 september 2026). De lijst met verplichte gegevens, de verzendtermijn en
de grens van de vereenvoudigde factuur zijn opnieuw nagekeken op 22 november
2026.

Zie CLAUDE.md: juridische claims horen hier en in instelbare tekstvelden
thuis, nooit hardcoded in code of UI-tekst.

## Verplichte gegevens op een factuur

Bron: [Aan welke eisen moeten facturen voldoen voor uw btw-administratie?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/factuureisen/factuureisen)
(Belastingdienst)

- Uw volledige naam en die van uw afnemer.
- Uw volledige adres en dat van uw afnemer.
- Uw btw-identificatienummer. "Dit is het nummer met 'NL' ervoor."
- Als u bij de KVK bent ingeschreven: uw KVK-nummer.
- De datum waarop de factuur is uitgereikt.
- Een factuurnummer. Letterlijk: "Gebruik opeenvolgende nummers voor uw
  facturen, met 1 of meer reeksen. Elk factuurnummer mag maar 1 keer
  voorkomen." (nagekeken 13 november 2026). Waar een reeks bij hoort
  (vestiging, afdeling, apparaat) zegt de pagina niet.
- Bij goederen: wat voor goederen u hebt geleverd en hoeveel.
- Bij diensten: wat voor diensten u hebt geleverd en de omvang ervan.
- De datum waarop de goederen of diensten zijn geleverd, "of de datum van een
  vooruitbetaling" (nagekeken 22 november 2026).
- Het bedrag dat u in rekening brengt, exclusief btw.
- Het btw-tarief dat van toepassing is.
- Het btw-bedrag.

Op dezelfde pagina (nagekeken 28 november 2026): "Vermeld ook de
eenheidsprijs, als dit van toepassing is." En: "Levert u goederen of
diensten met verschillende btw-tarieven? Vermeld dan de aparte bedragen."
Of die eenheidsprijs exclusief btw moet zijn, zegt de pagina niet (Bron
ontbreekt). Huismus zegt er daarom niets over. Met "Prijzen inclusief btw"
(#362) staan op de pdf de prijzen per regel inclusief btw, met de kop
"Bedrag incl. btw", en daaronder blijven het bedrag exclusief btw, het
tarief en het btw-bedrag per tarief staan.

### Vereenvoudigde factuur

Voor bedragen tot en met €100 (inclusief btw) gelden minder eisen. Zie
[Vereenvoudigde factuur](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/factuureisen/aangepaste_regels_facturen/vereenvoudigde_factuur)
(Belastingdienst). Huismus past dit niet automatisch toe — elke factuur
gebruikt dezelfde volledige indeling, ongeacht bedrag.

### Verzendtermijn

Bron: [Facturen maken voor uw btw-administratie](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/)
(Belastingdienst).

> U verstuurt de factuur uiterlijk op de 15e dag van de maand die volgt op
> de maand waarin u hebt geleverd.

## KOR (kleineondernemersregeling)

Bron: [Wat betekent meedoen met de kleineondernemersregeling?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/kleineondernemersregeling/wat-betekent-meedoen-met-de-kleineondernemersregeling/)
(Belastingdienst).

- Met KOR bent u niet verplicht facturen te sturen voor de btw
  ("U hoeft zelfs helemaal geen facturen te versturen voor de btw"), maar
  Huismus stuurt ze altijd — dat is de kern van het product.
- Als u wel factureert: "U vermeldt geen btw op uw facturen", en de
  factuur moet aangeven dat een vrijstelling van toepassing is.
- De Belastingdienst schrijft geen exacte wettelijke formulering voor. In
  de praktijk wordt vaak een tekst als "Factuur vrijgesteld van
  omzetbelasting op grond van artikel 25 Wet OB" gebruikt — Huismus
  hardcodet dit niet: `kor_text` in Instellingen is vrij invulbaar, precies
  om dit soort formuleringen aanpasbaar te houden zonder een codewijziging.

## Betaalgegevens op de factuur (geen wettelijke eis)

Geen eis van de Belastingdienst: dit gaat over hoe je klant makkelijk
betaalt. Huismus zet de QR-code met IBAN en bedrag (EPC-QR) op elke nieuwe
factuur (SPEC.md M37).

Bron: [EPC069-12 v3.0, Quick Response Code: Guidelines to Enable the Data
Capture for the Initiation of a SEPA Credit Transfer](https://www.europeanpaymentscouncil.eu/sites/default/files/kb/file/2022-09/EPC069-12%20v3.0%20Quick%20Response%20Code%20-%20Guidelines%20to%20Enable%20the%20Data%20Capture%20for%20the%20Initiation%20of%20an%20SCT_0.pdf)
(European Payments Council, 13 september 2022; gelezen 2026-11-29).

- De velden, één per regel: `BCD`, versie `002`, tekenset `1` (UTF-8),
  `SCT`, BIC (in versie 2 binnen de EER niet verplicht), naam (max. 70),
  IBAN, bedrag (`EUR` en 0.01 tot 999999999.99), doel, gestructureerd
  kenmerk óf vrije omschrijving (max. 140), info. Hoogstens 331 bytes,
  foutcorrectie M.
- Bedoeld voor een factuur waarop dezelfde gegevens ook als tekst staan.
- > "it is optional for PSPs adhering to the SCT scheme to implement this
  > feature and offer it to their customers."
  Niet elke bankapp leest hem dus.

Bron: [QR codes for P2P payments](https://www.betaalvereniging.nl/en/knowledge-base/p2p-payments/qr-codes-for-payments/)
(Betaalvereniging Nederland; gelezen 2026-11-29).

> "A public standard from the EPC for SEPA transfers has long been in place
> for embedding payment details in a QR code. [...] This standard is used,
> among other things, for requests-to-pay and invoices."

## E-factuur (UBL)

Een e-factuur is dezelfde factuur als gegevens die een boekhoudpakket zelf
inleest (issue #169, SPEC.md M39). Huismus maakt hem lokaal, als bestand bij
de pdf; versturen via Peppol doet Huismus niet (SPEC.md sectie 1).

### Mag een factuur digitaal?

Bron: [Facturen maken voor uw btw-administratie](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/facturen_maken)
(Belastingdienst, gewijzigd 2025-03-20; gelezen 2026-11-29).

> "U bepaalt zelf of u uw facturen op papier of digitaal verstuurt. Een
> digitale factuur moet voldoen aan een extra voorwaarde: uw afnemer moet
> ermee akkoord gaan dat u digitaal factureert. Ook moet u zekerheid kunnen
> geven over de echtheid van herkomst, de inhoud en de leesbaarheid van de
> digitale factuur. U bepaalt zelf hoe u dat doet."

Bron: Uw facturen bewaren (Belastingdienst, gewijzigd 2025-07-16; gelezen
2026-11-29): "U bewaart de facturen in de vorm waarin u ze hebt verstuurd of
ontvangen. Digitale facturen drukt u dus niet af, maar slaat u digitaal op."
Huismus maakt de e-factuur elke keer opnieuw uit de snapshot van het
uitgegeven document, dus altijd dezelfde inhoud; de mail bewaart naam en
sha256 van elke bijlage (`EmailLog`).

### Verplicht in de toekomst (nog niet vastgesteld)

Bron: [E-invoicing mandatory for business-to-business transactions](https://business.gov.nl/amendments/e-invoicing-mandatory-for-business-to-business-transactions/)
(Business.gov.nl, RVO, 2026-10-23; gelezen 2026-11-29).

> "The e-invoicing requirement for business transactions within the
> Netherlands is expected to come into force on 1 July 2030. [...] The Dutch
> rules for domestic transactions are not yet final."

> "Do you take part in the small businesses scheme (KOR)? If so, the
> government intends to exempt you from the obligation to send e-invoices
> [...] for business transactions within the Netherlands."

Huismus zegt hier in de app niets over: de regels zijn nog niet vastgesteld.

### Welke versie: SI-UBL 2.0

Bron: [peppolautoriteit-nl/validation](https://github.com/peppolautoriteit-nl/validation)
(Nederlandse Peppol Autoriteit, voorheen Stichting Simplerinvoicing; release
2026-05-21, "This release will be in effect as of August 17, 2026"; MIT;
gelezen 2026-11-29).

> "SI-UBL 2.0 Invoice and CreditNote (2.0.3.13)"
>
> "This is the version of SI-UBL that is based on the NLCIUS 1.0.3, which is
> a CIUS on the European Norm (EN-16931) and adds Dutch country-specific
> rules."

De validatie van die repository (`xsl/si-ubl-2.0.xsl`, met de CEN-regels
1.3.16 erin) staat ongewijzigd in `tests/fixtures/ubl/`; elke test van de
e-factuur keurt het bestand daarmee.

### Wat de regels vragen

Letterlijk uit `schematron/si-ubl-2.0.sch` en
`schematron/si-ubl-2.0/si-ubl-2.0-nlcius.sch` van dezelfde release. "Fatal"
betekent: het pakket van de klant weigert de factuur.

- **CustomizationID** (SI-V20-INV-R000): begint met
  `urn:cen.eu:en16931:2017#compliant#urn:fdc:nen.nl:nlcius:v1.0`. De
  ProfileID wordt niet gecontroleerd ("BR-NL-23 skipped"); de officiële
  testset gebruikt `urn:fdc:peppol.eu:2017:poacc:billing:01:1.0`, Huismus ook.
- **BR-NL-1:** "For suppliers in the Netherlands the supplier MUST provide
  either a KVK or OIN number for its legal entity identifier
  (cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:CompanyID
  with schemeID 0106 or 0190)"
- **BR-NL-2:** "For suppliers in the Netherlands, the invoice MUST contain
  either the buyer reference (cbc:BuyerReference) or the order reference
  (cac:OrderReference/cbc:ID)"
- **BR-NL-3:** "For suppliers in the Netherlands the supplier's address [...]
  MUST contain street name (cbc:StreetName), city (cbc:CityName) and postal
  zone (cbc:PostalZone)"
- **BR-NL-4:** "For suppliers in the Netherlands, if the customer is in the
  Netherlands, the customer address [...] MUST contain the street name
  (cbc:StreetName), the city (cbc:CityName) and the postal zone
  (cbc:PostalZone)"
- **BR-NL-8:** "If the invoice type code (cbc:InvoiceTypeCode) is 381, the
  document MUST use the CreditNote scheme". Een creditnota is dus een UBL
  `CreditNote` met code 381.
- **BR-NL-10:** "if the customer is in the Netherlands, the customer's legal
  entity identifier [...] MUST be either a KVK (schemeID=0106) or OIN number
  (schemeID=0190)". Zonder KvK-nummer van de klant laat Huismus het veld weg
  (de testset heeft daar een goedgekeurd voorbeeld van).
- **BR-NL-11** en **BR-NL-12:** een betaalwijze is verplicht, met code 30,
  48, 49, 57, 58 of 59. Huismus gebruikt 58 (SEPA-overboeking) met de IBAN.
- **BR-NL-35** (waarschuwing): "The use of a tax exemption reason code [...]
  is not recommended". Een vrijstelling krijgt daarom alleen een
  reden als tekst (BT-120).

Uit EN 16931 (CEN-regels 1.3.16, in dezelfde validatie):

- **BR-E-10:** "A VAT breakdown (BG-23) with VAT Category code (BT-118)
  "Exempt from VAT" shall have a VAT exemption reason code (BT-121) or a VAT
  exemption reason text (BT-120)."
- **BR-E-02:** een regel met "Exempt from VAT" vraagt "the Seller VAT
  Identifier (BT-31), the Seller tax registration identifier (BT-32) and/or
  the Seller tax representative VAT identifier (BT-63)". Hetzelfde vragen
  BR-Z-02 (0%), BR-AE-02 (verlegd, ook het btw- of KvK-nummer van de klant)
  en BR-IC-02 (verlegd naar een ander EU-land, ook het btw-nummer van de
  klant).
- **BR-IC-11:** bij een intracommunautaire levering is de leverdatum (BT-72)
  of de factuurperiode verplicht.
- **BR-CO-17:** "VAT category tax amount (BT-117) = VAT category taxable
  amount (BT-116) x (VAT category rate (BT-119) / 100), rounded to two
  decimals." De btw per tarief komt uit de ene totalenfunctie
  (`documents.totals`), half naar boven afgerond.
- **BR-27:** "The Item net price (BT-146) shall NOT be negative." Een regel
  met een negatieve prijs (een korting) krijgt een negatief aantal.

### De KOR en geen btw in de e-factuur

Bron: [U maakt gebruik van de kleineondernemersregeling](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/factuureisen/aangepaste_regels_facturen/u_maakt_gebruik_van_de_kleineondernemersregeling)
(Belastingdienst, gewijzigd 2023-05-09; gelezen 2026-11-29).

> "Als u hebt gekozen voor de kleineondernemersregeling, dan levert u
> vrijgestelde goederen of diensten. [...] U zet geen btw op de factuur."

Een regel zonder btw onder de KOR, of zonder btw om een andere reden (SPEC.md
M24), krijgt daarom de categorie E ("Exempt from VAT"), met als reden de
tekst die onder de factuur staat (de snapshot van de KOR-tekst of de tekst
bij geen btw). Geen bron gevonden: dat NLCIUS of de testset de KOR
uitdrukkelijk aan E koppelt.

## Hoe dit terugkomt in de code

- `business.models.Settings.kor_text`: de instelbare vrijstellingstekst
  hierboven, getoond op elke factuur zolang `kor_enabled` aan staat
  (`documents.issuing.issue`, `huismus/templates/pdf/invoice.html`).
- `documents.issuing.issue`: weigert uit te geven zonder `kor_text` wanneer
  KOR aan staat, en staat geen btw > 0% toe op nieuwe (niet-geïmporteerde)
  regels; een creditnota mag de tarieven houden van de factuur die hij
  crediteert — zie SPEC.md invariant 6 en `documents.vat`.
- Geen btw om een andere reden (SPEC.md M24, `Settings.vat_exempt`): net als
  bij de KOR alleen 0% per regel, en onder de factuur de tekst die de
  gebruiker zelf invult (`Settings.exempt_text`, leeg; Huismus stelt geen
  wettekst voor). De bron zegt alleen dat de factuur moet vermelden "dat een
  vrijstelling van toepassing is" (`docs/belastingregels.md` sectie 6).
- Staat de KOR uit (SPEC.md M18), dan kiest de gebruiker per regel 0, 9 of
  21% btw. Het eigen btw-nummer staat op de pdf als het in Instellingen →
  Bedrijf is ingevuld; Huismus dwingt dat (nog) niet af.
- Btw verlegd (SPEC.md M18, deel 2): een regel kan "verlegd" zijn. De tekst
  die daarbij onder de factuur komt, vult de gebruiker zelf in
  (`Settings.reverse_charge_text`); Huismus stelt geen wettekst voor. Het
  btw-nummer van de klant staat op de pdf als het bij de klant is ingevuld
  (niet op KOR-facturen). Vaste teksten voor intracommunautaire leveringen of
  vrijstellingen zijn er niet.
- Een document zonder enige btw (KOR, geen btw om een andere reden, of alle regels vrijgesteld) laat
  op de pdf het subtotaal, de btw-rij en de btw-kolom weg ("U vermeldt geen btw op uw facturen",
  `documents.pdf.leaves_out_vat`, #595). Gewoon 0% en verlegd houden het tarief en het btw-bedrag.
- Het KvK-nummer is alleen verplicht "als u bij de KVK bent ingeschreven".
  Daarom mag het bij Instellingen leeg blijven, en dan staat er geen KvK-regel
  op de pdf. Een e-factuur is er dan niet (BR-NL-1).
- Verplichte velden hierboven (naam/adres, KvK, factuurnummer, datum,
  omschrijving, bedrag excl. btw, btw-tarief, btw-bedrag) staan allemaal in
  `Document`/`DocumentLine`/`business_snapshot`/`contact_snapshot` en op
  `huismus/templates/pdf/invoice.html` — er is geen apart "compliance-mode" nodig
  omdat de datamodel al aan deze lijst voldoet. Dat klopt alleen zolang
  `documents.issuing.issue` een gekoppeld contact blijft afdwingen: zonder
  contact is er geen `contact_snapshot` en laat de PDF naam/adres van de
  klant helemaal weg. Die eis staat expliciet in `issue()` — als die ooit
  verdwijnt, moet deze paragraaf opnieuw beoordeeld worden.
- De QR-code met IBAN en bedrag (sectie "Betaalgegevens op de factuur"):
  `documents.payment_link.epc_payload`, alleen op facturen die zijn
  uitgegeven met `epc_qr` in de `business_snapshot` (niet op oudere of
  geïmporteerde), in euro's, met een IBAN en een totaal boven nul. Heeft de
  factuur een betaallink, dan staat de code van die link er in de plaats.
  De betaalzin met het IBAN als tekst blijft altijd staan.
