# De app voor iPhone en iPad

Issue #74, stap 6c (`docs/plannen/74-synchroniseren.md`, "Stap 6c: de app"). Huismus in
één venster, altijd een meekijker van je hoofdapparaat. Gebouwd met BeeWare Briefcase en
Toga, zoals de proef van stap 2.

- `src/huismus_ios/app.py`: de app (alleen op iOS): "Huismus start…", Django op
  `127.0.0.1` met een token per start (de server en de startschermen van de desktop-app),
  links naar buiten in Safari, downloaden via het deelvenster
  (`huismus/core/ios_downloads.py`), en opnieuw starten als iOS de server stopte.
- `src/huismus_ios/start.py`: wat de tests ook draaien: de instellingen van de app
  (`HUISMUS_IOS`), de controle `check()`, en de datamap buiten de back-up van het toestel.
- `src/huismus_ios/pdf.py`: WeasyPrint vindt in de app zijn eigen Pango en letters
  (stap 6f).
- `pango/bouw.sh` bouwt Pango en wat eronder ligt (GLib, HarfBuzz, FriBidi, FreeType,
  Fontconfig) voor iOS, samen in één bibliotheek `pangostack.so`; elke bron staat vast op
  commit of sha256 (`pango/wraps/`). `pango/letters.sh` haalt Liberation Sans uit
  hetzelfde Debian-pakket als het Docker-image. Licenties: GLib, Pango en FriBidi LGPL
  (de bouw staat hier, dus je kunt de bibliotheek zelf opnieuw bouwen en vervangen),
  FreeType FTL, Fontconfig, HarfBuzz MIT, de letters SIL OFL 1.1.
- `pdf_voorbeelden.py` maakt de factuurpagina's waar de tests in de app een pdf van
  maken; `ios.yml` maakt dezelfde in Docker, en `pdf_vergelijk.py` faalt als er één
  pixel verschilt.
- `maak.py` zet het Briefcase-project klaar: `pyproject.toml`, Huismus zelf, de
  hulppagina's, de statische bestanden en de iconen. De pakketten zijn die uit `uv.lock`,
  zonder lxml, pyrage, pillow-heif en gunicorn (bestaan niet op iOS of zijn niet nodig),
  met `cryptography` (groep `ios`). WeasyPrint en Pyphen (zonder woordenboeken) gaan mee
  als kopie, met de bibliotheek en de letters uit `pango/`. Django gaat mee als kopie, zonder zijn
  vertalingen in andere talen dan Nederlands en Engels, zonder de bestanden van het
  beheerscherm en zonder GIS; de statische bestanden zonder de ingepakte kopieën (.gz,
  .br). Samen ruim 20 MB kleiner. `ios.yml` zet in zijn samenvatting wat er in de app zit.
- Bij het opstarten toont iOS eerst een vast scherm in de achtergrondkleur van Huismus
  (`splash_background_color`); iOS staat daar geen beweging toe. Zodra Python draait,
  volgt "Huismus start…" met het huppende mussje.
- `maak_kopie.py` maakt voor de tests een hoofdapparaat zoals op een computer (met
  pyrage): een kopie en een koppelcode in een map.
- `tests/`: draaien in de app, in de simulator. Koppelen, de kopie ophalen en
  ontsleutelen, een uitgave versleuteld terugzetten, de datamap buiten de back-up.
  `tests/ios/test_app_start.py` draait ze ook op Linux, zonder wat iOS mist.

## Bouwen

Alleen op een Mac met Xcode; in CI doet `.github/workflows/ios.yml` het op een Mac van
GitHub, in de simulator, zonder Apple-account.

```
uv run python manage.py compilemessages --ignore=.venv
uv run python manage.py collectstatic --noinput
uv run python ios/maak_kopie.py ios/tests/fixtures
ios/pango/bouw.sh iphonesimulator       # eenmaal, ruim tien minuten; iphoneos voor een toestel
ios/pango/letters.sh
uv run --with packaging python ios/maak.py
cd ios && briefcase run iOS --test     # de tests in de simulator
cd ios && briefcase run iOS            # de app zelf
```

## Naar een toestel en TestFlight (stap 6d)

- HTTPS: de app neemt de basiscertificaten van `certifi` mee (`start.py` zet
  `SSL_CERT_FILE`); Python op iOS leest die van iOS niet. De tests in de app koppelen
  in `ios.yml` via een WebDAV-server over HTTPS op de runner.
- De job `toestel` in `ios.yml` bouwt Pango (`bouw.sh iphoneos`) en de app voor een
  echt toestel, zonder ondertekening.
- TestFlight: eenmalig `scripts/ios-ondertekenen.sh` op een Mac (de eigenaar, met
  het Apple-account; zet het certificaat en het profile als secret in GitHub), dan
  Actions › iOS › Run workflow met "Naar TestFlight". Uploaden gaat met de
  API-sleutel van de Mac-app.
- `ios_builds.py` zet de iOS-builds van BeeWare (`IOS_BUILDS` in `maak.py`) naast
  de bekende kwetsbaarheden op PyPI.

De App Store gaat eerst langs de eigenaar.
