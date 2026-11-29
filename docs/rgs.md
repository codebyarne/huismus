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
`KIND_BY_GROUP`).

| Groep | Omschrijving in RGS 3.8 | Soort in Huismus |
|---|---|---|
| BIva | Immateriële vaste activa | Vaste activa |
| BMva | Materiële vaste activa | Vaste activa |
| BVas | Vastgoedbeleggingen | Vaste activa |
| BFva | Financiële vaste activa | Vaste activa |
| BVrd | Voorraden | Vlottende activa |
| BPro | Onderhanden projecten (activa) | Vlottende activa |
| BVor | Vorderingen | Vlottende activa |
| BEff | Effecten (kortlopend) | Vlottende activa |
| BLim | Liquide middelen | Vlottende activa |
| BEiv | Groepsvermogen - Eigen vermogen - Kapitaal | Eigen vermogen |
| BVrz | Voorzieningen | Voorzieningen |
| BLas | Langlopende schulden | Langlopende schulden |
| BSch | Kortlopende schulden | Kortlopende schulden |
| WOmz | Netto-omzet | Omzet |
| WKpr | Kostprijs van de omzet | Kostprijs van de omzet |
| WWiv | Wijziging voorraden | Kostprijs van de omzet |
| WPer | Lasten uit hoofde van personeelsbeloningen | Kosten |
| WAfs | Afschrijvingen op immateriële en materiële vaste activa | Kosten |
| WWvi | Waardeveranderingen van immateriële en materiële vaste activa en vastgoedbeleggingen | Kosten |
| WBwv | Overige waardeveranderingen | Kosten |
| WBed | Overige bedrijfskosten | Kosten |
| WVkf | Verkoopkosten | Kosten |
| WAkf | Algemene beheerskosten | Kosten |
| WOvb | Overige bedrijfsopbrengsten | Overige baten en lasten |
| WOvt | Opbrengst van vorderingen die tot de vaste activa behoren en van effecten | Overige baten en lasten |
| WVhe | Vrijval herwaarderingsreserve | Overige baten en lasten |
| WWfa | Waardeveranderingen van financiële vaste activa en van effecten | Overige baten en lasten |
| WFbe | Financiële baten en lasten | Overige baten en lasten |
| WBel | Belastingen | Overige baten en lasten |
| WRed | Aandeel in resultaat van ondernemingen waarin wordt deelgenomen | Overige baten en lasten |
| WAad | Aandeel derden | Overige baten en lasten |
| WNer | Nettoresultaat | Overige baten en lasten |
| WMfo | Mutatie fiscale oudedagsreserve | Overige baten en lasten |

Een B-code staat op de balans, een W-code op de winst-en-verliesrekening.

## 3. De vaste rekeningen

Rekeningen die Huismus zelf beheert. De omschrijving is de kolom
"Omschrijving (verkort)" van het blad `MKB-RGS3.8-def`, zoals in `docs/auditfile.md`. De rekeningen voor omzet en btw per rubriek staan in
`docs/auditfile.md`, sectie 3.

| Rekening | Naam in Huismus | RGS-code | Omschrijving in RGS 3.8 | Boekingen |
|---|---|---|---|---|
| 0500 | Eigen vermogen | BEivKapOnd | Ondernemingsvermogen exclusief fiscale reserves fiscaal | nog niet (#160, #110) |
| 0510 | Privé-opnamen | BEivKapPro | Privé-opnamen | nog niet (#160) |
| 0520 | Privé-stortingen | BEivKapPrs | Privé-stortingen | nog niet (#160) |
| 0590 | Resultaat lopend jaar | BEivOreRvh | Resultaat van het boekjaar | nog niet (#110) |
| 1100 | Debiteuren | BVorDebHad | Handelsdebiteuren nominaal | facturen, creditnota's, betalingen |
| 1200 | Bank | BLimBanRba | Rekening-courant bank | betalingen, uitgaven |
| 1290 | Beginbalans, nog in te delen | BVorTusTov | Tussenrekeningen overig | beginbalans in de auditfile |
| 1600 | Crediteuren | BSchCreHac | Handelscrediteuren nominaal | nog niet (#398) |
| 40001 en verder | de naam van de uitgavencategorie | WBedAlkOal | Algemene kosten | uitgaven |
| 4999 | Kosten zonder categorie | WBedAlkOal | Algemene kosten | uitgaven |

De code van "Resultaat lopend jaar" is een aanname: hij staat in de selectie
EZ/VOF, maar onder de overige reserves. #110 kijkt hem na (product-owner-agent
2026-11-29).

Geen andere RGS-groep dan die in sectie 2 krijgt een soort. Komt er een code uit
een nieuwe groep bij, dan staat de soort eerst hier.

Een kostenrekening krijgt haar nummer van de categorie zelf (4, dan het
nummer van de categorie in vier cijfers). Zo blijft het nummer gelijk als je
een categorie toevoegt of de volgorde verandert, ook in de auditfile van een
ander jaar.

## 4. Wat Huismus boekt

Huismus maakt de boekingen zelf uit wat je al doet; je boekt nooit zelf debet
en credit. Hij slaat ze niet op: bij elke vraag leidt hij ze af uit wat vastligt
(`huismus/ledger/journal.py`). Een uitgave kun je nog wijzigen en "Toch
bewerken" zet een factuur terug naar concept; opgeslagen boekingen zouden dan uit
de pas kunnen lopen. Welke boeking bij wat hoort: `docs/auditfile.md`, sectie 4.

Bedragen komen uit de opgeslagen totalen en de opgeslagen btw per tarief van een
uitgegeven document (harde regel 4), en uit de bedragen van een uitgave zoals je
ze invoerde (harde regel 7). Met de KOR, of zonder btw om een andere reden, telt
de btw op uitgaven nergens: de kosten zijn bruto en er is geen voorbelasting.

Elke boeking sluit: debet is credit. Een boeking die niet sluit, is een fout in
Huismus; dan maakt Huismus geen auditfile en geen winst-en-verliesrekening.

De auditfile (`huismus/core/xaf.py`) en de winst-en-verliesrekening
(`huismus/reports/profit_and_loss.py`) lezen uit hetzelfde grootboek. De tests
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
