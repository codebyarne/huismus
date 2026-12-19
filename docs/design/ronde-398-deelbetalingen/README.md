# Ronde 398: een uitgave in delen betalen (deel 2)

Issue #398, deel 2: een uitgave die je nog moet betalen, betaal je in delen, met de hand of
via de bank.

- Gemaakt in Claude Design, op het Design System van Huismus, vóór het bouwen: het canvas
  "Huismus — deelbetalingen (#398 deel 2)" (de link staat in `huismus-intern/werkwijze.md`).
- Gekeurd door de product-owner-agent op 2026-12-19 (`huismus-intern/besluiten.md`), met eisen:
  een afschrijving vervangt een betaling met de hand van hetzelfde bedrag, bedragen breken niet
  af, Te laat pas na de vervaldatum, en Terugdraaien bij elke betaling (bij een bankregel draait
  dat de koppeling terug, zoals de kaart "Afgeschreven op").
- De schermafbeeldingen zijn de artboards, in de volgorde van de taak:
  - `Main` (desktop): de kaart "Nog te betalen: € X van € Y", met de betalingen eronder.
  - `Dialoog` en `DialoogFout` (donker): Betaald met het veld Bedrag, en te veel ingevuld.
  - `Telefoon` (donker): deels betaald en te laat.
  - `Lijst` (desktop): de pill Deels betaald.
  - `TeDoen`: wat nog openstaat.
  - `Bank` (desktop): een lagere afschrijving wordt een deelbetaling.
  - `Meekijker`: de betalingen zonder knoppen.
  - `Engels`: de kaart en de dialoog in het Engels.
