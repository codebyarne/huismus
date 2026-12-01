# Ronde 378: een e-factuur van een leverancier inlezen (#378)

Een e-factuur (UBL, een xml-bestand) van een leverancier wordt een uitgave om na te
kijken: uit de bonnetjesmap, of gekozen bij Nieuwe uitgave. Huismus vult datum,
leverancier, omschrijving en een regel per btw-tarief in; de pdf (uit de e-factuur, of
een weergave die Huismus maakt) is het bonnetje, en de xml blijft erbij.

Het design staat als canvas in **Claude Design**, op het Design System van Huismus
(canvas "Huismus — e-factuur van een leverancier (#378)"; de link staat in
`huismus-intern/werkwijze.md`). Deze map heeft de schermafbeeldingen van de
artboards, in de volgorde van de taak:

| Bestand | Wat de gebruiker ziet |
|---|---|
| 01 | Nieuwe uitgave: een .xml gekozen, Huismus is bezig (desktop, telefoon) |
| 02 | Verwerken: ingevuld uit de e-factuur, met de pdf van de leverancier en "E-factuur (xml)" eronder (desktop, telefoon, donker, Engels) |
| 03 | Btw verlegd zonder KOR: het tarief staat er, het btw-bedrag vul je zelf in, met een link naar de uitleg |
| 04 | Met de KOR: geen tarief, de btw alleen ter info |
| 05 | Geen pdf in de e-factuur: de weergave van Huismus; en zonder JavaScript, na getypte velden, de melding "Wat je zelf invulde, is niet bewaard." |
| 06 | Bonnetjes zonder uitgave: een xml die Huismus niet kan invullen, en een die lijkt op een uitgave die er al is (desktop, telefoon, Engels) |
| 07 | De uitgavepagina: de pdf en "E-factuur (xml)" bij Bonnetjes |
| 08 | De weergave-pdf die Huismus maakt (A4) |

Gekeurd door de `product-owner`-agent: zie `huismus-intern/besluiten.md`,
2026-12-01, "E-factuur van een leverancier inlezen (#378)".

Bij de keuring vroeg de `product-owner`-agent acht dingen anders; die zitten in de
gebouwde schermen, niet in deze schermafbeeldingen:

1. Btw verlegd: de link heet "Zo werkt het →" en opent het nieuwe kopje "Btw verlegd"
   in de hulp bij Uitgaven; de hint alleen zonder de KOR, bij elke verlegde regel uit
   de e-factuur.
2. Zonder JavaScript: de bovenste melding is alleen "Wat je zelf invulde, is niet
   bewaard."; ook bij een xml die Huismus niet herkent.
3. De weergave: zonder "(UBL)" in de kop, "verlegd" in de kolom Btw bij een verlegde
   regel, in de taal van het scherm.
4. Uitgavepagina: de uitleg staat in de verwijderdialoog van de xml ("Deze e-factuur
   verwijderen?"), het tegeltje gebruikt het icoon `#file`.
5. Nieuwe uitgave: "Een e-factuur vult Huismus zelf in. Je kijkt hem daarna na in
   Verwerken." staat onder de dropzone, in de kaart.
6. Engels: bedragen in het formaat van de taal.
7. Telefoon: het bedrag in "lijkt op" breekt niet.
8. Een xml die Huismus niet herkent, in Verwerken: het bestand-tegeltje en
   "E-factuur (xml) · <naam>", met de reden als melding.
