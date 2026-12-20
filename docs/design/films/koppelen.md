# Film: koppel je apparaten

Een korte film bij Huismus 0.2.1, voor LinkedIn en andere tijdlijnen: je computer en je
iPhone gekoppeld via je eigen cloud, een bonnetje van onderweg dat thuis op je computer
staat, en de app voor iPhone en iPad die eraan komt.

- **Beeld:** 1080×1080, licht, in "Helder" met het logo "Tegel". Echte schermen van
  Huismus op de nepdata van de site: de computer als hoofdapparaat, de iPhone als
  meekijker (zoals de App Store-beelden, `scripts/app_store_beelden.py`).
- **Geluid:** geen. Een tijdlijn speelt video zonder geluid af; alle tekst staat in beeld.
- **Lengte:** 24,5 seconden.

Opnieuw maken: `./scripts/promo-film.sh koppelen`. Dat zet `huismus-koppelen.mp4` in
`~/Downloads/huismus-films/`. De schermen neemt `scripts/promo_koppelen.py` op, de
montage staat in `scripts/promo/film/src/Koppelen.tsx`.

## De shots

Eén raster voor elke scène: 80 px marge, de kop altijd linksboven op dezelfde plek, de
apparaten op één lijn eronder. Er beweegt één ding tegelijk en niets valt over de kop.

| Tijd | Beeld | Tekst |
|---|---|---|
| 0:00 – 0:02,5 | Het logo en de kop, in het midden. | Nieuw in Huismus 0.2.1. Koppel je apparaten |
| 0:02,5 – 0:08,5 | Laptop en iPhone op één lijn, met een slotje ertussen. | Je computer heeft alles. Je telefoon kijkt mee. · Via je eigen cloud, versleuteld |
| 0:08,5 – 0:13 | Alleen de iPhone, groot, met de uitgave en het bonnetje. | Onderweg een bonnetje? Foto erbij, klaar. |
| 0:13 – 0:16 | Weer allebei; een bolletje gaat over de lijn van de iPhone naar de laptop. | Ook zonder internet. Het gaat vanzelf mee. |
| 0:16 – 0:20 | Alleen de laptop, groot: Uitgaven, ingezoomd, de nieuwe rij omcirkeld. | En thuis staat hij op je computer. |
| 0:20 – 0:24,5 | Slotkaart. | Huismus · Gratis, zonder account · Je eigen apparaten · Je eigen cloud · Binnenkort in de App Store · Voor iPhone en iPad. Nu al voor Mac en Windows. · mijnhuismus.nl |

Staat de app in de App Store, verander dan op de slotkaart "Binnenkort in de App Store"
(`EndCard` in `Koppelen.tsx`) en draai het script opnieuw.
