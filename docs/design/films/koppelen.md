# Film: koppel je apparaten

Een korte film bij Huismus 0.2.1, voor LinkedIn en andere tijdlijnen: je computer en je
iPhone gekoppeld via je eigen cloud, een bonnetje van onderweg dat thuis op je computer
staat, en de app voor iPhone en iPad die eraan komt.

- **Beeld:** 1080×1080, licht, in "Helder" met het logo "Tegel". Echte schermen van
  Huismus op de nepdata van de site: de computer als hoofdapparaat, de iPhone als
  meekijker (zoals de App Store-beelden, `scripts/app_store_beelden.py`).
- **Geluid:** geen. Een tijdlijn speelt video zonder geluid af; alle tekst staat in beeld.
- **Lengte:** 24 seconden.

Opnieuw maken: `./scripts/promo-film.sh koppelen`. Dat zet `huismus-koppelen.mp4` in
`~/Downloads/huismus-films/`. De schermen neemt `scripts/promo_koppelen.py` op, de
montage staat in `scripts/promo/film/src/Koppelen.tsx`.

## De shots

| Tijd | Beeld | Tekst |
|---|---|---|
| 0:00 – 0:02,5 | Het logo, dan de kop. | Nieuw in Huismus 0.2.1. Koppel je apparaten |
| 0:02,5 – 0:08,5 | Laptop en iPhone komen binnen, met een stippellijn via de wolk. | Je computer heeft alles. Je telefoon kijkt mee. · Je eigen cloud, versleuteld |
| 0:08,5 – 0:13,5 | De iPhone komt naar voren, met de uitgave en het bonnetje. | Onderweg een bonnetje? Foto erbij, klaar. · Ook zonder internet. |
| 0:13,5 – 0:19 | Het bonnetje gaat via de wolk naar de laptop; Uitgaven, met de rij omcirkeld. | En thuis staat hij op je computer. |
| 0:19 – 0:24 | Slotkaart. | Huismus · Gratis, zonder account · Je eigen apparaten · Je eigen cloud · Binnenkort in de App Store · Voor iPhone en iPad, nu al voor Mac en Windows · mijnhuismus.nl |

Staat de app in de App Store, verander dan op de slotkaart "Binnenkort in de App Store"
(`EndCard` in `Koppelen.tsx`) en draai het script opnieuw.
