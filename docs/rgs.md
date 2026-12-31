# Het grootboek en RGS

Naslag voor het grootboek van Huismus (issue #397): welke rekeningen er zijn,
welke soort elke rekening heeft, en waar de RGS-codes vandaan komen. **Dit is
geen boekhoudkundig of fiscaal advies.** De code staat in `huismus/ledger/`.

Gelezen op 29 november 2026.

## 1. De bron: RGS 3.8

RGS is het Referentie Grootboekschema: een vaste lijst rekeningen met een code
per rekening. Huismus gebruikt de definitieve versie 3.8:

- [Definitieve versie RGS 3.8](https://www.referentiegrootboekschema.nl/definitieve-versie-rgs-38),
  met het bestand `RGS 3.8-def.xlsx`:
  `https://www.referentiegrootboekschema.nl/sites/default/files/kennisbank/RGS%203.8-def.xlsx`
  (2.370.887 bytes, sha256
  `5c47edd7a2dd23900e85f392dea9dd027ea45d44bf6973bf6400d4760e48e07a`; hetzelfde
  bestand als in `docs/auditfile.md`).
- Gelezen: blad `MKB-RGS3.8-def`, kolommen `Referentiecode`, `Omschrijving`,
  `Omschrijving (verkort)`, `D/C`, `Nivo`, en de selectiekolommen `EZ/VOF` (eenmanszaak en vof) en `ZZP`.

De pagina noemt geen publicatiedatum.

## 2. De soort van een rekening

Elke rekening heeft een soort. Die volgt uit de RGS-code: de eerste vier
letters zijn de groep op niveau 2 van RGS. Zo hoeft niemand de soort apart in
te vullen, en past hij altijd bij de code (`huismus/ledger/accounts.py`,
`KIND_BY_GROUP`). Alleen de groepen hieronder hebben een soort: Huismus geeft
geen code uit een andere groep. Een test houdt deze tabel gelijk aan de code.

| Groep | Omschrijving in RGS 3.8 | Soort in Huismus |
|---|---|---|
| BIva | Immateriële vaste activa | Vaste activa |
| BMva | Materiële vaste activa | Vaste activa |
| BFva | Financiële vaste activa | Vaste activa |
| BVrd | Voorraden | Vlottende activa |
| BVor | Vorderingen | Vlottende activa |
| BLim | Liquide middelen | Vlottende activa |
| BEiv | Groepsvermogen - Eigen vermogen - Kapitaal | Eigen vermogen |
| BVrz | Voorzieningen | Voorzieningen |
| BLas | Langlopende schulden | Langlopende schulden |
| BSch | Kortlopende schulden | Kortlopende schulden |
| WOmz | Netto-omzet | Omzet |
| WKpr | Kostprijs van de omzet | Kostprijs van de omzet |
| WAfs | Afschrijvingen op immateriële en materiële vaste activa | Kosten |
| WBed | Overige bedrijfskosten | Kosten |
| WOvb | Overige bedrijfsopbrengsten | Overige baten en lasten |
| WFbe | Financiële baten en lasten | Overige baten en lasten |

Een B-code staat op de balans, een W-code op de winst-en-verliesrekening.

## 3. De vaste rekeningen

Rekeningen die Huismus zelf beheert. De omschrijving is de kolom
"Omschrijving (verkort)" van het blad `MKB-RGS3.8-def`, zoals in `docs/auditfile.md`. De rekeningen voor omzet en btw per rubriek staan in
`docs/auditfile.md`, sectie 3.

| Rekening | Naam in Huismus | RGS-code | Omschrijving in RGS 3.8 | Boekingen |
|---|---|---|---|---|
| 0500 | Eigen vermogen | BEivKapOnd | Ondernemingsvermogen exclusief fiscale reserves fiscaal | de beginbalans; verder is het wat de andere rekeningen samen zijn (#110) |
| 0510 | Privé-opnamen | BEivKapPro | Privé-opnamen | bankregels die je privé noemt, betalingen die je privé ontving of die van een privérekening kwamen (#160) |
| 0520 | Privé-stortingen | BEivKapPrs | Privé-stortingen | bankregels die je privé noemt, uitgaven die je privé betaalde of van een privérekening (#160) |
| 0590 | Resultaat lopend jaar | BEivOreRvh | Resultaat van het boekjaar | geen: de balans telt het resultaat uit de opbrengsten en kosten (#110) |
| 0600 en verder | de naam van de lening, langer dan een jaar | BLasOlsOsl | Hoofdsom overige schulden (langlopend) | wat je leent en aflost, op Bank, en de schuld op de beginbalans (#110) |
| 0600 en verder | de naam van de lening, een jaar of korter | BSchOvsOvs | Overige schulden | zoals hierboven |
| 0700 | Voorraad | BVrdHanVoo | Handelsgoederen, bruto handelsgoederen | de beginbalans, en op 31 december wat er veranderde (#110) |
| 1100 | Debiteuren | BVorDebHad | Handelsdebiteuren nominaal | facturen, creditnota's, betalingen |
| 1200 | Bank | BLimBanRba | Rekening-courant bank | betalingen en uitgaven zonder bankregel, behalve wat je privé ontving of betaalde |
| 1201 en verder | Bank en de IBAN | BLimBanRba | Rekening-courant bank | beginsaldo van het eerste afschrift en elke bankregel |
| 1290 | Beginbalans, nog in te delen | BVorTusTov | Tussenrekeningen overig | beginbalans, beginsaldo van een afschrift |
| 1291 | Bankregels nog te verwerken | BVorTusTbt | Tussenrekeningen betalingen | bankregels, en de betalingen en uitgaven die erbij horen |
| 1580 | Btw betaald en teruggekregen | BSchBepBtwOvm | Overige mutaties omzetbelasting | bankregels die je btw noemt, en de btw in de beginbalans (#110) |
| 1600 | Crediteuren | BSchCreHac | Handelscrediteuren nominaal | uitgaven die je nog moet betalen (#398), en een uitgave waarvan de bankregel op een andere dag staat, tot die dag (#110) |
| 40001 en verder | de naam van de uitgavencategorie | WBedAlkOal | Algemene kosten | uitgaven |
| 4980 | Rente op leningen | WFbeRlsRle | Rentelasten overige leningen | het deel van een aflossing dat rente is (#110) |
| 4990 | Afronding btw | WBedAlkOal | Algemene kosten | de centen tussen een btw-aangifte en de betaling ervan (#110) |
| 4999 | Kosten zonder categorie | WBedAlkOal | Algemene kosten | uitgaven |
| 7000 | Verandering van je voorraad | WKprVomVom | Voorraadmutatie inkoopwaarde handels- en productiegoederen | op 31 december, tegenover Voorraad (#110) |

De codes voor leningen, voorraad en rente zijn op 31 december 2026 nagekeken op
[boekhoudplaza.nl](https://www.boekhoudplaza.nl/cmm/rgs/referentiegrootboekschema_rgs.php),
dat geen RGS-versie noemt; niet in het bestand hierboven. Alle vijf gelden daar voor
een eenmanszaak. Voor een lening van een bank heeft RGS een eigen code; Huismus vraagt
niet of het een bank is.

De code van "Resultaat lopend jaar" is een aanname: hij staat in de selectie
EZ/VOF, maar onder de overige reserves (product-owner-agent 2026-11-29). Alleen
de CSV van de balans gebruikt hem. Voor #110 opnieuw bekeken: de omschrijving past,
een betere code is niet gevonden. RGS heeft mogelijk een eigen code voor betaalde
btw en voor afrondingen; die zijn niet in het bestand nagezocht, daarom staan 1580
en 4990 op een algemene code die hier al gebruikt werd.

Geen andere RGS-groep dan die in sectie 2 krijgt een soort. Komt er een code uit
een nieuwe groep bij, dan staat de soort eerst daar.

Een kostenrekening krijgt haar nummer van de categorie zelf (4, dan het
nummer van de categorie in vier cijfers). Zo blijft het nummer gelijk als je
een categorie toevoegt of de volgorde verandert, ook in de auditfile van een
ander jaar.

## 4. Wat Huismus boekt

Huismus maakt de boekingen zelf uit wat je al doet; je boekt nooit zelf debet
en credit. Hij slaat ze niet op: bij elke vraag leidt hij ze af uit wat vastligt
(`huismus/ledger/journal.py`, met de delen in `sales.py`, `costs.py` en `vat_bookings.py`). Een uitgave kun je nog wijzigen en "Toch
bewerken" zet een factuur terug naar concept; opgeslagen boekingen zouden dan uit
de pas kunnen lopen. Welke boeking bij wat hoort: `docs/auditfile.md`, sectie 4.

Bedragen komen uit de opgeslagen totalen en de opgeslagen btw per tarief van een
uitgegeven document (harde regel 4), en uit de bedragen van een uitgave zoals je
ze invoerde (harde regel 7). Met de KOR, of zonder btw om een andere reden, telt
de btw op uitgaven nergens: de kosten zijn bruto en er is geen voorbelasting.

Elke boeking sluit: debet is credit. Een boeking die niet sluit, is een fout in
Huismus; dan maakt Huismus geen auditfile en geen winst-en-verliesrekening.

Het jaaroverzicht (`huismus/reports/year_overview.py`), en daarmee de
winst-en-verliesrekening, en de auditfile (`huismus/export/xaf.py`) lezen uit
hetzelfde grootboek. De tests
houden het grootboek gelijk aan het jaaroverzicht en het btw-aangifterapport,
met de KOR aan en uit, ook over negen jaar nepdata.

## 5. Moneybird

Bekeken in de nep-exports in `tests/fixtures/moneybird-example-data/` (de
jaarexport; geen echte administratie):

- "Grootboekkaarten export" (`ledger_accounts/`): per rekening "Naam (nummer)"
  en regels met Datum, Kenmerk, Omschrijving, Btw en Bedrag. "Kolommenbalans"
  (`general_ledger/`): per rekening beginbalans, debet, credit, saldo en
  nummer. **Geen RGS-code en geen soort.** Moneybird verplicht wel een RGS-code
  bij elke categorie
  ([helpcenter](https://www.moneybird.nl/helpcenter/nl/articles/207276-categorie-toevoegen)),
  maar zet hem niet in deze export.
- "Export bezittingen" (`assets/`): Bezittingen, Datum ingebruikname,
  Gebruiksduur, Aanschafwaarde, Fiscale aanschafwaarde, Restwaarde, Totaal
  afgeschreven, Boekwaarde begin, Investering, Afschrijving, Desinvestering,
  Totale waardeverandering, Boekwaarde eind. Voor #124.
- Memoriaalboekingen hebben geen eigen bestand in de export; de LEESMIJ noemt
  ze niet. Voor #126.

## 6. De code van een categorie

Elke uitgavencategorie is een kostenrekening. Je kiest haar RGS-code op de pagina
Categorieën, bij "Soort kosten", uit een vaste lijst; een andere code kan niet.
Kies je niets, dan stelt Huismus er een voor bij de naam (`huismus/ledger/rgs.py`):
dat voorstel verandert mee als je de naam verandert. Een categorie uit een import
of van Bonnetjes lezen krijgt ook het voorstel. Moneybird zet de RGS-code niet in
zijn export (sectie 5), dus een import neemt er geen over (product-owner-agent
2026-11-29).

De lijst: codes uit het blad `MKB-RGS3.8-def` met een 1 in de kolom `EZ/VOF`. De
omschrijving is de kolom "Omschrijving (verkort)" (een harde spatie daarin als
gewone spatie) en blijft Nederlands, ook in het Engels. Een test houdt deze tabel
gelijk aan de code, net als de tabel met woorden hieronder.

| Code | Omschrijving in RGS 3.8 | Referentienummer |
|---|---|---|
| WBedAlkOal | Algemene kosten | 4215010 |
| WBedKanTef | Telefoonkosten | 4206030 |
| WBedKanSof | Kosten software abonnementen | 4206115 |
| WBedKanCea | Contributies en abonnementen | 4206070 |
| WBedKanKan | Kantoorbenodigdheden | 4206010 |
| WBedKanPor | Porti | 4206020 |
| WBedKanVak | Vakliteratuur | 4206080 |
| WBedKanKoa | Kosten automatisering | 4206110 |
| WBedVkkRev | Reis- en verblijfkosten | 4203070 |
| WBedVkkRea | Reclame- en advertentiekosten | 4203010 |
| WBedVkkWeb | Websitekosten | 4203200 |
| WBedVkkRep | Representatiekosten | 4203060 |
| WBedVkkRel | Relatiegeschenken | 4203040 |
| WBedAutBra | Brandstofkosten auto's en andere vervoermiddelen | 4204010 |
| WBedAutOak | Overige autokosten en andere vervoermiddelen | 4204200 |
| WBedAutAsa | Assurantiepremie auto's en andere vervoermiddelen | 4204030 |
| WBedAutPar | Parkeerkosten auto's en andere vervoermiddelen | 4204190 |
| WBedAssBea | Bedrijfsaansprakelijkheidsverzekering | 4208010 |
| WBedAssOva | Overige assurantiepremies | 4208020 |
| WBedOvpOpk | Opleidingskosten | 4012205 |
| WBedAeaAea | Accountants- en advieskosten | 4209005 |
| WBedAeaAej | Advocaat en juridisch advies | 4209070 |
| WBedAdlBan | Bankkosten | 4210040 |
| WBedHuiBeh | Betaalde huur | 4201040 |
| WBedHuiGwe | Gas,water en elektra (algemeen) | 4201105 |
| WKprInh | Inkoopwaarde handelsgoederen | 7005000 |
| WKprKuw | Kosten uitbesteed werk en andere externe kosten | 7003000 |

Het voorstel: Huismus zoekt in de naam naar de woorden hieronder, in deze
volgorde; de eerste regel met een woord erin wint, dus het specifieke staat eerst.
Een woord telt overal in de naam, ook midden in een samenstelling
("Bedrijfsverzekering" heeft "verzekering"); een woord met = alleen als heel
woord, zodat "Overige kosten" geen "ov" is. "a+b" vraagt beide. Hoofdletters
maken niet uit. Niets gevonden: Algemene kosten (WBedAlkOal).

| Woorden | Code |
|---|---|
| aansprakelijkheid liability | WBedAssBea |
| auto+verzekering auto+insurance =car+insurance | WBedAutAsa |
| brandstof benzine diesel tanken fuel | WBedAutBra |
| relatiegeschenk gift | WBedVkkRel |
| telefoon phone | WBedKanTef |
| software abonnement subscription | WBedKanSof |
| website hosting domein domain | WBedVkkWeb |
| reclame marketing advertentie advertising | WBedVkkRea |
| reis reiz trein =ov =taxi travel =train | WBedVkkRev |
| computer automatisering hardware | WBedKanKoa |
| parkeer parking | WBedAutPar |
| auto =car | WBedAutOak |
| representatie lunch =eten diner food | WBedVkkRep |
| porto =post postzegel postage verzend | WBedKanPor |
| juridisch advocaat =legal lawyer | WBedAeaAej |
| accountant boekhoud advies | WBedAeaAea |
| vakliteratuur boek books | WBedKanVak |
| verzekering insurance | WBedAssOva |
| opleiding cursus training course | WBedOvpOpk |
| bank | WBedAdlBan |
| huur =rent | WBedHuiBeh |
| energie =gas stroom elektra energy | WBedHuiGwe |
| contributie lidmaatschap membership | WBedKanCea |
| kantoor office | WBedKanKan |
| uitbesteed onderaannemer subcontract | WKprKuw |
| inkoop materiaal materials purchase | WKprInh |

## 7. Investeringen (#124)

Elke soort investering heeft drie rekeningen: wat hij kostte, wat er al op is
afgeschreven, en de afschrijving als kosten. De codes komen uit het blad
`MKB-RGS3.8-def` van RGS 3.8 (sectie 1), selectie EZ/VOF, nagekeken op
19 december 2026.

| Soort | Aanschafwaarde | Afgeschreven | Afschrijving |
|---|---|---|---|
| Goodwill | 0100 BIvaGooVvp | 0109 BIvaGooCae | 4910 WAfsAivGoo |
| Machines en installaties | 0200 BMvaMeiVvp | 0209 BMvaMeiCae | 4920 WAfsAmvMei |
| Auto's en andere vervoermiddelen | 0300 BMvaTevVvp | 0309 BMvaTevCae | 4930 WAfsAmvTev |
| Inventaris | 0400 BMvaBeiVvp | 0409 BMvaBeiCae | 4940 WAfsAmvBei |

Omschrijvingen in RGS: "Verkrijgings- of vervaardigingsprijs", "Cumulatieve
afschrijvingen en waardeverminderingen", en "Afschrijvingen goodwill - fiscaal
aftrekbaar", "Afschrijvingen Machines en installaties", "Afschrijvingen
Automobielen en overige transportmiddelen", "Afschrijvingen Inventaris". De
maandelijkse afschrijving staat in het memoriaal (MEM).
