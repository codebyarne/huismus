# Ronde 595: de pdf zonder btw

Issue #595. Op een factuur, offerte of creditnota waar helemaal geen btw op hoort, stond bij één
regel hetzelfde bedrag vier keer, plus een btw-rij van € 0,00.

- Gemaakt in Claude Design, vóór het bouwen: het canvas "Huismus — factuur-pdf zonder btw" (de link
  staat in `huismus-intern/werkwijze.md`). Het volgt de opmaak van de pdf
  (`huismus/templates/pdf/invoice.css`), niet de tokens van de app: de pdf heeft een eigen stijl.
- De eigenaar koos op 2026-12-30 voor een eenvoudiger pdf; de `product-owner`-agent keurde dit
  ontwerp op dezelfde dag.
- Op 2026-12-31 koos de eigenaar een andere plek voor de tekst over de KOR of de vrijstelling: rechts,
  meteen onder het totaal, in plaats van onderaan de pagina zoals op deze beelden.
- Het bedrijf, de bedragen en de teksten zijn verzonnen.
- De vormen:
  1. `Main`: geen enkele regel heeft een aantal, dus één kolom met bedragen.
  2. `Aantallen`: een regel heeft een aantal, dus Bedrag en Totaal blijven allebei.
  3. `Vrijgesteld`: alle regels zijn vrijgesteld, dezelfde opbouw met de tekst over de vrijstelling.
