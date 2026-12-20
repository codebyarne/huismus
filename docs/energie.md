# Stroom en water: wat het bouwen van Huismus kostte

De sitepagina "Zo wordt Huismus gemaakt" (`/gemaakt/`, `/en/made/`) laat zien hoeveel
stroom en water het bouwen van Huismus ongeveer kostte (issue #552). Hier staat waar
elk getal vandaan komt en hoe je de telling bijwerkt. De getallen en de som staan in
`huismus/website/energy.py`; `tests/website/test_made.py` houdt deze pagina, die code
en de site gelijk.

## Wat we tellen en wat niet

Huismus wordt gebouwd met Claude Code. We tellen de **tokens**: alle tekst die het model
las en schreef. Die zijn gemeten, niet geschat. Stroom en water rekenen we daaruit uit
met gepubliceerde factoren; dat is een schatting, met een onder- en bovengrens.

Het is een **ondergrens**. Er zit niet in:

- sessies op de computer van de maker zonder Remote Control (die zijn niet terug te lezen);
- de tests op GitHub (CI) bij elke wijziging;
- de eigen computer, telefoon en Raspberry Pi van de maker;
- het trainen van het model zelf.

Geen CO₂: de stroommix van de datacenters waar Claude draait is niet openbaar, dus daar
is geen getal met bron voor (besluit 2026-12-20).

## De telling van 20 december 2026

Gemeten: 46 cloudsessies van Claude Code, samen 2,4 miljard tokens, waarvan 98 % uit de cache
teruggelezen. Van de andere cloudsessies (ongeveer 170) is het verbruik nog niet uitgelezen, en
van de sessies op de computer van de maker (ruim 100) is het van hieruit niet te lezen. Het
echte verbruik ligt dus hoger.

## De rekenwijze, stap voor stap

1. **Tokens.** Elke Claude Code-sessie houdt bij hoeveel tokens ze gebruikte, per soort:
   nieuwe invoer, invoer die in de cache wordt gezet, invoer die uit de cache wordt
   teruggelezen, en uitvoer. We tellen alle sessies van het project op.
2. **Stroom.** Zeke Hausfather telde zijn eigen Claude Code-gebruik: 3,2 miljard tokens in
   acht weken, waarvan 96 % uit de cache teruggelezen. Hij schat dat op ongeveer 170 kWh,
   met drie gepubliceerde methoden tussen 70 en 330 kWh. Wij nemen dezelfde verhouding
   per token: ongeveer 53 Wh per miljoen tokens (22 tot 103).
   *Een schatting van een schatting:* Hausfather rekende zijn eigen gebruik om, met
   aannames over wat een token in een datacenter kost. De verhouding past alleen bij een vergelijkbare mix: kijk bij
   het bijwerken of het aandeel cache lezen van Huismus dicht bij 96 % ligt. Wijkt het
   veel af, zeg dat dan hier en in de uitleg op de pagina.
3. **Water.** Google rekent voor de koeling van zijn datacenters met 1,15 liter water per
   kWh (WUE categorie 2, gemiddeld over 2023 en 2024). Wij vermenigvuldigen de stroom
   daarmee. Dat geldt voor de datacenters van Google, niet per se voor waar Claude
   draait; water voor het opwekken van de stroom zit er niet in.
4. **Vergelijkingen.** Een gemiddeld Nederlands huishouden gebruikt 2.430 kWh stroom per
   jaar; dat maakt de stroom tot "zoveel dagen stroom van een huishouden". Een
   douchebeurt kost gemiddeld 56,9 liter; dat maakt het water tot "zoveel keer douchen".

Afronden: hele kWh, tientallen liters, hele dagen, hele douchebeurten (half naar boven).

## Bronnen

Elk getal hierboven, bij de bron nagelezen op 2026-12-20:

| Getal | Bron | Datum van de bron |
|---|---|---|
| 3,2 miljard tokens, 96 % cache lezen, 170 kWh (70 tot 330) | Zeke Hausfather, [The real energy use of agentic AI](https://www.theclimatebrink.com/p/the-real-energy-use-of-agentic-ai), The Climate Brink | 2026-08-05 |
| 1,15 liter water per kWh (sectie 3.3) | Google, [Measuring the environmental impact of delivering AI at Google Scale](https://arxiv.org/abs/2508.15734) | 2025-08-21 |
| 2.430 kWh stroom per huishouden per jaar | Milieu Centraal, [Gemiddeld energieverbruik](https://www.milieucentraal.nl/energie-besparen/inzicht-in-je-energierekening/gemiddeld-energieverbruik/) | laatst gewijzigd 2026-09-04 |
| 56,9 liter per douchebeurt (douche totaal, "l per keer") | CBS, [Watergebruik thuis 2021, 6. De douche](https://www.cbs.nl/nl-nl/longread/aanvullende-statistische-diensten/2022/watergebruik-thuis--wgt---2021/6-de-douche) | 2022-09-12 |

## Bijwerken

Een vaste telling met een datum; bijwerken gaat met de hand, niet bij elke release
(besluit 2026-12-20). Wie een release maakt, mag het doen als het kan.

1. Tel de tokens in een cloudsessie die de andere sessies kan lezen (de tools
   `list_sessions` en `list_events` van Claude Code op het web). Per sessie geeft de
   laatste gebeurtenis `result` het verbruik per model (`modelUsage`): `inputTokens`,
   `cacheCreationInputTokens`, `cacheReadInputTokens`, `outputTokens`. Neem per sessie
   en per model het hoogste getal, en tel alleen sessies over Huismus. Zet nooit namen,
   sessie-id's of inhoud in de repo: alleen de totalen per soort.
2. Zet de totalen in `TOKENS` en de datum in `COUNTED_ON` (`huismus/website/energy.py`).
3. Kijk het aandeel cache lezen na (stap 2 hierboven).
4. Lees de bronnen opnieuw na als ze ouder dan een jaar zijn, en werk de tabel hierboven bij.
5. `./scripts/verify.sh`.
