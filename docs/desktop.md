# Huismus als desktop-app

Naast de Pi/Docker-route draait Huismus ook als gewone app op een Mac of op
Windows (SPEC.md M11). Het is dezelfde Django-app met dezelfde
SQLite-database; alleen het inpakken en de eerste start zijn anders. Dit is
nog een **prototype**: macOS 15 of nieuwer op Apple Silicon, en Windows 10 of
nieuwer op x64. Windows 11 op ARM draait de x64-versie via emulatie; Windows
10 op ARM en 32-bit Windows niet. De downloadpagina volgt.

Dit document is voor ontwikkelaars: hoe de app werkt en gebouwd wordt. De
uitleg voor gebruikers staat in
[`docs/hulp/desktop-app.nl.md`](hulp/desktop-app.nl.md), en in de app onder
Hulp.

## Wat er gebeurt als je de app opent

1. Het venster toont "Huismus start…".
2. Brengt deze versie migraties mee die de administratie nog mist, dan maakt
   de app eerst een back-up, ook als hij niet door Huismus zelf is bijgewerkt
   (een gedownloade installer of `.dmg`, winget, de Store;
   `updates.backup_before_migrations`). Na een eigen update is die er al. Lukt
   de back-up niet, dan migreert hij niets en toont het foutscherm.
   Mislukken de migraties, dan biedt het scherm die back-up aan.
   Daarna voert de app de migraties uit en start de server op `127.0.0.1`, op poort
   8765 (zo blijft het adres voor AI-assistenten hetzelfde,
   `docs/hulp/ai-assistenten.nl.md`) of een vrije poort als die bezet is. Van buiten
   de computer is hij niet bereikbaar.
3. Het venster opent Huismus met een token dat bij elke start nieuw is. Het
   eerste verzoek ruilt het om voor een cookie; daarna staat het niet meer in
   het adres. Een browsertab of ander programma zonder dat token krijgt alleen
   "Open Huismus met de app op deze computer." (`huismus/core/desktop.py`).
4. Zonder wachtwoord logt het venster vanzelf in; er is dan ook geen knop
   Uitloggen. Staat er een gebruiker mét wachtwoord in de database (zoals na
   het terugzetten van een back-up van de Pi), dan vraagt de app bij het
   openen alleen het wachtwoord (zie "Wachtwoord" hieronder).
5. Lukt de start niet, dan zegt het venster dat, met "Opnieuw proberen",
   "Logbestand bewaren" en een foutcode (`database-vergrendeld`,
   `al-geopend`, of de naam van de fout).

Sluit je het venster, dan stopt de server. Er blijft niets op de achtergrond
draaien. Twee keer tegelijk openen kan niet (`desktop/lock.py`). Op de Mac zet
macOS dan zelf het open venster voor; op Windows haalt de tweede het open
venster naar voren en stopt (`desktop/windows.py`). Lukt dat niet, dan zegt
het venster `al-geopend`.

Op Windows heeft het venster Microsoft Edge WebView2 nodig
(`desktop/webview2.py`); wat een gebruiker ziet als het ontbreekt, staat in
[`docs/hulp/desktop-app.nl.md`](hulp/desktop-app.nl.md).

## Wachtwoord

Standaard opent Huismus zonder wachtwoord. Bij Instellingen → Wachtwoord
(`/instellingen/wachtwoord/`, `huismus/core/password_views.py`) zet je de schakelaar
aan; dan verschijnen de velden (alleen CSS, geen JavaScript) en stel je een
wachtwoord in. Django's eigen regels gelden (minstens 8 tekens, niet te
gewoon). Daarna vraagt de app het bij elke start: het inlogscherm toont dan
alleen het veld Wachtwoord, en de sessie eindigt als de app sluit.

Wijzigen en uitzetten vragen eerst het huidige wachtwoord. Een fout telt mee
in dezelfde rem als op het inlogscherm (10 pogingen per kwartier). Na het
juiste huidige wachtwoord mag je het binnen 10 minuten één keer wijzigen.
Uitgezet logt het venster weer vanzelf in. Het venstertoken blijft altijd
nodig. Het wachtwoord zit in de database, dus ook in elke back-up; de app
kan het niet terughalen.

## Back-ups

In Instellingen → Back-ups kies je één keer een map: een gevonden map van
iCloud Drive, Google Drive, OneDrive of Dropbox, of "Andere map…" (een
USB-stick). Huismus maakt alleen de laatste map aan (bijvoorbeeld "Huismus");
bestaat de map daarboven niet, dan zegt hij dat. Een map in of rond je
administratie kan niet: de database zelf gaat nooit in die map, alleen de
archieven van `manage.py backup`. "Kiezen…" opent het mapvenster van het
systeem, alleen in de app zelf.

Op Windows stelt Huismus voor wat hij vindt van OneDrive
(`%USERPROFILE%\OneDrive`, ook "OneDrive - Bedrijf" van een werkaccount),
iCloud Drive (`%USERPROFILE%\iCloudDrive`), Dropbox en Google Drive op
`G:\Mijn Drive` of `G:\My Drive`. Staat Google Drive op een andere letter,
kies hem dan met "Andere map…".

- **Wanneer:** meteen na het kiezen, dan bij het openen van de app en elk
  uur dat hij open staat, als er vandaag nog geen back-up is
  (`huismus/core/auto_backups.py`, `desktop/app.py`).
- **Bewaren:** alles van de laatste 30 dagen, daarvoor de nieuwste van elke
  maand, en altijd de allernieuwste. Huismus ruimt alleen zijn eigen
  archieven op (`huismus-backup-<datum>-<tijd>.tar.gz`).
- **Melding op het overzicht:** rood als de laatste back-up mislukte (map niet
  bereikbaar of vol), oranje zonder gekozen map of na 7 dagen zonder
  back-up. Daaronder "Laatste back-up: vandaag 09:12".
- **Terugzetten** (Back-ups → "Een back-up terugzetten…"): een back-up uit
  de lijst of een ander bestand (zoals een back-up van de Pi). Huismus
  controleert het bestand eerst, maakt een back-up van hoe het nu is, en
  zet dan terug; intussen zegt elke pagina "Even geduld". Daarna lopen de
  migraties, voor een back-up van een oudere versie. Een back-up van een
  nieuwere versie weigert hij. Is er nog geen map gekozen, dan gaat de
  back-up van vóór het terugzetten naar `Huismus back-ups` naast de
  administratie.

De gekozen map en hoe de laatste back-up ging staan in
`backup-status.json` in de administratie (net als de update-instelling in
`update-status.json`), maar niet in een back-up: ze horen
bij deze computer. Na terugzetten blijft de map gekozen; op een andere
computer kies je hem opnieuw.

## Updates

Bij het openen en daarna eens per dag kijkt de app in de releaselijst van
GitHub of er een nieuwere versie is (`huismus/core/updates.py`). Dat is het enige
verzoek dat Huismus naar buiten doet: alleen de openbare lijst, met als
User-Agent "Huismus" en verder niets. In Instellingen → Updates staat het
uit te zetten ("Automatisch bijwerken"); dan gaat er geen enkel verzoek meer
de deur uit en wordt een al gedownloade versie weggegooid.

Een release telt als:

- de tag precies `vX.Y.Z` is, hoger dan de huidige versie (uit
  `pyproject.toml`, dat in de app zit);
- hij geen concept of pre-release is;
- hij een bestand voor dit systeem heeft, `Huismus-<versie>-macos.dmg` of op
  Windows `Huismus-<versie>-windows.exe`, met de SHA-256 die GitHub bij elk
  bestand vermeldt (`digest`).

Bijwerken gaat vanzelf (besluit 2026-11-04, `huismus-intern/besluiten.md`).
Is er zo'n versie, dan downloadt de app hem meteen op de achtergrond naar
`.huismus-update` naast de administratie en controleert de SHA-256
(`updates.prepare`, in het uurritme van `desktop/app.py`; mislukt het, dan
een dag later weer). Zolang het downloaden loopt, zegt de blauwe melding
"Huismus 1.4.0 is gevonden en wordt gedownload." en haalt hij zichzelf elke
paar seconden opnieuw op (htmx, zoals de back-uprij). Daarna zegt hij op het overzicht
"Huismus 1.4.0 staat klaar…". Bij het volgende openen, na het migreren en
vóórdat het venster Huismus laat zien, installeert de app hem
(`updates.install_at_start`): nooit midden in een sessie. "Bijwerken naar
1.4.0" op Instellingen → Updates doet hetzelfde meteen, na bevestiging.

Op de Mac leest de app na het downloaden welke macOS de nieuwe versie minstens
vraagt: `desktop/updater.py` koppelt het `.dmg` alleen-lezen aan en leest
`LSMinimumSystemVersion` uit `Huismus.app/Contents/Info.plist`
(`updates.minimum_os`, issue #155). Is deze macOS ouder, dan blijft de huidige
versie staan: niet bij het openen, niet met de knop. Het overzicht zegt
"Huismus 1.4.0 is er, maar vraagt macOS 15 (Sequoia) of nieuwer…", Updates
zegt hoe je macOS bijwerkt en heeft geen knop. Het bestand blijft liggen; na
de macOS-update installeert de app hem bij het volgende openen zoals altijd.
Is het `.dmg` niet te lezen, dan houdt de app niets tegen en schrijft hij een
regel in het logbestand. Zo ging het mis bij 0.1.4: die vroeg macOS 15, en een
0.1.3-app op macOS 14 werkte zichzelf bij en opende daarna niet meer.

Installeren gaat zo:

1. kan de app zichzelf hier niet vervangen (niet in een app, map niet
   schrijfbaar), dan stopt hij vóór er iets gebeurt (`updates.precheck`);
2. gebruikt Huismus het klaarstaande bestand (nog eens gecontroleerd), of
   downloadt het naar `.huismus-update` en controleert de SHA-256 (klopt die
   niet, of ontbreekt hij: niets installeren), en leest hij op de Mac nog
   een keer welke macOS de nieuwe versie vraagt (te oud: niets installeren);
3. maakt hij een back-up, in de gekozen map of anders in `Huismus back-ups`;
4. schrijft hij in `update-status.json` van welke naar welke versie en waar
   de back-up staat, start hij een klein script (`desktop/updater.py`) en
   sluit hij. Het script wacht tot de app dicht is, zet `Huismus.app` uit het
   `.dmg` op de plaats van de oude (de oude blijft tot de kopie af is) en
   opent hem. Op Windows is het een PowerShell-script: dat wacht ook tot de
   app dicht is, controleert de SHA-256 nog een keer, draait de installer
   zonder vensters of vragen (`/VERYSILENT`) en opent Huismus weer.

De nieuwe versie draait bij het starten de migraties. Lukt dat, dan zegt het
overzicht "Huismus is bijgewerkt naar 1.4.0." met een link naar Wat is er
nieuw, tot je die sluit of volgt (in Docker net zo, `core.updates.updated_to`).
Lukt het niet, dan toont het venster
"Bijwerken is niet gelukt" met "Back-up terugzetten", "Logbestand bewaren" en
een link naar de vorige versie. Na terugzetten start de server niet: deze
versie zou dezelfde migratie weer proberen. Installeer dan de vorige versie.

Automatisch wordt een versie één keer geprobeerd. Mislukt dat (de app kan
zichzelf niet vervangen, of het script gaf het op en opende de oude versie
weer), dan onthoudt `update-status.json` die versie (`auto_failed`): het
overzicht zegt één keer dat het niet lukte, en daarna kan alleen de knop het
nog. Een volgende versie probeert het weer vanzelf. Een mislukte back-up
telt niet als poging: dan start de huidige versie gewoon en probeert het bij
het volgende openen opnieuw.

Testen zonder releases: zet `HUISMUS_RELEASES_URL` op een eigen lijst (ook
een `file://`-adres), zoals `tests/fixtures/releases/releases.json`. Alleen
dan mag een download ook via iets anders dan HTTPS. Het echte vervangen van
de app kan alleen op een Mac of op Windows en is een handcontrole vóór de
eerste release.

## Waar alles staat

De mappen van de administratie, het logbestand en de app zelf, en het
verwijderen, staan voor gebruikers in
[`docs/hulp/desktop-app.nl.md`](hulp/desktop-app.nl.md#waar-alles-staat)
(`desktop/paths.py`). Daarnaast: de administratie bevat ook `secret-key`, en
het slot tegen twee keer openen is `~/Library/Application Support/Huismus.lock`
(Mac) of `%APPDATA%\Huismus.lock` (Windows).

`HUISMUS_DATA_DIR` gaat voor, net als op Docker. Zo kun je de app op een kopie
starten in plaats van op je echte administratie.

## Zelf bouwen

Nodig: een Mac met Apple Silicon, [uv](https://docs.astral.sh/uv/), en Pango
uit Homebrew (`brew install pango`). Pango gaat mee in de app; de Mac waarop
je hem opent heeft geen Homebrew nodig.

```bash
./scripts/build-mac.sh
```

Dat maakt `dist/Huismus.app` en `dist/Huismus.dmg` (ongeveer 80 MB en 45 MB).
Controleren zonder venster, op een kopie:

```bash
HUISMUS_DATA_DIR=/tmp/huismus-kopie dist/Huismus.app/Contents/MacOS/Huismus --check
```

Dat start alles behalve het venster, opent de eerste pagina zoals het venster
dat doet en maakt een PDF (van een uitgegeven document, als er een is). Het
eindigt met "Huismus werkt" of met "Controle mislukt" en het logbestand.

Op Windows, in Git Bash, met [uv](https://docs.astral.sh/uv/),
[Inno Setup 6](https://jrsoftware.org/isinfo.php) en Pango uit
[MSYS2](https://www.msys2.org/) (in de UCRT64-omgeving:
`pacman -S mingw-w64-ucrt-x86_64-pango mingw-w64-ucrt-x86_64-gettext-tools`):

```bash
./scripts/build-windows.sh
```

Dat maakt `dist/Huismus` (de map met `Huismus.exe`) en de installer
`dist/Huismus-<versie>-windows.exe`. Pango gaat mee; de computer waarop je
installeert heeft geen MSYS2 nodig. Staat MSYS2 ergens anders dan `C:\msys64`,
zet dan `PANGO_BIN` op zijn map `ucrt64\bin`. Controleren gaat net als op de Mac:
`HUISMUS_DATA_DIR=... dist/Huismus/Huismus.exe --check`.

### Microsoft Store

Dezelfde `dist/Huismus` gaat ook als MSIX-pakket naar de Microsoft Store
(Store-ID `9NKWHBHSFMHN`). Microsoft ondertekent wat de Store uitlevert, dus
die versie heeft geen last van SmartScreen of Smart App Control. Na
`build-windows.sh`, met de Windows SDK:

```bash
./scripts/build-msix.sh
```

Dat maakt `dist/Huismus-<versie>-windows.msix`, niet ondertekend: de Store
ondertekent hem zelf. Het manifest en de logo's komen uit `desktop/msix.py`.
De identiteit die Partner Center voor Huismus heeft vastgelegd, staat in drie
secrets van de repository (Settings → Secrets and variables → Actions),
omdat de naam van de uitgever een persoonsnaam is en de logs van een run
openbaar zijn:
`MSIX_IDENTITY_NAME`, `MSIX_PUBLISHER` (`CN=…`) en
`MSIX_PUBLISHER_DISPLAY_NAME`. Lokaal zet je ze in de omgeving.

Wat anders is dan bij de installer:

- **Bijwerken doet de Store.** `Huismus.exe` ziet zelf dat hij uit een pakket
  draait (`desktop/windows.py`, `packaged`) en zet dan `HUISMUS_STORE`.
  Huismus kijkt dan niet op GitHub, downloadt niets en installeert niets;
  Instellingen → Updates zegt alleen dat de Store het doet. Wat de installer
  in het statusbestand achterliet (een gedownloade versie, een mislukte
  update), gaat bij de eerste start weg (`updates.start_from_store`).
- **Back-up vóór de migraties.** De Store vervangt de app terwijl Huismus
  dicht is. Brengt de nieuwe versie migraties mee, dan maakt Huismus bij het
  openen eerst een back-up, zoals bij elke start van de app (zie "Wat er
  gebeurt als je de app opent"). Mislukken de migraties, dan biedt het
  scherm die back-up aan.
- **Dezelfde administratie.** Het manifest zet de virtualisatie van
  `%APPDATA%` uit (`FileSystemWriteVirtualization`, met de beperkte
  capability `unvirtualizedResources`). Zo blijft de administratie in
  `%APPDATA%\Huismus`: wie overstapt van de installer houdt alles, en
  verwijderen laat de administratie staan. Daarom is Windows 10 2004 het
  minimum.

`release.yml` bouwt het pakket in de job `windows-app`, ondertekent een kopie
met een wegwerpcertificaat, installeert die en draait `Huismus.exe --check`
via zijn alias, binnen het pakket. Het pakket staat 30 dagen als artifact
`windows-store` bij de run. Het komt niet op de GitHub-release: de updates
van de installer zoeken daar alleen de `.exe` en de `.dmg`.

**Inzenden** doet de job `store`, na `publish` (de workflow `store.yml`): de
[Microsoft Store Developer CLI](https://learn.microsoft.com/windows/apps/publish/msstore-dev-cli/github-actions)
(`msstore publish`) maakt een nieuwe inzending als kopie van de laatst
gepubliceerde, zet het pakket erin en stuurt hem naar de keuring. Daarna werkt
de Store zijn gebruikers bij. Elke versie moet hoger zijn dan de vorige
inzending. Of Microsoft na de keuring zelf publiceert of op **Publish now**
wacht, neemt de inzending over van de vorige (Partner Center, inzending →
**Submission options**).

Mislukte het inzenden, dan zend je dezelfde versie opnieuw in zonder nieuwe
release: Actions → **Store** → **Run workflow**, met de tag (bijvoorbeeld
`v0.1.8`). Die run pakt het pakket uit de release-run van die tag, zolang het
artifact er nog is (30 dagen).

De job logt in met een Entra-applicatie met de rol **Manager** in Partner
Center. Eén keer opzetten, in Partner Center (tandwiel → Account settings):

1. **Tenants** → **Create Microsoft Entra ID** (gratis), als er nog geen
   tenant is.
2. **User management** → **Microsoft Entra applications** → **Create
   Microsoft Entra application**, rol **Manager**. Daar staan de tenant-ID
   en de client-ID; **Add new key** geeft het geheim, één keer zichtbaar.
3. De seller-ID staat bij **Legal info** (of **Identifiers**).
4. Zet ze als secrets in de repository, elk met `gh secret set <naam>`
   (dat vraagt de waarde, die dan niet in je shellgeschiedenis komt):
   `PARTNER_CENTER_TENANT_ID`, `PARTNER_CENTER_SELLER_ID`,
   `PARTNER_CENTER_CLIENT_ID` en `PARTNER_CENTER_CLIENT_SECRET`.

`release.yml` geeft alleen deze vier door aan `store.yml`, en daar krijgen
alleen de twee eigen stappen die ze gebruiken ze te zien. De actie van
Microsoft staat vast op een commit, niet op een tag.

Een sleutel verloopt; zet bij het aanmaken een herinnering. Ontbreken de
secrets, dan waarschuwt de job alleen en zend je met de hand in: Start
submission, het `.msix` uit het artifact uploaden, en bij
`unvirtualizedResources` deze reden:
"The app stores the user's own bookkeeping records in %APPDATA%\Huismus, the
same place as our installer version, so users who move to the Store version
keep their data, and uninstalling never deletes their records."

Vanuit de broncode, zonder in te pakken:

```bash
uv run --group desktop python -m desktop
```

## winget en Homebrew

Huismus installeren met de pakketbeheerder van je systeem: `winget` op
Windows, `brew` op de Mac. Beide catalogi beschrijven een app met een paar
tekstbestanden die de download en zijn SHA-256 noemen. Die bestanden maakt
elke release zelf (`desktop/catalogs.py`, de laatste stappen van de job
`publish`): ze staan 90 dagen als bijlage `catalogs` bij de run, in de mappen
die de catalogi zelf gebruiken:

- `winget/manifests/h/Huismus/Huismus/<versie>/`: vier manifesten voor
  `Huismus.Huismus` (versie, installer, Engels en Nederlands);
- `homebrew/Casks/huismus.rb`: de cask.

Met de hand, voor een release die er al staat:

```bash
python3 -m desktop.catalogs 1.4.0 --windows Huismus-1.4.0-windows.exe \
    --macos Huismus-1.4.0-macos.dmg --out catalogs
```

De release stuurt niets in. Inzenden is een aparte stap, en wie het doet
staat hieronder.

Beide wijzen naar het bestand met de versie in de naam
(`releases/download/v<versie>/Huismus-<versie>-…`): de inhoud daarvan
verandert nooit, dus de SHA-256 blijft kloppen. Huismus blijft zichzelf
bijwerken zoals altijd. winget ziet de nieuwe versie daarna vanzelf, omdat
de installer hem bij Windows aanmeldt onder hetzelfde `AppId`; de cask zegt
`auto_updates true`, zodat `brew upgrade` de app met rust laat. De cask heeft
geen `zap`: de administratie in `~/Library/Application Support/Huismus` is
van de gebruiker en blijft staan.

### Wat de catalogi vragen

Nagelezen op 2026-11-22 in hun eigen documentatie.

**winget** ([microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs),
[beleid](https://github.com/microsoft/winget-pkgs/blob/master/doc/Policies.md),
[controles](https://github.com/microsoft/winget-pkgs/blob/master/doc/Validation.md),
[indienen](https://learn.microsoft.com/windows/package-manager/package/repository)):

- Een pull request per versie, met alleen de manifesten. Een robot
  installeert de app stil als gewone gebruiker, scant hem met meerdere
  virusscanners en kijkt naar de reputatie van het downloadadres; daarna
  keurt een moderator.
- Een ondertekende installer staat niet in de eisen, en een eis aan
  bekendheid of leeftijd van het project ook niet. Wat een scanner afkeurt,
  komt er niet in, ook als het vals alarm is.
- Het downloadadres moet van de uitgever zelf zijn en per versie uniek.
- Een nieuwe versie is weer een pull request. `wingetcreate update --submit`
  kan dat vanuit een workflow doen, met een klassiek GitHub-token (recht
  `public_repo`) als geheim; een fijnmazig token werkt daar niet.
- De eerste inzending vraagt dat de indiener Microsofts CLA tekent.
- Een app uit de Microsoft Store heeft geen manifest nodig: winget
  installeert hem met zijn Store-ID uit de bron `msstore`
  ([winget install](https://learn.microsoft.com/windows/package-manager/winget/install)),
  voor Huismus `winget install 9NKWHBHSFMHN -s msstore`. Dat werkt alleen in
  de markten waar de Store-versie staat (nu Nederland), dus het staat niet in
  de hulp of op de site (#311).

**Homebrew**, de officiële catalogus `homebrew/cask`
([Acceptable Casks](https://docs.brew.sh/Acceptable-Casks),
[Package Acceptance Policy](https://docs.brew.sh/Package-Acceptance-Policy)):

- De app moet door Gatekeeper komen zonder dat de gebruiker iets omzeilt:
  ondertekend met een Developer ID en genotariseerd.
- Het project moet bekend zijn buiten de maker: 75 sterren, 30 forks of 30
  volgers op GitHub, en drie keer zoveel (225, 90, 90) als de maker zelf
  indient. Een repository jonger dan 30 dagen komt normaal niet in aanmerking.
- Nieuwe versies haalt Homebrew daarna zelf op (autobump, elke drie uur).
- Een cask daar heeft een `zap` nodig
  ([Cask Cookbook](https://docs.brew.sh/Cask-Cookbook)), die geen bestanden
  weghaalt die de gebruiker zelf maakte. Voor Huismus dus hooguit voorkeuren
  en caches, nooit de administratie.
- Wie met AI indient, zegt dat erbij; elke commit heeft een mens als auteur,
  en de indiener beantwoordt vragen van de beheerders zelf.

**Homebrew, een eigen tap** ([Taps](https://docs.brew.sh/Taps),
[Tap Trust](https://docs.brew.sh/Tap-Trust)): een repository
`codebyarne/homebrew-huismus` met `Casks/huismus.rb`. Die repository is er
nog niet. Is hij er, dan werkt
`brew install --cask codebyarne/huismus/huismus`. Een tap heeft geen eisen
aan ondertekening of bekendheid. Homebrew zet wel het quarantainekenmerk op
de download, dus een niet-genotariseerde app vraagt ook zo de eerste keer om
"Toch openen".

### Stand

| Weg | Kan nu | Wacht op |
|---|---|---|
| winget, communitycatalogus | de manifesten staan bij elke release klaar | de eerste inzending, door de eigenaar van het project |
| winget, uit de Store | nee | de Store-pagina |
| Homebrew, eigen tap | de cask staat bij elke release klaar | de repository voor de tap, die nog gemaakt moet worden |
| Homebrew, `homebrew/cask` | nee | de notarisatie (zie "Ondertekenen op de Mac") en de eis aan bekendheid |

De hulp en de site noemen `winget` en `brew` pas als het commando voor
iedereen werkt.

## De eerste keer openen

De Windows-installer wordt gratis ondertekend via SignPath Foundation
(besluit van 2026-11-12), zodra die het project heeft aangenomen; tot dan is
hij niet ondertekend. De Mac-app wordt ondertekend met een Developer ID en door Apple
genotariseerd (besluit van 2026-11-12), sinds v0.2.0; zonder de geheimen
(een fork) is hij alleen ad hoc ondertekend. Wat een gebruiker de eerste
keer ziet en kiest (SmartScreen) staat in
[`docs/hulp/desktop-app.nl.md`](hulp/desktop-app.nl.md). Een app die je zelf
bouwde heeft dat niet nodig.

### Ondertekenen op de Mac

Wat er nodig is, één keer, door de eigenaar van het Apple Developer-account:

1. Lid worden van het Apple Developer Program, als particulier (€ 99 per
   jaar), het snelst met de app Apple Developer op de Mac.
2. `./scripts/mac-ondertekenen.sh` draaien. Het maakt een sleutel en een
   aanvraag voor een Developer ID Application-certificaat, laat je dat en een
   App Store Connect-sleutel (toegang Developer) bij Apple downloaden, en zet
   ze als geheimen in GitHub: `MACOS_CERTIFICATE`,
   `MACOS_CERTIFICATE_PASSWORD`, `APPLE_API_KEY`, `APPLE_API_KEY_ID` en
   `APPLE_API_ISSUER`. Er blijft niets van op de Mac.

Daarna doet `release.yml` het zelf: het zet het certificaat in een eigen
sleutelhanger, `scripts/build-mac.sh` ondertekent elke bibliotheek en de app
met hardened runtime (`desktop/entitlements.plist`), en
`scripts/notarize-mac.sh` laat Apple eerst de app en dan de `.dmg`
notariseren en hecht het bewijs aan beide. Keurt Apple iets af, dan stopt de
release met Apple's logboek erbij.

De hardened runtime probeer je zonder Developer ID uit met
`HUISMUS_SIGN_IDENTITY=- ./scripts/build-mac.sh`: ad hoc, maar verder zoals de
release het doet.

Verloopt het certificaat (na vijf jaar) of het lidmaatschap, draai het script
dan opnieuw. Apps die al zijn uitgebracht blijven openen.

## Hoe het gebouwd is

Nog geen definitieve keuze (SPEC.md sectie 13); dit is wat het prototype
gebruikt:

- **PyInstaller** pakt Python, de afhankelijkheden en Pango in
  (`desktop/huismus.spec`). Django vindt zijn apps, templates en migraties op
  naam; die staan daarom met de hand in het recept.
- **pywebview** geeft het venster: WKWebView, de webview van macOS zelf
  (`desktop/app.py`). Twee dingen doet Huismus daar anders dan pywebview
  (`desktop/webkit.py`): een PDF om te downloaden gaat naar een
  bewaarvenster, en een link of formulier met `target="_blank"` (zoals
  "Voorbeeld-pdf") opent in een tweede venster van de app. Op Windows is het
  WebView2; daar gaat een download al naar een bewaarvenster, en
  `desktop/webview2.py` laat `target="_blank"` naar Huismus zelf over aan
  WebView2, dat er een tweede venster met zijn pdf-viewer voor opent.
- **Wat het venster van CSS kent.** De schermen gebruiken `popover`,
  containerquery's en CSS-ankerpositionering (het menu "Sorteren" op een smal
  scherm). Op de Mac is het venster de WebKit van macOS zelf, niet die van
  een bijgewerkte Safari: macOS 15 kent `popover` (sinds Safari 17) en
  containerquery's (sinds Safari 16), maar ankerpositionering pas vanaf
  macOS 26. Daar zet `app.js` het menu onder zijn knop. WebView2 op Windows
  werkt zichzelf bij en loopt gelijk met Edge: het kent alle drie (Chromium
  114, 105 en 129). Getest is dit in Playwrights WebKit en Chromium, met en
  zonder ankerpositionering (`tests/e2e/test_browser.py`), niet in een
  venster op macOS 15 zelf.
- **Pango op Windows** komt uit MSYS2 (UCRT64). WeasyPrint zoekt zijn
  bibliotheken op naam; de app laat die naam alleen in zijn eigen map zoeken,
  net als op de Mac (`_use_the_apps_own_pango` in `desktop/app.py`).
- **Inno Setup** maakt van de map met `Huismus.exe` de installer
  (`desktop/huismus.iss`): per gebruiker, Nederlands of Engels zoals Windows.
- **De WSGI-server uit de standaardbibliotheek**, een thread per verzoek
  (`desktop/server.py`), zonder gunicorn: het venster is de enige bezoeker.
- **Ondertekend** met de Developer ID uit `release.yml`, met hardened runtime;
  zonder die ID ad hoc en zonder hardened runtime (`scripts/build-mac.sh`):
  daarmee laadt macOS alleen bibliotheken van hetzelfde team, en ad hoc heeft
  geen team. Zie "Ondertekenen op de Mac".

Bekend en nog niet gedaan: Intel-Macs, macOS ouder dan 14, Windows op ARM
als eigen versie, en de downloadpagina.

## Een release maken

Een versie-tag bouwt beide apps in GitHub Actions
(`.github/workflows/release.yml`, jobs `macos-app` en `windows-app`) en
test ze in hun venster. Pas daarna komt het Docker-image online, en dan de apps:

1. Zet de nieuwe versie in `pyproject.toml` en zet die op `main`.
2. Tag die commit met precies `v` plus die versie (`git tag v1.4.0 && git push
   origin v1.4.0`). Wijkt de tag af van `pyproject.toml`, dan stopt de bouw:
   de bijgewerkte app zou zichzelf anders als oud zien en dezelfde update
   steeds opnieuw aanbieden.
3. Eerst de job `security`: `scripts/desloppify_ronde.py` stopt de zesde
   release sinds de vorige ronde desloppify (`docs/desloppify.md`), `pip-audit` zoekt bekende kwetsbaarheden in de
   pakketten van `uv.lock`, en `manage.py check --deploy` draait met de
   instellingen van Docker, waar elke waarschuwing de release stopt. Alles
   hierna wacht op deze job.
4. Op een Apple Silicon-runner (`macos-15`) installeert de job Pango uit
   Homebrew, draait `scripts/build-mac.sh` en daarna `Huismus --check` op een
   lege administratie. Faalt die controle, dan komt er niets online.
5. Op een Windows-runner (`windows-2022`) installeert de job Pango uit MSYS2
   en Inno Setup, draait `scripts/build-windows.sh`, installeert de installer
   stil en draait `Huismus.exe --check` op de geïnstalleerde app, op een lege
   administratie.
6. Daarna de releasetest in het venster (jobs `macos-window-test` en
   `windows-window-test`, SPEC.md M11), op een verse runner per app:
   - De nieuwe app installeren zoals een gebruiker: op de Mac uit de `.dmg`
     naar `/Applications`, op Windows met de installer. Openen met venster op
     een lege administratie, de onboarding doorlopen, een klant en één
     factuur maken en uitgeven, de pdf downloaden.
   - Dan de vorige release, uit zijn eigen download. Die krijgt nepdata van
     zijn eigen `demo_data` (zijn broncode op die tag), en de nieuwe versie
     staat klaar als gedownloade update. Bij het openen werkt hij zichzelf bij
     langs zijn eigen weg: eerst een back-up, dan de app vervangen, dan de
     nieuwe versie open. Daarna moeten de documenten en uitgaven per soort
     en status even veel zijn en tot op de cent hetzelfde totaal hebben, net
     als in de back-up van ervoor, en zegt het overzicht "Huismus is
     bijgewerkt naar <versie>.".
   - Van elke stap een screenshot, als bijlage `window-test-macos` en
     `window-test-windows` bij de run (30 dagen).

   Op Windows bestuurt Playwright het echte WebView2-venster: alleen het
   script zet remote debugging aan, op 127.0.0.1, via
   `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS`; de app zelf zet die nooit. Op de
   Mac kan Playwright niet bij een WKWebView. Daar maakt het script een token
   en geeft het mee aan dat ene app-proces (`HUISMUS_RELEASE_TEST_TOKEN`;
   alleen voor deze test, geen instelling voor gebruikers). De app haalt hem
   meteen uit zijn omgeving, het log van de run maskeert hem, en Playwright
   stuurt er dezelfde server mee aan. Een screenshot van het venster
   (`screencapture`) laat zien dat het openging en niet leeg is.

   Niet getest: het opzoeken van de release bij GitHub en het downloaden
   (de release staat dan nog niet online), en de waarschuwing voor een
   niet-ondertekende app (Gatekeeper, SmartScreen). Die blijven met de
   hand: zoek en download bij elke release op één platform een echte update.
   De scripts weigeren buiten een runner van GitHub, want ze gebruiken de
   echte administratie van de computer.
7. Slagen beide venstertests, dan bouwt de job `build-and-push` het
   Docker-image (arm64 en amd64) en zet het online als de versie en als
   `:latest`. Faalt een venstertest, dan komt er dus ook geen image: bij 0.1.6
   stond het image al online terwijl de apps nooit kwamen.
8. Pas als alles gelukt is, ook het image, zet de job `publish` `Huismus-<versie>-macos.dmg`
   en `Huismus-<versie>-windows.exe` op de GitHub-release van de tag.
   Bestaat die release nog niet, dan maakt hij hem als concept (met de
   release-notities die GitHub uit de PR-titels maakt), voegt de bestanden
   toe en publiceert hem pas daarna. Bestaat hij al (ook als concept, van een
   eerdere poging), dan vervangt hij de bestanden en publiceert hem. De app
   slaat concepten over, dus ziet nooit een release zonder zijn bestand.

Een proefbouw zonder release: start de workflow "Release" met de hand (Actions
→ Release → Run workflow, of `gh workflow run release.yml --ref <branch>`).
Dan bouwen en testen beide apps, ook in het venster, met een versie één patch
boven de laatste release, zodat de test van die release kan bijwerken. Die
versie staat alleen in de proefbouw. De apps staan 3 dagen als bijlage bij de
run, de screenshots 30 dagen, en er komt niets online.

De Pango-pakketten van Homebrew op die runner zijn gebouwd voor macOS 15
(Sequoia). De app vraagt daarom minstens macOS 15 (`LSMinimumSystemVersion` in
`desktop/huismus.spec`); op een oudere macOS zegt macOS dat hij daar niet
werkt, en een app die zichzelf bijwerkt, laat zo'n versie staan (zie
Bijwerken hierboven). GitHub heeft geen runner voor macOS 14 meer, dus 14 is niet te testen
(huismus-intern/besluiten.md, 2026-11-13). Elke Apple Silicon-Mac kan macOS 15
draaien.

De repo is openbaar: de runners van GitHub Actions kosten dan geen tegoed, en
de app leest de releaselijst zonder inloggen.
