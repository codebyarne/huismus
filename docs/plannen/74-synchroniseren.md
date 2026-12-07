# Plan #74: je administratie onderweg, via je eigen cloud

Stand: 2026-12-01, plan. Nog niets gebouwd. Bron: issue #74, de besluiten van de
eigenaar van 2026-11-13 (een reeks per apparaat), 2026-11-28 (eerst een plan, in de
plaats van #143) en 2026-12-01 (hieronder).

## Besluiten van de eigenaar (2026-12-01)

- **Een hoofdapparaat, geen volledige synchronisatie in twee richtingen.** Alles in
  twee richtingen geeft botsingen die de regels van de boekhouding raken (twee keer
  hetzelfde concept uitgebracht, twee creditnota's samen boven de factuur, "Toch
  bewerken" naast een creditnota). Het hoofdapparaat houdt de hele administratie; een
  ander apparaat heeft een kopie om te lezen en kan onderweg alleen dingen *toevoegen*.
- **Een reeks per apparaat** blijft: harde regel 3 en invariant 2 zeggen nu "zonder
  gaten per reeks, en elke reeks deelt maar één apparaat uit".
- **De app komt alleen voor iPhone en iPad.** Android niet. De eigenaar heeft al een
  Apple Developer-account, dus daar komen geen nieuwe kosten bij. De eerste publicatie in
  de App Store gaat wel eerst langs de eigenaar (escalatielijst punt 5).
- **Een nieuwe klant toevoegen in de app** hoort erbij (eigenaar, 2026-12-01).

## Wat de gebruiker merkt

Je laptop is het **hoofdapparaat**: daar staat je hele administratie, zoals nu. Op je
iPad, telefoon of een tweede computer koppel je Huismus als **meekijker**. Die ziet
alles van de laatste stand: facturen, offertes, klanten, uitgaven, wat er openstaat.

Onderweg kun je op de meekijker ook dingen toevoegen, ook zonder internet:

- een uitgave met bonnetje;
- uren en kilometers;
- een nieuwe klant;
- een offerte maken en versturen;
- een factuur maken en uitbrengen.

Een offerte of factuur van de meekijker krijgt een nummer uit zijn eigen reeks, met een
letter vooraan (`B-2026-001`). Je mailt hem meteen vanaf de meekijker. Zodra je laptop
weer aan is, neemt die alles over. Vanaf dan staat het op elk apparaat.

Op het hoofdapparaat doe je al het andere: bestaande facturen bewerken, "Toch bewerken",
creditnota's, betalingen, bank, btw-aangifte, importeren en instellingen.

## Hoe het werkt

1. **De kopie.** Het hoofdapparaat zet na een wijziging (hoogstens eens per minuut) een
   versleutelde kopie van de administratie in de cloud: Dropbox, WebDAV of een map die je
   computer synchroniseert. Dat gaat met dezelfde herstelcode en versleuteling als de
   back-ups (M15). Bonnetjes en pdf's gaan als losse versleutelde bestanden mee, zodat
   een nieuwe kopie alleen de database opnieuw stuurt. Een meekijker haalt de nieuwste
   kopie op bij het openen en daarna zoals de bonnetjesmap kijkt (M20).
2. **Wat je onderweg toevoegt** komt in een eigen **uitbakje** op de meekijker. Elk
   item gaat als versleuteld bestand naar `Huismus › Apparaten › <letter>`. Een item
   verandert nooit meer, dus er botst niets in de map.
3. **Het hoofdapparaat verwerkt het uitbakje** met dezelfde functies als een gebruiker
   (uitgave toevoegen, factuur uitbrengen met het nummer van de meekijker). Een item dat
   niet past, bijvoorbeeld omdat een instelling intussen veranderde, blijft staan met de
   reden. Huismus gooit het niet weg en past het niet stil aan.
4. **Op de meekijker** zie je de kopie, met je eigen items van onderweg erbij als "Nog
   niet op je laptop". Staat het item in een nieuwe kopie, dan is die regel weg.
5. **Koppelen.** Op het hoofdapparaat geeft "Apparaat toevoegen" een koppelcode met een
   QR-code. Hiervoor wordt het werk van de branch `feat/telefoon-koppelen` hergebruikt.
   De meekijker kiest dezelfde cloud, vult de code in, krijgt zijn letter en haalt de
   eerste kopie op.

Waarom dit eenvoudiger is: er komt geen vaste id voor elk gegeven, geen dagboek van elke
wijziging en geen regel per soort botsing. Een nieuwe functie hoeft niets te doen voor
synchroniseren; alleen wat op het lijstje "onderweg" komt, krijgt een eigen soort item.

## Stappen (elk los te mergen, `main` blijft uit te brengen)

1. **Plan en spec** (deze PR). Geen code.
2. **Proef: Huismus op een iPad.** Kan Huismus zelf op iPadOS draaien, met BeeWare?
   Dat moet werken voor Django, SQLite, de pdf's (WeasyPrint heeft Pango nodig), de
   versleuteling (pyrage) en HEIC-foto's. Dit is het grootste risico, dus eerst, op een
   eigen branch, niet naar `main`. Er is een Mac met Xcode voor nodig: die van de
   eigenaar, of een macOS-runner in GitHub Actions (gratis voor een openbare repo).
   Lukt de pdf niet op de iPad, dan maakt het hoofdapparaat de pdf, en mail je een factuur
   van onderweg pas als die er is. Dat ligt dan eerst bij de eigenaar.
3. **Reeks per apparaat** (gebouwd, `SPEC.md` M44): de letter vooraan in het nummer, zonder
   gaten per reeks, met lijsten die meer reeksen tonen en een filter Reeks. Ook voor
   offertes. Het jaaroverzicht toont niets per reeks: de totalen gaan over alle reeksen.
   Een nummer met een letter vooraan waarbij geen apparaat hoort (uit een import), is
   gewoon een nummer van het hoofdapparaat. Importeren doe je op het hoofdapparaat.
4. **De kopie en meekijken** (gebouwd, `SPEC.md` M45), in de desktop-app en Docker: Instellingen → Apparaten,
   koppelen, de kopie ophalen, alles lezen. Design eerst; de flow gaat naar de eigenaar.
5. **Onderweg toevoegen**: het uitbakje en het verwerken, voor het lijstje hierboven.
6. **De app voor iPhone en iPad**, als meekijker. Eigen plan, eigen keuring.

Na stap 5 werkt alles al met een tweede computer of de Pi als meekijker. Stap 6 brengt
het naar de iPad en de iPhone.

## Elk platform

- **Mac-app en Windows-app:** hoofdapparaat of meekijker. Als hoofdapparaat verwerkt hij
  alleen als de app open is; wat onderweg gebeurde, komt binnen bij openen.
- **Docker:** hoofdapparaat of meekijker, via Dropbox, WebDAV of een gekoppelde map. Een
  Pi die altijd aan staat, is een goed hoofdapparaat: hij verwerkt alles meteen.
- **iPhone en iPad:** meekijker, met de app in stap 6.

## Plaats in het profiel

1. Deel van Instellingen (een kaart **Apparaten**), geen eigen onderdeel in het menu.
2. Hoort bij elke btw-situatie (KOR, btw, geen btw); niets verdwijnt.
3. In beeld zodra er een apparaat gekoppeld is.
4. Geen vraag in de wizard. De kaart staat er altijd, "Uit" tot je koppelt.
5. Geen nieuwe as.
6. Uit: alleen de kaart met "Uit". Niets in het menu of bij "Nieuw".
7. Feedback: niets (PO-agent 2026-12-01: een aantal gaat nooit mee).
8. Mac, Windows en Docker hetzelfde, behalve waar de map vandaan komt.

## Tijdlijn (loopt zonder klik)

Op het hoofdapparaat:

- Uit: niets, geen verzoeken.
- Aan: Apparaten zegt "Kopie bijgewerkt om 14:32" en per meekijker "Laatst gezien".
- Iets van onderweg verwerkt: geen melding. Het staat in de lijsten.
- Iets van onderweg past niet: oranje op het overzicht: "1 ding van je iPad kon niet
  verwerkt worden. Bekijken", met de reden.
- Kopie wegzetten mislukt (cloud weg, vol, koppeling verlopen): rood op Apparaten; op het
  overzicht na 24 uur: "Je andere apparaten krijgen al een dag geen nieuwe kopie.",
  met een link naar Apparaten.

Op een meekijker:

- Eerste kopie ophalen: "Kopie ophalen…" met voortgang. Een afgebroken kopie gaat verder.
- Bijgewerkt: bovenaan "Stand van 14:32".
- Offline: "Stand van 14:32. Je bent offline; wat je toevoegt, gaat later mee."
- Nog niet verwerkt: je eigen items met "Nog niet op je laptop".
- Hoofdapparaat heeft een nieuwere versie: "Werk Huismus bij om de nieuwste stand te zien."
- Weggehaald: "Dit apparaat is ontkoppeld."

Design: ja — een nieuwe kaart en pagina (Apparaten), koppelen met een code, de meekijker
met "Stand van…" en "Nog niet op je laptop", en de letter in nummers.

## Besluiten van de PO-agent (2026-12-01, `huismus-intern/besluiten.md`)

1. **Concepten onderweg** blijven op de meekijker tot je ze uitbrengt ("Alleen op dit
   apparaat"). Een concept van het hoofdapparaat is op de meekijker alleen te lezen.
2. **Klantnummer:** bevat het nummerformaat `{customer}`, dan brengt de meekijker een
   factuur voor een nieuwe klant pas uit als het hoofdapparaat die klant heeft; de knop
   zegt waarom. Een concept mag wel.
3. **Ander hoofdapparaat:** geen knop; via een back-up terugzetten, zoals nu. Er zijn
   nooit twee hoofdapparaten: de kopie zegt wie hem schreef, en een hoofdapparaat dat een
   nieuwere kopie van een ander ziet, stopt ("Je administratie staat nu op een ander
   apparaat."). Is de kopie in de cloud nieuwer dan de back-up, dan zegt Huismus dat.
4. **Betaald zetten onderweg:** niet nu.
5. **Letters:** het hoofdapparaat zonder letter, meekijkers `B-`, `C-` (ook offertes),
   nooit opnieuw uitgedeeld, met controles bij koppelen en bij een nieuw nummerformaat.
   Docker kan hoofdapparaat en meekijker zijn. Eén item is één versleuteld bestand, met
   het bewijsstuk erin.

Aanpassingen:

- **Uitgebracht is overnemen.** Een factuur of verstuurde offerte van onderweg komt
  altijd precies zo binnen, met de snapshot en pdf van de meekijker. Past hij niet, dan
  toch overnemen met een melding; corrigeren gaat met een creditnota. Alleen een klant,
  uitgave of uren die niet passen, blijven staan met de reden.
- **Elk item één keer**, met een vaste id, ook na het terugzetten van een oudere back-up.
- **Een nieuwe klant** gaat vóór de factuur die hem gebruikt.
- **Dezelfde formulieren en controles** als op het hoofdapparaat, met en zonder KOR.
- **Mailen** alleen met internet. Het mailwachtwoord gaat versleuteld mee in de kopie;
  stap 4 gaat langs `review-veiligheid`.
- **Wat de meekijker niet kan, toont hij niet**; op die plek: "Dit doe je op je laptop."
  ("Je laptop" past niet als het hoofdapparaat een Pi is: het design kiest de tekst.)
- **De proef (stap 2)** zegt per onderdeel ja of nee: Django, SQLite, een pdf gelijk aan
  die van de desktop, pyrage ontsleutelt een back-up, HEIC, mailen, opstarttijd en
  grootte. In de simulator, zonder betaald Apple-account. Een nee gaat met advies naar
  de eigenaar vóór stap 3, behalve als alleen de pdf niet lukt (dan het terugvalpad).

## De Pi als hoofdapparaat (eigenaar, 2026-12-01)

Dit is de opstelling waar we eerst op mikken en op testen: een Pi met Docker als
hoofdapparaat, de iPad als meekijker. De Pi staat altijd aan en neemt alles meteen over;
thuis gebruik je hem in de browser zoals nu. Hij blijft onbereikbaar vanaf internet en
praat alleen zelf met Dropbox of WebDAV (iCloud Drive kan de Pi niet bereiken).

## Uitkomst van de proef (stap 2, 2026-12-01)

Gebouwd met BeeWare Briefcase op een Mac van GitHub (Xcode 26), gedraaid in de
simulator van iOS 26.5 op een iPad en een iPhone 17 Pro. De proef zelf stond op de
branch van #74 en ging niet naar `main`.

| Onderdeel | Op iOS | Wat we doen |
|---|---|---|
| Python 3.13 | ja | |
| SQLite (3.51, met triggers) | ja | |
| SSL (OpenSSL 3.5) en mailen (smtplib) | ja | |
| Django 5.2: migreren en werken | ja | |
| pyrage (versleuteling van back-ups) | nee, geen iOS-versie | eigen lezer en schrijver van het open age-formaat met `hashlib.scrypt` en `cryptography`; desktop en Docker houden pyrage |
| pillow-heif (HEIC-foto's) | nee | de foto-kiezer van iOS geeft zelf JPG; een HEIC die toch binnenkomt, krijgt de bestaande zin voor een verkeerd bestandstype (te testen op een echt toestel) |
| WeasyPrint (pdf) | nee, Pango bestaat niet op iOS | terugvalpad: het hoofdapparaat maakt de pdf uit de snapshot van de iPad |
| lxml (e-factuur, auditfile) | nee | het hoofdapparaat maakt de e-factuur bij de pdf; de auditfile maak je daar |

App-grootte in de simulator: 95 MB zonder Django, 127 MB met.

**Besluit PO-agent (2026-12-01): "ja met vervanger", geen "nee" naar de eigenaar.**
Stap 3 mag beginnen. Voorwaarden voor stap 6: de age-vervanger moet ook versleutelen
(twee kanten op getest tegen pyrage, ook over de grens van 64 KB, en een fout wachtwoord
of beschadigd bestand netjes weigeren) en gaat langs `review-veiligheid`; HEIC wordt op
een echt toestel getest.

**Wat het terugvalpad voor de gebruiker betekent:** op iPhone en iPad zie je de pdf van
een factuur van onderweg pas als je hoofdapparaat hem gemaakt heeft. Je kiest Mailen op
de iPad; het hoofdapparaat maakt de pdf en verstuurt de mail. De teksten per stand staan
in `huismus-intern/besluiten.md` (2026-12-01) en komen in het design van stap 6. Stap 5
verandert niet: daar is de meekijker een computer of Docker, die de pdf zelf maakt.

## Stap 5: onderweg toevoegen (plan, 2026-12-02)

Design: ja — al gekeurd (`docs/design/ronde-74-onderweg/`, O01 tot en met O08, H15 en
K08b; PO-agent 2026-12-01). Er komt geen nieuw scherm bij buiten die artboards.

### In drie delen, elk los te mergen

Stap 5 is te groot voor één PR. Elk deel werkt op zichzelf en laat `main` uit te brengen:

- **5a: het uitbakje, met uitgaven.** Alles wat elk soort item nodig heeft (het
  uitbakje op de meekijker, het item in de cloud, het overnemen op het hoofdapparaat,
  de standen in de lijst, Niet overgenomen, Deze week overgenomen, Bestand inlezen,
  Bewaren als bestand), met de uitgave met bonnetje als eerste soort.
- **5b: klant, uren en kilometers.** Een nieuwe klant gaat vóór wat hem gebruikt.
- **5c: offerte en factuur.** Concepten "Alleen op dit apparaat", uitgeven met het
  nummer van de meekijker (`B-2026-003`), de pdf zoals de klant hem kreeg, en mailen.
  Pas hier geeft een meekijker nummers uit (`sync.viewer_may_issue`).

### Wat de gebruiker merkt (5a)

Op de meekijker staat bij Uitgaven weer "Nieuwe uitgave": het bestaande formulier, met
btw per regel zonder KOR en zonder btw-velden met KOR (O01). Na Opslaan staat de uitgave
in de lijst met "Nog niet in je cloud" en daarna "Nog niet op je hoofdapparaat" (O04).
Offline: "Uitgave bewaard. Hij gaat mee zodra je online bent." (O01b). Zodra de kopie
van het hoofdapparaat de uitgave heeft, is de stand weg. Een eigen uitgave van onderweg
is daarna, net als de rest, alleen te lezen; wijzigen doe je op het hoofdapparaat.

Op het hoofdapparaat komt de uitgave vanzelf in Uitgaven, met zijn bonnetje, zonder
melding. Past hij niet (de categorie bestaat niet meer, hij valt in een btw-periode
die je al aangaf, de KOR staat intussen anders), dan staat hij bij Apparaten onder
"Niet overgenomen" met de reden en "Overnemen" (O08), en op het overzicht "1 ding van je
iPad is niet overgenomen. Bekijken" (O07). "Overnemen" opent het gewone formulier met
de gegevens van onderweg en het bonnetje er al aan. Op de meekijker staat zo'n uitgave
met "Je hoofdapparaat kon dit niet overnemen. Bekijk het daar." (O05).

De pagina van een meekijker (H15) krijgt "Deze week overgenomen" en "Bestand inlezen".
Een ontkoppelde meekijker die zijn cloud niet bereikt, toont K08b met "Bewaren als
bestand"; dat bestand lees je op het hoofdapparaat in bij die meekijker (of op
Apparaten, ook als het uit staat, zolang er ooit een letter is uitgedeeld).

### Hoe (5a)

- **Een item** is één versleuteld bestand in `Apparaten/<letter>/uit/<volgnummer>-<id>.age`,
  versleuteld met de sleutel van de kopie, met het bewijsstuk erin (de uitgave met
  zijn bonnetje). Het verandert nooit. Het volgnummer houdt de volgorde per apparaat.
- **Op de meekijker** bewaart Huismus elk item ook in een eigen map in `data/` (van deze
  installatie, nooit in een kopie of back-up). Na elke nieuwe kopie zet hij de items
  die nog niet zijn overgenomen er opnieuw in, zodat je ze blijft zien; een item dat de
  kopie als overgenomen noemt, gaat weg, ook uit de cloud.
- **Op het hoofdapparaat** neemt elke ronde (eens per minuut) eerst de nieuwe items over,
  daarna schrijft hij de kopie. Overnemen gaat door dezelfde formulieren en controles als
  Opslaan op de pagina Uitgave (`ExpenseForm`, de regels, `save_lines`, de btw-periode
  van #377). De uitgave krijgt de id van het item; een tweede keer overnemen kan dus niet,
  ook niet na het terugzetten van een back-up. Wat overgenomen is of wacht, staat in een
  nieuwe tabel in de administratie; zo leest de meekijker het uit de kopie.
- **Uitzetten** (H17) neemt eerst over wat er in de cloud staat. **Ontkoppelen** op de
  meekijker zet eerst alles in de cloud. **Opnieuw koppelen** kan niet zolang er iets nog
  niet in de cloud staat (PO-agent 2026-12-02, punt 8): eerst "Bewaren als bestand".

### Tijdlijn (loopt zonder klik)

Meekijker: Opslaan → meteen een poging om het item in de cloud te zetten; lukt dat niet
(offline), dan elke minuut opnieuw. Stand in de lijst: "Nog niet in je cloud" → "Nog niet
op je hoofdapparaat" → weg (overgenomen) of "Je hoofdapparaat kon dit niet overnemen.
Bekijk het daar.". Hoofdapparaat: elke minuut, en bij openen van de app: overnemen,
zonder melding; wat niet past, oranje op het overzicht (O07).

### Elk platform

Overal hetzelfde: Docker, de Mac-app en de Windows-app kunnen hoofdapparaat en meekijker
zijn. Een Mac- of Windows-app als hoofdapparaat neemt alleen over terwijl hij open is.

### Plaats in het profiel

Geen nieuw onderdeel. Op de meekijker een deel van Uitgaven (alleen als Uitgaven in beeld
is), op het hoofdapparaat een deel van Apparaten en het overzicht. Elke btw-situatie,
met de velden van die situatie. Geen nieuwe as, geen keuze, niets in de feedback.

### Besluit PO-agent (2026-12-02, `huismus-intern/besluiten.md`)

Goedgekeurd. Drie delen, eerst 5a; de flow van elk deel gaat vóór `main` naar de eigenaar.
Een eigen uitgave van onderweg is meteen alleen te lezen, met zijn stand erboven. Een
uitgave wacht bij: een categorie die er niet meer is, een btw-periode die je al aangaf
("Toch opslaan" bij Overnemen), elke weigering van het formulier (met zijn eigen
foutmelding), en een item van een nieuwere Huismus (knop Bijwerken). Een item dat nog
niet te lezen is, wacht niet: dat is de volgende ronde. Overgenomen zonder "Nakijken".
Geen Weggooien (later). Erbij in de tijdlijn: een desktop-app als hoofdapparaat haalt
bij openen in ("Bezig…" op Apparaten); een desktop-app als meekijker die dicht is, zet
niets in de cloud; K08b voor een ontkoppelde meekijker zonder cloud. Tests met en zonder
KOR: zonder KOR komt de btw van onderweg in de aangifte, met de KOR telt hij nergens.

### Wat de gebruiker merkt (5b, plan 2026-12-02)

Design: nee — de schermen bestaan al en zijn gekeurd: het gewone formulier Nieuwe klant,
het snelformulier op Uren en Kilometers, en de stand onder een regel en boven een pagina
zoals O04 en O05; Niet overgenomen (O08), O07, H15 en K08b zoals in 5a. Er komt geen
blok, dialoog of stap bij; wel twee zinnen bij O08 (hieronder). De PO-agent toetst dit "nee".

Op de meekijker:

- **Klanten** krijgt "Nieuwe klant" weer: het gewone formulier. Het klantnummer mag je
  leeg laten; eronder staat "Laat je het leeg, dan krijgt deze klant zijn klantnummer op
  je hoofdapparaat." (besluit PO-agent, hieronder). Na Opslaan: terug naar Klanten, met "Klant
  toegevoegd." of offline "Klant bewaard. Hij gaat mee zodra je online bent.", en de
  klant in de lijst met zijn stand. Zijn pagina is daarna alleen te lezen, met de stand
  erboven.
- **Uren** en **Kilometers** krijgen het snelformulier weer, zoals thuis. Een klant die je
  net onderweg maakte, staat er al in. Na Toevoegen staat de regel in de lijst met zijn
  stand ("Uren bewaard. Ze gaan mee zodra je online bent." / "Rit bewaard. Hij gaat mee
  zodra je online bent." offline). "Factuur maken…" staat er niet (dat is 5c).
- Geen "+" en geen Nieuwe factuur: die komen met 5c, als een meekijker ook facturen maakt.

Op het hoofdapparaat:

- Een klant, uren of een rit van onderweg komen vanzelf binnen, zonder melding. Een nieuwe
  klant gaat vóór wat hem gebruikt: hij staat eerder in de rij (volgnummer), en uren voor
  een klant van onderweg wijzen naar het item van die klant, niet naar zijn nummer op de
  meekijker. Een klant van onderweg krijgt zijn klantnummer hier, als hij er geen had.
- Wacht er iets, dan staat het bij Niet overgenomen (O08) met de reden en Overnemen, dat het
  gewone formulier opent (klant, uren of rit). Redenen, bovenop die van 5a:
  - uren voor een klant die hier niet meer bestaat: "De klant %(name)s bestaat hier niet
    meer. Kies een andere klant, dan neemt Huismus het over." (zoals de categorie);
  - uren voor een klant van onderweg die zelf wacht: "De klant %(name)s is nog niet
    overgenomen. Neem eerst de klant over, dan volgt dit vanzelf." Zodra de klant is
    overgenomen, nemen de uren zichzelf over (dezelfde ronde, of direct na Overnemen).
  - het formulier weigert: zijn eigen foutmelding (zoals 5a).
  - een nieuwere Huismus: Bijwerken (zoals 5a; een hoofdapparaat met 5a ziet een klant van
    onderweg zo).
  Een klant die intussen gearchiveerd is, neemt Huismus gewoon over: je koos hem toen hij
  nog actief was.
- In O08, O07 en H15 ("Deze week overgenomen") per soort een eigen regel: "Klant Bakkerij
  Jansen", "Uren Bakkerij Jansen · 1,5 uur", "Rit Utrecht → Amersfoort · 23 km", met de
  link naar wat het werd.

### Hoe (5b)

- **Drie soorten items erbij** (`devices/items.py`): `contact` (de velden van het formulier
  Nieuwe klant; het klantnummer alleen als je het typte), `hours` (datum, klant,
  omschrijving, uren als tekst met twee decimalen, tarief in centen) en `trip` (datum, van,
  naar, doel, km als tekst met één decimaal). Een klant gaat in het item als
  `{"id": <nummer in de kopie>}` voor een klant van het hoofdapparaat, of als
  `{"item": <id van het item>}` voor een klant van onderweg, met zijn naam erbij voor de
  zinnen.
- **`onderweg_id`** op `Contact`, `TimeEntry` en `Trip` (uniek, leeg voor de rest), zoals op
  `Expense`. `RoadItem` krijgt drie FK's erbij (`contact`, `time_entry`, `trip`, SET_NULL)
  voor de link naar wat het werd. Alleen nieuwe kolommen: er verandert geen bestaand gegeven.
- **Overnemen** (`devices/intake.py`) per soort door het gewone formulier: `ContactForm`,
  `TimeEntryForm` (met de klant van het item, ook gearchiveerd), `TripForm`. Uren waarvan de
  klant-van-onderweg nog niet binnen is (niet te lezen deze ronde) wachten nergens op: de
  volgende ronde. Elke ronde en na elk Overnemen probeert Huismus wat wacht op een klant
  opnieuw.
- **Op de meekijker** worden `contacts:create`, `hours:list` en `mileage:list` een adres van
  onderweg (`viewer_routes.ROAD`, GET en POST). Na Opslaan maakt de view een item
  (`outbox`), zoals bij uitgaven. Na elke kopie zet de meekijker de items terug in volgorde,
  de klant eerst, zodat de uren hem vinden.

### Tijdlijn, elk platform, profiel

Zoals 5a: dezelfde standen en ronde, dezelfde drie platforms. Profiel: geen nieuw onderdeel.
Uren en Kilometers op de meekijker alleen als ze in beeld zijn (zelfde `profile()`); Klanten
altijd. Geen nieuwe as, geen keuze, niets in de feedback.

### Tests (5b)

Per soort: overnemen (één keer, ook na een back-up terug), elke reden om te wachten, de
klant eerst (ook in één ronde, en uren die wachten tot de klant is overgenomen), het
klantnummer op het hoofdapparaat, een gearchiveerde klant, terugzetten op de meekijker na
een kopie, de lijsten met hun stand, het bestand van K08b met alle soorten; een browsertest:
klant en uren op de meekijker, overgenomen op het hoofdapparaat.

### Besluit PO-agent over 5b (2026-12-02, `huismus-intern/besluiten.md`)

Goedgekeurd, Design: nee getoetst. Aanpassingen: de hulptekst bij het klantnummer wordt
"Laat je het leeg, dan krijgt deze klant zijn klantnummer op je hoofdapparaat."; uren die
wachten op een klant die nog niet is overgenomen, krijgen geen Overnemen (de klant erboven
wel); uren en km in O08/H15 met de decimalen van hun eigen lijst, de pijl met verborgen
"naar" voor schermlezers; eigen uren en ritten van onderweg zijn op de meekijker alleen te
lezen met hun stand erboven; het tarief van onderweg klopt tot op de cent, met en zonder
KOR; Bestand inlezen neemt de klant vóór zijn uren over. Het besluit noemt ook
contactpersonen in het klant-item, maar het formulier Nieuwe klant heeft geen
contactpersonen (die staan alleen op Klant wijzigen, wat op de meekijker niet kan), dus het
item heeft ze ook niet.

### Wat de gebruiker merkt (5c, plan 2026-12-03)

Design: nee — de schermen zijn gekeurd in de ronde (`docs/design/ronde-74-onderweg/`):
de editor met "Alleen op dit apparaat" (O04, O06), de bevestiging bij uitgeven met het
nummer van deze reeks (O02), uitgegeven offline (O03), de factuur op de meekijker (K09),
en Niet overgenomen (O08), O07 en H15 zoals in 5a en 5b. Erbij komt alleen tekst
(hieronder). De PO-agent toetst dit "nee".

Op de meekijker:

- **Facturen** en **Offertes** krijgen "Nieuwe factuur", "Nieuwe offerte" en de "+"
  weer: de gewone editor, met artikelen, voorbeeld en "Nieuwe klant" (terug naar de
  factuur, met de klant gekozen, ook een klant van onderweg). Een concept staat in de lijst
  en boven de editor met "Alleen op dit apparaat" (slot). Het blijft op dit apparaat, ook
  als er een nieuwe kopie binnenkomt, en gaat niet naar je cloud; wijzigen en verwijderen
  kan hier. Een concept van het hoofdapparaat blijft alleen te lezen.
- **Uitgeven** (factuur) en **Verzenden** (offerte) gaan door de bestaande bevestiging, met
  het nummer uit de reeks van dit apparaat ("Hij krijgt nummer B-2026-003 en staat daarna
  vast.", "Nummer uit de reeks van deze iPad (B)", knop "Uitgeven als B-2026-003"; O02).
  Offline mag het; de bevestiging zegt dan "Je bent offline. Mailen kan zodra je internet
  hebt." Dezelfde controles als thuis (regels, klant, KOR-tekst, btw-tarieven, verlegd).
- **Daarna** is de factuur of offerte vast, ook op de meekijker: de pagina van K09 met de
  stand eronder ("Nog niet in je cloud", "Nog niet op je hoofdapparaat"; O03/O04), de knop
  Pdf (de pdf die bij het uitgeven gemaakt is) en Mailen. Melding: "Factuur B-2026-003 is
  uitgegeven." / offline erbij "Je mailt hem zodra je internet hebt." (O03).
- **Klantnummer (O06):** bevat het nummerformaat `{customer}` en heeft de klant nog geen
  klantnummer (een klant van onderweg), dan staat Uitgeven of Verzenden uit, met eronder
  "Deze klant krijgt zijn klantnummer op je hoofdapparaat. Geef de factuur uit als je
  hoofdapparaat hem heeft overgenomen." Opslaan als concept mag wel.
- **Mailen** op de meekijker, met het gewone mailformulier, voor een uitgegeven factuur of
  creditnota en een verzonden offerte, ook een van het hoofdapparaat (K09). Alleen online:
  offline staat de knop uit met "Je mailt hem zodra je internet hebt." Geen herinnering.
  Wat je mailt, staat daarna op de pagina van het document zoals thuis ("Gemaild op …").
- **Niet op de meekijker** (ook niet als knop): creditnota, Toch bewerken, betaling,
  herinnering, Kopiëren, Periodiek, een offerte accepteren, afwijzen of omzetten, en
  "Factuur maken…" bij Uren (voorstel: later, zie de vragen).

Op het hoofdapparaat:

- Een factuur of offerte van onderweg komt vanzelf binnen, **precies zoals hij is**: met
  het nummer van de meekijker, zijn snapshots (bedrijf, klant, KOR-tekst), regels, btw per
  tarief, en de pdf zoals de klant hem kreeg (de pdf-knop en Mailen sturen hem, zoals het
  origineel van een import). De klant van onderweg gaat voor. Daarna is het een gewone
  factuur: betaling, herinnering, creditnota en Toch bewerken doe je hier.
- **Uitgebracht is overnemen** (besluit 2026-12-01): een andere KOR-keuze of instelling
  houdt hem niet tegen (de snapshot zegt hoe hij was); valt hij in een btw-periode die je
  al aangaf, dan zegt de btw-aangifte dat zoals bij elke wijziging in een afgesloten
  periode. Hij wacht alleen:
  - op zijn klant van onderweg die zelf wacht ("De klant %(name)s is nog niet overgenomen.
    Neem eerst de klant over, dan volgt dit vanzelf.", zonder Overnemen, zoals uren);
  - bij een nieuwere Huismus (Bijwerken, zoals 5a);
  - als zijn nummer hier al bij een ander document staat, of als de bedragen niet kloppen
    met zijn regels (een beschadigd item). Nieuwe reden, zonder Overnemen (zie vraag 5).
- **Een mail van onderweg** komt bij het document als verstuurde mail (gelukt of niet),
  zoals thuis.
- O08, O07 en H15 krijgen per soort een regel: "Factuur B-2026-003 · Café De Zwaluw ·
  € 486,00", "Offerte B-OFF-2026-001 · Café De Zwaluw · € 1.210,00", "Mail factuur
  B-2026-003 aan info@dezwaluw.nl", met de link naar het document.

### Hoe (5c)

- **Concepten blijven op de meekijker.** Ze zijn gewone rijen in de database van de
  meekijker, met `onderweg_id`. Vlak voor een nieuwe kopie wordt neergezet (binnen de poort
  van `apply`) bewaart Huismus ze in `devices-onderweg/concepten.json` (nooit in de cloud,
  een kopie of back-up), en zet ze er daarna met dezelfde id's terug. Rijen die de meekijker
  zelf maakt, krijgen id's vanaf 1 000 000 000 (de teller van SQLite na elke kopie
  opgehoogd), zodat ze nooit botsen met die van het hoofdapparaat: de editor die open staat,
  blijft werken als er intussen een kopie binnenkomt.
- **Nummers zonder gat en nooit twee keer.** De meekijker geeft alleen uit in een verzoek
  dat uitgeeft of verzendt op deze meekijker (`sync.viewer_may_issue`), uit zijn eigen reeks
  (`B`). Zijn teller staat in de kopie (`NumberSequence`, reeks `B`), maar de kopie kan
  achterlopen: daarom houdt de meekijker ook zelf bij hoe ver hij is
  (`devices-onderweg/reeks.json`) en zet hij de teller na elke kopie op het hoogste van de
  twee. Het hoofdapparaat zet bij overnemen de teller van die reeks ook bij.
- **Twee soorten items erbij**, plus een voor mail (`devices/items.py`): `invoice` en
  `quote` (de velden van het document, de regels met hun regeltotaal, de snapshots, de
  totalen, de btw per tarief, de reeksteller, de klant als `{"id": …}` of `{"item": …}`, en
  de pdf als bestand), en `mail` (het document als `{"id": …}` of `{"item": …}`, aan, bcc,
  onderwerp, tekst, tijd, gelukt of de fout, de namen en sha256 van de bijlagen).
- **Overnemen** (`devices/intake.py`, nieuw `devices/road_documents.py`): het document als
  concept met zijn regels, dan in één transactie naar uitgegeven of verzonden met de
  snapshots van het item; de totalen opnieuw met de ene totaalfunctie (harde regel 4) en
  vergeleken met het item tot op de cent; de btw per tarief via `store_vat_rows`; de pdf als
  origineel (`Attachment` soort `original_pdf`). Het document krijgt `onderweg_id` (nieuwe
  kolom, uniek, leeg voor de rest; alleen een nieuwe kolom, er verandert geen bestaand
  gegeven). `RoadItem` krijgt FK's `document` en `email`.
- **Op de meekijker** worden `documents:create`, `quotes:create` en hun voorbeelden een adres
  van onderweg; `documents:edit`, `quotes:edit`, `documents:issue`, `quotes:send`, het
  verwijderen en de mail-adressen een adres van onderweg **per document**: alleen voor een
  concept van dit apparaat (mailen: elk uitgegeven of verzonden document). De middleware
  weigert de rest zoals nu.

### Tijdlijn, elk platform, profiel (5c)

Tijdlijn zoals 5a, met het concept ervoor: "Alleen op dit apparaat" → uitgeven → "Nog niet
in je cloud" → "Nog niet op je hoofdapparaat" → weg (overgenomen) of "Je hoofdapparaat kon
dit niet overnemen. Bekijk het daar.". Mailen: offline uit; online meteen, de mail gaat als
item mee.

Elk platform: Docker, de Mac-app en de Windows-app als meekijker maken de pdf zelf
(WeasyPrint) en mailen zelf; als hoofdapparaat nemen ze over zoals in 5a. De app voor
iPhone en iPad is stap 6 (met het terugvalpad voor de pdf, besluit 2026-12-01).

Profiel: geen nieuw onderdeel. Offertes op de meekijker alleen als Offertes in beeld is
(`profile()`); Facturen altijd. Elke btw-situatie, met de velden en controles van die
situatie. Geen nieuwe as, geen keuze, niets in de feedback.

### Tests (5c)

Eerst (domein): nummers op de meekijker (de reeks `B`, zonder gat, nooit twee keer ook als
de kopie achterloopt, niet buiten uitgeven-onderweg, niet voor een concept van het
hoofdapparaat), overnemen (één keer, ook na een back-up terug; precies zoals hij was; de
totalen tot op de cent; met en zonder KOR, ook als de KOR intussen anders staat; met een klant
van onderweg in dezelfde ronde en als die wacht; elke reden om te wachten; de pdf als
origineel), de offerte, de mail (op een document van onderweg en van het hoofdapparaat,
gelukt en mislukt), concepten na een kopie terug met dezelfde id, het bestand van K08b met
documenten. Pagina's: O02, O03, O04, O06 en K09 met Mailen, en de check uit stap 4 (geen
formulier naar een geweigerd adres). Browsertest: een factuur op de meekijker maken en
uitgeven als B-…, overgenomen op het hoofdapparaat.

### Open vragen (5c) voor de PO-agent

1. **"Factuur maken…" bij Uren** naar later (een eigen issue)? Het koppelt uren van het
   hoofdapparaat aan een factuur van onderweg, dus het hoofdapparaat zou bestaande uren
   moeten wijzigen bij overnemen. Advies: later.
2. **Concepten bij Opnieuw koppelen en Een back-up terugzetten (K08):** ze gaan dan weg (ze
   staan alleen op dit apparaat). Advies: de dialoog zegt het erbij: "%(n)s concepten van dit
   apparaat gaan dan weg." / "%(n)s drafts on this device will be gone."; ze tellen niet mee
   in "staan nog niet in je cloud" en gaan niet in het bestand van K08b.
3. **Mailen op de meekijker** ook voor een factuur, creditnota of offerte van het
   hoofdapparaat (K09 toont Mailen), niet voor een herinnering? Advies: ja.
4. **De pdf van onderweg op het hoofdapparaat** als de pdf van het document (Pdf en Mailen
   sturen hem), zonder "Origineel uit Moneybird" en "Opnieuw gegenereerd": één regel bij
   Documenten zoals bij elke factuur. Advies: ja.
5. **Een nieuwe reden** voor een factuur of offerte die niet kan: "Nummer %(number)s staat
   hier al bij een ander document." en "De bedragen kloppen niet met de regels.", zonder
   Overnemen (Huismus mag hem niet aanpassen en geen tweede keer hetzelfde nummer geven).
   Dit kan alleen bij een beschadigd item of een fout; wat doet de gebruiker? Advies: de zin
   eindigt met "Neem contact op via Hulp." Of anders?
6. **Een klant van het hoofdapparaat zonder klantnummer** bij `{customer}` (bijvoorbeeld uit
   een import): de meekijker deelt geen klantnummers uit. Advies: Uitgeven uit, met "Deze
   klant heeft nog geen klantnummer. Hij krijgt het op je hoofdapparaat; geef de factuur
   daar uit."
7. **Een verzonden offerte van onderweg** is op de meekijker vast (een item verandert
   nooit), terwijl thuis een verzonden offerte te wijzigen blijft. Advies: akkoord; wijzigen
   doe je op het hoofdapparaat zodra hij binnen is.

### Besluit PO-agent over 5c (2026-12-03, `huismus-intern/besluiten.md`)

Goedgekeurd, Design: nee getoetst. In O02 "Nummer uit de reeks van dit apparaat (B)" (niet
"deze iPad"), knoppen "Uitgeven als B-2026-003" en "Verzenden als B-OFF-2026-001". De vragen:
(1) "Factuur maken…" bij Uren later; (2) concepten gaan weg bij Opnieuw koppelen en Een back-up
terugzetten, met "1 concept van dit apparaat gaat dan weg." / "%(n)s concepten …", en in de
dialoog Dit apparaat ontkoppelen "… staan alleen op dit apparaat en gaan niet mee."; niet in
K08b, niet in de telling; (3) Mailen ook voor documenten van het hoofdapparaat, geen
herinnering; "Gemaild op …" blijft na een kopie staan tot het hoofdapparaat de mail heeft; een
mail van een document van onderweg volgt dat document vanzelf; (4) de pdf van onderweg is de
pdf van het document, één regel bij Documenten; na Toch bewerken de twee bestaande regels zoals
bij een CSV-import; (5) nieuwe redenen "Nummer %(number)s staat hier al bij een ander
document." en "De bedragen kloppen niet met de regels.", met "Huismus past een uitgegeven
document niet aan. Meld het met de knop Feedback.", zonder Overnemen; (6) een klant van het
hoofdapparaat zonder klantnummer: "Deze klant heeft nog geen klantnummer. Geef hem er een op je
hoofdapparaat, bij Klant wijzigen. Daarna kun je hier uitgeven." (offerte: "verzenden"); O06
krijgt een offerte-variant; (7) een verzonden offerte van onderweg is vast op de meekijker.
Erbij: een concept waarvan de klant op het hoofdapparaat weg is, blijft staan met de klant leeg
("De klant van dit concept bestaat niet meer op je hoofdapparaat. Kies een andere klant.");
een concept volgt de instellingen van de nieuwste kopie; tests met en zonder KOR (de snapshot
telt).

## Stap 6: de app voor iPhone en iPad (plan, 2026-12-03)

Na stap 5 werkt een tweede computer of Docker als meekijker. Stap 6 brengt dezelfde
meekijker naar de iPhone en iPad: Huismus zelf, in een app, zonder internet te gebruiken
behalve voor je cloud en mailen. De proef (stap 2, hierboven) liet zien wat er op iOS niet
is: pyrage, WeasyPrint, lxml en pillow-heif. Stap 6 vangt die vier op en bouwt de app.

### Wat de gebruiker merkt

- **Op de iPhone en iPad:** je installeert de app Huismus. Bij de eerste start zie je K00
  ("Koppelen met je hoofdapparaat"); er is geen "Nieuwe administratie" en geen "Back-up
  terugzetten": de app is altijd een meekijker. Je kiest Dropbox of WebDAV (geen Map: een
  app op iOS kan niet in een map van je computer kijken), vult de koppelcode en de
  herstelcode in (K01 tot K03), en de eerste kopie komt binnen. Daarna is het dezelfde
  meekijker als op een computer: alles lezen, en onderweg een uitgave met bonnetje, een
  klant, uren, een rit, een offerte of een factuur toevoegen.
- **Inloggen:** zoals de desktop-app: de app opent Huismus zonder wachtwoord (een token per
  start); de iPhone zelf is je slot. "Wachtwoord" bij Instellingen staat er niet.
- **Een bonnetje:** de knop Bestand kiezen opent de keuze van iOS (Foto maken,
  Fotobibliotheek, Bestanden). Een foto komt als JPG binnen. Een HEIC uit Bestanden krijgt de
  bestaande zin voor een verkeerd bestandstype (besluit PO-agent 2026-12-01), nooit stil een
  leeg bonnetje.
- **De pdf (terugvalpad, besluit PO-agent 2026-12-01):** een factuur of offerte die je op de
  iPhone of iPad uitgeeft, krijgt zijn pdf van je hoofdapparaat, uit de snapshot van de
  iPad. Tot die er is, staat op de plek van de knop Pdf "De pdf maakt je hoofdapparaat,
  Huismus thuis." Mailen kies je wel op de iPad; het hoofdapparaat mailt zodra hij de pdf
  heeft. De zeven standen en teksten staan in het besluit van 2026-12-01 en komen in het
  design (6b). Het voorbeeld (de pdf van een concept) laat de app als pagina zien, niet als
  pdf.
- **Wat de app niet doet** (zoals elke meekijker, "Dit doe je op je hoofdapparaat."): ook de
  e-factuur (UBL) en de auditfile niet, want daarvoor is lxml nodig. De e-factuur bij een
  factuur van onderweg maakt het hoofdapparaat, net als de pdf.

### In vier delen, elk los te mergen

- **6a: versleuteling zonder pyrage** (`huismus/core/age.py`). Een eigen schrijver en lezer
  van het open age-formaat, voor de herstelcode (scrypt) en voor de sleutel van de kopie
  (X25519), met `hashlib.scrypt` en `cryptography`. Huismus kiest hem alleen als pyrage er
  niet is; desktop en Docker houden pyrage. Tests in twee richtingen tegen pyrage (0 B,
  1 B, precies 64 KB, 64 KB + 1, 200 KB), fout wachtwoord, verkeerde sleutel, een
  beschadigde header, payload, laatste blok en afgekapt bestand weigeren netjes; dezelfde
  grens op de werkfactor (`MAX_WORK_FACTOR`). Gaat langs `review-veiligheid`.
  Design: nee — geen UI.
- **6b: een meekijker zonder pdf.** Een meekijker weet of hij pdf's kan maken (WeasyPrint
  aanwezig). Zonder: uitgeven en verzenden zetten geen pdf in het item; Mailen wordt een
  opdracht in het item; het hoofdapparaat maakt bij overnemen de pdf uit de snapshot (harde
  regel 5, ook het logo uit de snapshot), mailt als er een opdracht is, en legt de mail vast
  zoals elke mail. De standen 1 tot 7 van het besluit op de iPad. Ook: wat lxml nodig heeft
  (e-factuur, auditfile) en HEIC staan op zo'n meekijker niet als knop. Te bouwen en te
  testen op Linux door de pdf-functie in de tests uit te zetten.
  Design: ja — een nieuwe regel in O02, de plek van de knop Pdf, de stand "Je hoofdapparaat
  mailt hem zodra hij de pdf heeft gemaakt.", Opnieuw mailen; ronde
  `docs/design/ronde-74-ipad/`.
- **6c: de app.** Een Briefcase-project in `ios/` (BeeWare, zoals de proef): een Toga-app met
  één WebView die Huismus opent op `127.0.0.1` met een vrije poort en een token per start,
  zoals de desktop-app (`desktop/server.py`, `huismus/core/desktop.py`). Data in de map van
  de app (niet in iCloud-back-up van het toestel: de administratie staat al op je
  hoofdapparaat en in je cloud). Alleen meekijker: de eerste start toont K00 zonder de keuzes
  voor een hoofdapparaat. Een workflow `ios.yml` bouwt de app op een Mac van GitHub en draait
  in de simulator van iPhone en iPad: starten, koppelen met een nepcloud (WebDAV in de
  runner), een kopie van de desktop ontsleutelen, een uitgave toevoegen en het item
  versleutelen, en schermafbeeldingen. Alleen als `ios/` of de code verandert, niet bij elke
  PR. Design: ja voor K00 zonder hoofdapparaat-keuzes en K01 zonder Map (alleen die twee
  artboards; de rest is de meekijker die er al is). App-icoon: dat van de desktop-app.
- **6d: TestFlight en de App Store.** Ondertekenen met het Apple-account van de eigenaar,
  een build naar TestFlight, HEIC en de foto-kiezer op een echt toestel, en pas daarna de
  App Store. **Gaat eerst langs de eigenaar** (escalatielijst punt 5, en de sleutels van het
  Apple-account komen als secret in GitHub, nooit in de chat). De privacyverklaring voor de
  App Store: Huismus verzamelt niets; verkeer alleen naar je eigen cloud en je mailserver.

### Elk platform

- **Docker, Mac-app, Windows-app:** niets verandert voor wie ze gebruikt, behalve dat ze als
  hoofdapparaat een factuur van een iPhone of iPad overnemen, er de pdf (en e-factuur) bij
  maken en hem mailen als de iPad dat vroeg (6b). Een Mac- of Windows-app als hoofdapparaat
  doet dat alleen als hij open is (stand 7 van het besluit; de hulp zegt al dat een Pi of
  Docker sneller is).
- **iPhone en iPad:** de app, altijd meekijker.
- **Android:** niet (besluit eigenaar 2026-12-01).

### Plaats in het profiel

Geen nieuw onderdeel en geen nieuwe as: de app is een meekijker, met hetzelfde `profile()`
uit de kopie. Elke btw-situatie hetzelfde als op een andere meekijker. Niets in de feedback
(de app stuurt geen feedback met een platform erin; "iOS" mag als platform mee zoals
"Mac" en "Windows" nu, als de PO-agent dat goed vindt, zie vraag 4).

### Tijdlijn (loopt zonder klik, alleen wat nieuw is)

Op de iPad, na Uitgeven of Verzenden: "Nog niet in je cloud" → "Nog niet op je
hoofdapparaat" → (kopie met de pdf) knop Pdf verschijnt. Na Mailen: "Je hoofdapparaat mailt
hem zodra hij de pdf heeft gemaakt." → "Gemaild op …" of "Mailen is niet gelukt: <reden>.
Probeer het opnieuw." met Opnieuw mailen. Op het hoofdapparaat: geen melding bij een gelukte
mail; een mislukte mail van een iPad-opdracht staat zoals elke mislukte mail bij het
document.

De app zelf: bij openen "Huismus start…" (zoals de desktop-app), daarna de stand van de
kopie zoals op elke meekijker. Op de achtergrond doet iOS niets: wat in het uitbakje staat,
gaat mee als je de app weer opent (zoals een desktop-app als meekijker die dicht is,
besluit 2026-12-02).

### Tests

6a: zie hierboven, ook met hypothesis over willekeurige lengtes. 6b: domein eerst
(overnemen zonder pdf maakt hem uit de snapshot, ook met een ander logo en andere
instellingen thuis; de mail-opdracht één keer, ook na een back-up terug; mislukt en opnieuw;
met en zonder KOR), pagina's van de standen, browsertest: een factuur op een meekijker
zonder pdf uitgeven en mailen, overgenomen en gemaild op het hoofdapparaat. 6c: de workflow
in de simulator; `--check` van de app ook op Linux (Django start met de instellingen van de
app, zonder WeasyPrint, lxml, pyrage en pillow-heif).

### Open vragen voor de PO-agent

1. **Volgorde en delen:** 6a, 6b, 6c, 6d, elk een eigen PR; 6b en 6c zijn een grote wijziging
   met UI (flow naar de eigenaar)? Advies: ja.
2. **Geen Map op iOS** (K01 alleen Dropbox en WebDAV). Advies: ja; iCloud Drive kan de Pi niet
   bereiken en een map van je Mac is op de iPad niet te zien.
3. **Alleen meekijker:** de app kan nooit hoofdapparaat zijn (geen pdf, geen import, geen
   auditfile). Advies: ja; K00 zonder "Nieuwe administratie" en "Back-up terugzetten".
4. **Feedback** vanuit de app: platform "iOS" mee, zoals "Mac" en "Windows"? Advies: ja.
5. **`cryptography`** als nieuwe afhankelijkheid: alleen in de app en in de tests (groep
   `ios` en `dev`), niet in Docker en de desktop-apps (die houden pyrage). Advies: ja.
6. **Voorbeeld** van een concept op de iPad: de pagina in plaats van een pdf, met boven "Zo
   ziet hij er ongeveer uit; de pdf maakt je hoofdapparaat." Advies: ja (design 6b).
7. **Wachtwoord:** geen wachtwoord in de app (de iPhone is het slot), zoals de desktop-app
   zonder ingesteld wachtwoord. Een eigen Face ID-slot later, als iemand erom vraagt.
   Advies: ja.

### Besluit PO-agent over stap 6 (2026-12-03, `huismus-intern/besluiten.md`)

Goedgekeurd met aanpassingen; de vragen alle zeven volgens advies (4: "Draait op" krijgt
"App op iPhone of iPad" / "App on iPhone or iPad", ook in het formulier van de site; 6: "Zo
ziet hij er ongeveer uit. De pdf maakt je hoofdapparaat, Huismus thuis."). Aanpassingen:

- **6a:** de eigen versleuteling kiest de app met een instelling (`HUISMUS_OWN_AGE`), nooit
  omdat pyrage niet te laden is: Docker en de desktop vallen nooit stil terug.
- **6b:** het hoofdapparaat zet de pdf van elk uitgegeven document en elke verzonden offerte
  in de kopie, één keer per versie (niet elke ronde opnieuw). Mailen op iOS is altijd een
  opdracht aan het hoofdapparaat, ook voor een document van thuis (de e-factuur heeft lxml
  nodig). Wat de app niet kan (e-factuur, auditfile, rapport-pdf's, Word, een XML-bonnetje)
  is geen knop; een test opent elke pagina van `test_every_page` op een meekijker zonder
  WeasyPrint en lxml en faalt op een link of formulier naar zo'n adres of een 500. De ronde
  toont ook Pdf en Mailen bij een factuur van thuis.
- **6c:** `target=_blank` en Dropbox koppelen openen in Safari; downloaden (ook "Bewaren als
  bestand", K08b) via het deelvenster van iOS; bijwerken via de App Store (geen eigen
  updatecheck, K07 met de App Store-tekst, K10 zonder Updates en Wachtwoord); de datamap
  buiten de back-up van het toestel, omdat een oude iPhone-back-up terugzetten nummers uit
  de reeks `B` twee keer zou uitgeven (getest), met de bestandsbescherming van iOS aan;
  `review-veiligheid`. Design: vier artboards (K00, K01, K07, K10). `ios.yml` op PR's die
  `ios/`, `core/age.py` of `devices/` raken en op `main`; `--check` van de app als
  pytest-test; de app gebruikt de versies uit `uv.lock`. Stap 6 als mijlpaal in `SPEC.md`
  in de PR van 6c.
- **6d:** langs de eigenaar: de eerste publicatie in de App Store (met privacyverklaring die
  de feedback noemt, Apples vraag over versleuteling, wie de app ziet) en een openbare
  TestFlight-link. TestFlight alleen voor de eigenaar mag zonder vraag. Sleutels als secret
  in GitHub, nooit in de chat.

### Stap 6b: een meekijker zonder pdf (plan, 2026-12-03)

Design: ja — `docs/design/ronde-74-ipad/` (P01 tot P11: de zeven standen, Mailen als
opdracht, een factuur van thuis, het voorbeeld als pagina, wat geen knop is, Engels).

**Wat de gebruiker merkt.** Op 6b zelf nog niets: Docker en de desktop-apps maken altijd
zelf pdf's, en de app (6c) bestaat nog niet. Wat 6b bouwt, loopt pas in de app, en in de
tests en `verify-e2e` met de instelling van de app. Op het hoofdapparaat: met een
meekijker zonder pdf gekoppeld zet hij de pdf van elk uitgegeven document in de kopie, en
mailt hij wat de iPad vroeg; je ziet daar niets nieuws (een gelukte mail staat in de
tijdlijn, een mislukte zoals elke mislukte mail).

**Hoe.**

1. **Eén instelling van de app,** `HUISMUS_MAKES_FILES` (standaard aan; de app en de
   tests zetten hem uit), zoals `HUISMUS_OWN_AGE` in 6a: nooit omdat WeasyPrint of lxml
   niet te laden is. Uit betekent: geen pdf, geen e-factuur, geen Word, geen auditfile,
   geen XML of HEIC als bonnetje. `huismus/core/abilities.py` zegt het; templates lezen
   het via een contextprocessor. Alleen een meekijker kan het uit hebben: een
   installatie zonder die bestanden is altijd een meekijker (6c, K00).
2. **Uitgeven en verzenden** op zo'n meekijker: zoals 5c, maar zonder pdf in het
   document en in het item. Het hoofdapparaat neemt hem over zoals nu (zonder pdf maakte
   hij hem al uit de snapshot, bij elke klik).
3. **Mailen** is daar altijd een opdracht: het bestaande formulier, Versturen schrijft
   een item `mail_request` (document, aan, onderwerp, tekst, kopie aan mij, e-factuur).
   Het hoofdapparaat verstuurt hem met `send_document()` (dus ook de e-factuur en de
   pdf uit de snapshot), legt hem vast als `EmailLog` met het id van het item, en
   neemt het item over. Gelukt of niet: één poging per opdracht. Een opdracht voor een
   document van onderweg wacht op dat document (zoals de mail van 5c). Eén keer: het id
   staat op de `EmailLog` en de `RoadItem`; de meekijker haalt het item uit de cloud
   zodra de kopie het heeft (zoals elk item). Opnieuw mailen is een nieuwe opdracht.
4. **De kopie krijgt de pdf's.** De meekijker zegt in zijn "laatst gezien"-bestand in de
   cloud dat hij geen pdf's maakt. Is er zo'n meekijker gekoppeld, dan zet het
   hoofdapparaat elke ronde de pdf's die nog ontbreken in een eigen map
   (`devices-pdf/`, net als de andere `devices*`-mappen niet in de back-up), nieuwste
   eerst en hoogstens 25 per ronde, zodat een ronde kort blijft. Eén per versie: de naam
   is het document en een hash van wat de pdf bepaalt (snapshots, regels, nummer, en
   het huidige logo als de snapshot er geen heeft). Na "Toch bewerken" en opnieuw
   uitgeven komt er een nieuwe; een oude die geen document meer heeft, gaat weg. De
   bestanden gaan mee in de kopie zoals bonnetjes (één keer, op hash).
5. **Op de meekijker:** Pdf opent de pdf uit de kopie (of het origineel, voor een
   geïmporteerd document of een van onderweg); zonder pdf de zin van stand 2. Voorbeeld
   van een concept: het sjabloon als pagina (P09). De stand van een opdracht komt uit
   het uitbakje (stand 3) of uit de kopie (`EmailLog`: stand 4 of 6).
6. **Wat geen knop is** (P10): de links naar e-factuur, auditfile, rapport-pdf's,
   Word-bestanden en een e-factuur inlezen staan er niet als het uit staat; die adressen
   geven 404. HEIC en XML staan niet in de bestandskeuze van een bonnetje en krijgen de
   bestaande zin voor een verkeerd bestandstype.

**Tijdlijn** (loopt zonder klik): zie "Tijdlijn" van stap 6 hierboven; elke stand staat
in het design.

**Elk platform.** Docker, Mac- en Windows-app: als hoofdapparaat punt 3 en 4; als
meekijker niets anders (ze maken pdf's). iPhone en iPad: alles hierboven, met 6c. Windows
of Mac als hoofdapparaat doet 3 en 4 alleen als de app open is (stand 7).

**Profiel.** Geen onderdeel, geen as; niets in de feedback.

**Tests.** Domein eerst: overnemen zonder pdf en de pdf in de kopie uit de snapshot, ook
met een ander logo en andere instellingen thuis, met en zonder KOR; één pdf per versie,
een nieuwe na Toch bewerken; hoogstens 25 per ronde; de opdracht één keer (ook als hij
twee keer in de cloud staat), mislukt en opnieuw; wacht op zijn document. Pagina's van
de standen. Een test over elke pagina van `test_every_page` op een meekijker met de
instelling uit: geen link of formulier naar wat niet kan, geen 500. Browsertest: een
factuur uitgeven en mailen op een meekijker zonder pdf, overnemen en mailen op het
hoofdapparaat, de pdf terug op de meekijker.

**Open vragen voor de PO-agent.**

1. Hoogstens 25 pdf's per ronde, nieuwste eerst: goed? Een Pi met 500 facturen is dan na
   20 rondes klaar; tot dan stand 2 bij oudere facturen.
2. Zolang een opdracht klaarstaat geen knop Mailen (P04), zodat er geen twee opdrachten
   zijn. Goed?
3. Opnieuw mailen staat in de rode melding (P07), niet bovenaan bij de knoppen. Goed?
4. Een back-up van het hoofdapparaat terugzetten van vóór de mail, terwijl de iPad het
   item nog niet uit de cloud haalde: dan mailt hij nog een keer. Klein venster (minuten);
   geen eigen voorziening. Goed?

**Gebouwd in 6b, en wat 6c meeneemt** (review-spec, 2026-12-03):

- De weg zonder bestanden is getest met de instelling uit, op Linux mét WeasyPrint, lxml en
  pillow-heif. Bovenaan geïmporteerd staan ze nog in `reports/views.py`,
  `expenses/einvoice_expense.py`, `documents/ubl.py` (ook gebruikt door het mailformulier),
  `core/xaf.py` en `expenses/receipts.py`; alleen `documents/pdf.py` importeert WeasyPrint
  pas bij gebruik. 6c maakt ze lazy, met de `--check` van de app zonder die pakketten.
- Een HEIC- of XML-bonnetje krijgt "Kies een PDF-, PNG- of JPG-bestand.": de bestaande zin
  noemt HEIC en XML als toegestaan, wat op de app niet klopt.
- De kopie is voor elke meekijker gelijk: met een iPad gekoppeld krijgt een Docker- of
  desktop-meekijker de pdf's ook (wat extra verkeer, geen fout).
- Voor 6c: "App op iPhone of iPad" bij "Draait op" in de feedback (ook op de site), stap 6
  als mijlpaal in `SPEC.md` (met de pdf-weg, mailen als opdracht en `HUISMUS_MAKES_FILES`),
  en de hulp (`docs/hulp/apparaten.*.md`) over de pdf van je hoofdapparaat en stand 7.

### Stap 6c: de app (plan, 2026-12-06)

Design: ja — `docs/design/ronde-74-ios/` (K00, K01, K07 en K10 in de app; besluit stap 6,
punt D).

**Wat de gebruiker merkt.** Op iPhone en iPad een app Huismus. Bij openen "Huismus
start…", daarna K00: alleen koppelen. K01 tot K04 zoals op elke meekijker, maar alleen
Dropbox en WebDAV. Daarna de meekijker van stap 4, 5 en 6b. Een link naar buiten
(`target="_blank"`: Dropbox, bronnen, de site) opent in Safari. Downloaden (Excel,
"Bewaren als bestand" van K08b, een pdf uit de kopie) opent het deelvenster van iOS. K07
zegt "Werk de app bij in de App Store"; K10 heeft geen Updates en geen Wachtwoord, wel de
versie. Op Docker, de Mac- en de Windows-app verandert niets, behalve "App op iPhone of
iPad" bij "Draait op" in het feedbackformulier (ook op de site).

**Hoe.**

1. **Eén instelling, `HUISMUS_IOS`** (zoals `HUISMUS_DESKTOP`): alleen de app zet hem.
   Hij zet ook `HUISMUS_OWN_AGE` en `HUISMUS_MAKES_FILES=false`, en het venster-token
   van de desktop. Met hem: K00 zonder de keuzes voor een hoofdapparaat, K01 zonder Map,
   K07 met de App Store, K10 zonder Updates en Wachtwoord, geen updatecheck, en de
   adressen van Updates, Wachtwoord, nieuwe administratie, importeren en back-up
   terugzetten geven 404. Een context-variabele `ios` voor de templates.
2. **Downloaden:** op iOS houdt een middleware een antwoord met `Content-Disposition:
   attachment` tegen: hij zet het bestand in een tijdelijke map van de app, vraagt de app
   het deelvenster te tonen, en geeft `204` terug, zodat de pagina blijft staan. Op Linux
   te testen met een nep-deelvenster.
3. **Het project in `ios/`:** `pyproject.toml` voor Briefcase (bundle-id `nl.mijnhuismus.huismus`,
   app-icoon van de desktop-app), `ios/huismus_ios/app.py`: een Toga-app met één WebView,
   Django op `127.0.0.1` op een vrije poort (de server van `desktop/server.py`), het
   token per start, en de map van de app (`Application Support/Huismus`) met
   `NSURLIsExcludedFromBackupKey`. De `WKUIDelegate` opent `target="_blank"` in Safari.
   `ios/maak.py` schrijft de afhankelijkheden uit `uv.lock` (zonder WeasyPrint, lxml,
   pyrage, pillow-heif, gunicorn; met `cryptography`) en kopieert `huismus/` erin.
4. **Lazy imports:** WeasyPrint, lxml en pillow-heif pas bij gebruik (`reports/views.py`,
   `expenses/einvoice_expense.py`, `documents/ubl.py`, `core/xaf.py`,
   `expenses/receipts.py`), zodat Huismus zonder die pakketten start.
5. **Controle op Linux** (pytest): Huismus start met de instellingen van de app in een
   apart proces waarin WeasyPrint, lxml, pyrage, pillow-heif en gunicorn niet te laden
   zijn; K00, K01, K07, K10 en een download op die instellingen.
6. **`ios.yml`** op een Mac van GitHub, op PR's die `ios/`, `huismus/core/age.py` of
   `huismus/devices/` raken en op `main`: de app bouwen, de tests in de app draaien in
   de simulator van iPhone en iPad (Django start; koppelen met een WebDAV-server in de
   runner; een kopie van Huismus op Linux ontsleutelen; een uitgave toevoegen en het
   item versleutelen; de datamap buiten de back-up), en schermafbeeldingen van K00.
7. **`SPEC.md`:** stap 6 als mijlpaal M49.

**Tijdlijn** (loopt zonder klik): "Huismus start…", dan K00 of de stand van de kopie,
zoals op elke meekijker (stap 6, "Tijdlijn"). Op de achtergrond niets.

**Elk platform.** iPhone en iPad: alles hierboven. Docker, Mac- en Windows-app: alleen
de keuze "App op iPhone of iPad" in de feedback. Android niet.

**Profiel.** Geen onderdeel, geen as; feedback alleen "App op iPhone of iPad".

**Open vragen voor de PO-agent.**

1. "Zo begin je →" op K00 gaat naar de hulp over Apparaten op de site
   (`mijnhuismus.nl`), in Safari. Goed?
2. De regel met de versie op K10 (in de plaats van Updates). Goed?
3. Downloaden via het deelvenster met `204` terug (de pagina blijft staan). Goed?
4. De bundle-id `nl.mijnhuismus.huismus` en de naam "Huismus" in de App Store-lijst komen in
   6d; nu alleen in de simulator. Goed?

**Gebouwd in 6c, en wat 6d meeneemt** (review-spec en PO-agent, 2026-12-06,
`huismus-intern/besluiten.md`):

- De keuze "App op iPhone of iPad" staat in de feedback van de app en in de plugin
  huismus-formulier 1.9.0. In het formulier op de site (`website/question.py`) komt hij in
  de PR van 6d, pas nadat de eigenaar de keuzelijst van Contact Form 7 op WordPress heeft
  aangevuld (README van de plugin in huismus-intern).
- In de simulator koppelt de app met een kopie in een map (alleen een testopstelling; in
  de app staat Map niet op K01 en wordt geweigerd). **Vóór de eerste TestFlight-build:**
  koppelen in de simulator met een WebDAV-server over HTTPS op de runner, met een eigen
  certificaat dat de simulator vertrouwt (`xcrun simctl keychain add-root-cert`).
  **Vóór de App Store:** Dropbox koppelen via Safari en terug in de app, op een echt
  toestel, samen met HEIC en de foto-kiezer.
- De hulp over de app (ook de pdf van je hoofdapparaat en stand 7) komt met 6d, niet
  eerder (PO-agent 2026-12-06).
- De bundle-id in de simulator is `nl.mijnhuismus.huismus-ios` (Briefcase maakt hem uit
  de naam van de app); 6d legt hem vast, met de eigenaar.
- `cryptography` bestaat voor iOS alleen in de versies die BeeWare bouwt; de app gebruikt
  daarvan de nieuwste (`ios/maak.py`, `IOS_BUILDS`), niet die van `uv.lock`. Die versie
  kijkt 6d na op bekende kwetsbaarheden, vóór de App Store.
- Uit 6f (PO-agent 2026-12-07): de pagina met licenties in de app noemt GLib, Pango en
  FriBidi (LGPL; de bouw staat in `ios/pango/`, dus je kunt de bibliotheek zelf opnieuw
  bouwen en vervangen), FreeType (FTL, met vermelding), Fontconfig, HarfBuzz en de letters
  (SIL OFL 1.1). Op een echt toestel meten hoe lang de eerste pdf na een start duurt; is
  dat merkbaar, dan laadt de app WeasyPrint na de start alvast, zonder iets in beeld. De
  bibliotheek voor een toestel bouwt `ios/pango/bouw.sh iphoneos` (`HUISMUS_IOS_SDK`).

## 6e: beginnen op je telefoon (eigenaar, 2026-12-03)

Besluit van de eigenaar (`huismus-intern/besluiten.md`, 2026-12-03): eerst #74 af, en de app
wordt de eerste kennismaking. Je downloadt de app en begint meteen; je computer voeg je later
toe als hoofdapparaat. Dit vervangt uit het besluit over stap 6 dat K00 in de app alleen
koppelen toont. Volgorde: 6b, 6c, **6e**, 6f (pdf en mailen op de iPhone zelf, 2026-12-06),
dan 6d (de App Store pas als je op je telefoon kunt beginnen; TestFlight alleen voor de
eigenaar mag eerder).

### Wat de gebruiker merkt

1. **Downloaden en welkom.** K00 vraagt of je Huismus al op een computer hebt. "Ja" is het
   koppelen van 6c. "Nog niet" start de welkomstvragen op de telefoon (bedrijfsnaam, KOR of
   btw, wat je bijhoudt).
2. **Alvast werken, zonder hoofdapparaat.** Een uitgave met bonnetje, een klant, uren, een
   rit, en een factuur of offerte als concept. Een concept heeft nog geen pdf en kun je niet
   uitgeven of versturen: "Uitgeven kan zodra je computer je hoofdapparaat is." Alles blijft
   in het uitbakje van de telefoon, zoals onderweg toevoegen (stap 5).
3. **"Zet Huismus op je computer".** De app stuurt je een link via het deelvenster van iOS
   (mail, bericht, AirDrop). Op de computer kies je bij de eerste start "Ik ben op mijn
   telefoon begonnen": je koppelt de telefoon, je antwoorden staan in de welkomstvragen al
   ingevuld, en je maakt de rest daar af (logo, rekening, import).
4. **Daarna** is de telefoon een gewone meekijker. Wat in het uitbakje stond, neemt de
   computer over; een concept van de telefoon geef je uit op de telefoon (reeks van de
   telefoon, pdf van het hoofdapparaat, 6b) of op de computer.

Wat niet verandert: de telefoon wordt nooit hoofdapparaat, maakt geen pdf, en deelt geen
nummer uit voordat hij gekoppeld is (harde regel 3 blijft zoals hij is).

### Open vragen voor de PO-agent

1. **Antwoorden naar de computer:** als eerste item in het uitbakje ("welkom"), dat de
   computer bij het koppelen leest en in de welkomstvragen invult. Advies: ja; er komt geen
   apart kanaal bij.
2. **Koppelen andersom:** de computer toont bij "Ik ben op mijn telefoon begonnen" de
   koppelcode van K01 tot K03, de telefoon vult hem in. Advies: ja, dezelfde schermen.
3. **Een klant zonder klantnummer:** een klant van vóór het koppelen krijgt zijn nummer van
   het hoofdapparaat bij overnemen, zoals een klant van onderweg nu (5b).
4. **Telefoon kwijt vóór het koppelen:** dan is wat erop stond weg; er is nog geen cloud en
   geen back-up. Zeggen in de app? Advies: één zin bij de welkomstvragen.

### Elk platform

- **iPhone en iPad:** K00 met "Nog niet", de welkomstvragen en werken zonder hoofdapparaat.
- **Docker, Mac-app, Windows-app:** bij de eerste start de keuze "Ik ben op mijn telefoon
  begonnen", met de antwoorden van de telefoon ingevuld.

Design: ja — K00 met "Nog niet", de welkomstvragen op de telefoon, een concept zonder
hoofdapparaat, "Zet Huismus op je computer", en de eerste start op de computer met "Ik ben
op mijn telefoon begonnen". Daarna de flow naar de eigenaar.

### Stap 6e: het plan (2026-12-06)

Design: ja — `docs/design/ronde-74-telefoon/` (T01 tot T08, hieronder).

**Wat de gebruiker merkt, per scherm.**

- **T01, K00 in de app:** zoals in 6c, maar onder de lijn de tweede weg: "Nog geen Huismus op een
  computer? Begin dan hier. Je computer koppel je later." met de knop **Nog niet, hier
  beginnen**. "Koppelen met je hoofdapparaat" blijft bovenaan.
- **T02, de welkomstvragen op de telefoon** (één pagina): je bedrijfsnaam, "Reken je btw op je
  facturen?" (dezelfde vier antwoorden als Je werk), en "Wat houd je naast je facturen bij?"
  (Offertes, Uitgaven, Uren, Kilometers; Bank niet, dat doe je op je computer). Eén zin
  eronder: "Tot je je computer koppelt, staat alles alleen op deze telefoon." Opslaan → het
  overzicht. Later aan te passen bij Instellingen, zolang de telefoon niet gekoppeld is.
- **T03, het overzicht zonder hoofdapparaat:** de gewone meekijker, met bovenaan in plaats
  van "Stand van …" de balk "Alleen op deze telefoon. Zet Huismus op je computer →". Wat je
  toevoegt, staat in de lijsten met "Alleen op dit apparaat" (de bestaande stand van een
  concept van onderweg).
- **T04, een concept zonder hoofdapparaat:** de editor zoals op een meekijker; op de plek van
  Uitgeven (factuur) en Verzenden (offerte) de zin "Uitgeven kan zodra je computer je
  hoofdapparaat is." met de link "Zet Huismus op je computer". Geen nummer, geen pdf
  (het voorbeeld is de pagina van 6b).
- **T05, Zet Huismus op je computer** (vanuit de balk en Instellingen): drie stappen in
  gewone taal (installeer Huismus op je computer; kies daar "Ik ben op mijn telefoon
  begonnen"; vul hier de koppelcode in), de knop **Stuur de link naar je computer** (het
  deelvenster van iOS met de installeerpagina van de site, `navigator.share`; zonder JS
  staat het adres er als tekst en link), en onderaan **Koppelen met je computer** (K01).
- **T06, de eerste start op de computer** (Docker, Mac, Windows): K00 zoals nu, met in het
  blok "Staat je administratie al ergens anders?" een derde knop **Ik ben op mijn telefoon
  begonnen**. Die opent T07.
- **T07, de computer als hoofdapparaat:** een korte uitleg ("Je computer wordt je
  hoofdapparaat. Kies waar de kopie komt; daarna vul je de koppelcode in op je telefoon."),
  dan de bestaande stappen H03 (cloud), H04 (herstelcode), H05 (eerste kopie) en H06 (de
  koppelcode). Op de telefoon K01 tot K04 zoals nu.
- **T08, je antwoorden komen binnen:** na het koppelen op de computer "Je telefoon is
  gekoppeld. Je antwoorden komen binnen…" en daarna de welkomstvragen (`/welkom/`) met de
  bedrijfsnaam en Je werk al ingevuld, met boven de eerste stap "Ingevuld met je antwoorden
  van je telefoon." De rest (adres, rekening, logo, import) maak je daar af.

**Hoe.**

1. **Een derde stand van de telefoon: begonnen** (`devices.identity`): het bestand
   `this-device` met `{"begun": true}` en nog geen letter. `is_viewer()` is waar (dus de
   regels van een meekijker gelden en alles wat onderweg kan, maakt een item); er is geen
   cloud en geen kopie. Alleen in de app (`HUISMUS_MAKES_FILES` uit en nog niet gekoppeld).
2. **De middleware** laat een begonnen telefoon toe wat een meekijker mag (OWN, ROAD,
   ROAD_OWN voor eigen concepten, READ als GET), plus T02 en T05; geen K04-omleiding. Een
   nieuw adres `devices:begin` (T02) en `devices:to_computer` (T05).
3. **Items vóór het koppelen** krijgen de letter `?` in het bestand; ze blijven in
   `devices-onderweg/` (lijsten tonen "Alleen op dit apparaat"). Bij het koppelen
   (`_become_viewer`) schrijft Huismus elk item opnieuw met de echte letter, vóór er iets naar
   de cloud gaat. Een `?` gaat nooit de cloud in (test).
4. **Uitgeven en verzenden** weigert een begonnen telefoon in `road_documents` (de knop is er
   niet; een POST krijgt de zin), en `numbering` weigert elk nummer zonder letter (harde
   regel 3, verdediging in diepte).
5. **Het welkomst-item:** bij het koppelen maakt de telefoon een item `welcome` met volgnummer
   0 (dus het eerste dat de computer leest) uit zijn eigen instellingen: bedrijfsnaam, KOR /
   geen btw / btw / weet ik nog niet, en wat je bijhoudt. De computer neemt het over door die
   instellingen te zetten, alleen als zijn administratie nog leeg is en geen bedrijfsnaam
   heeft; anders verandert er niets (overgenomen, zonder melding). Geen migratie: `RoadItem`
   met soort `welcome`.
6. **De computer:** "Ik ben op mijn telefoon begonnen" zet een vlag in de sessie en opent
   `devices:add`; na het koppelen (`link_status`) gaat hij met die vlag naar T08
   (`devices:from_phone`), die met htmx elke paar seconden kijkt of het welkomst-item binnen
   is (een ronde met `force`) en dan naar `/welkom/` gaat. Na twee minuten zonder: "Je
   antwoorden zijn er nog niet. Open Huismus op je telefoon." met **Zonder antwoorden verder**.
7. **De eerste kopie op de telefoon** vervangt de database, zoals bij elke meekijker; wat je
   op de telefoon deed, komt terug uit het uitbakje (`after_copy`), concepten uit
   `concepten.json`. Een klant van de telefoon krijgt zijn nummer op de computer, zoals een
   klant van onderweg nu (5b).

**Tijdlijn (loopt zonder klik).**

- Telefoon, begonnen: niets op de achtergrond; de balk zegt "Alleen op deze telefoon".
- Telefoon, na de koppelcode: K04 "Kopie ophalen…"; daarna de items "Nog niet op je
  hoofdapparaat", die verdwijnen als de computer ze overnam.
- Computer, na de koppelcode: H06 "Wacht op je andere apparaat…" → T08 "Je antwoorden komen
  binnen…" → de welkomstvragen ingevuld. Na twee minuten zonder antwoorden: de zin en
  "Zonder antwoorden verder". Lukt de cloud niet: de bestaande rode melding van H06.

**Elk platform.**

- **iPhone en iPad (de app):** T01 tot T05, en koppelen zoals in 6c.
- **Docker, Mac-app, Windows-app:** T06 tot T08 bij de eerste start. Op een telefoon in de
  browser (Docker) verandert niets: dat is geen app, en "Nog niet" staat alleen in de app.
- **Android:** niet.

**Plaats in het profiel.** Geen onderdeel, geen as. De vraag "Wat houd je naast je facturen
bij?" zet op de telefoon `show_quotes`, `show_expenses`, `show_hours` en `show_mileage` (de
bestaande vinkjes, #260), en gaat met het welkomst-item naar de computer. Elke btw-situatie:
de btw-vraag is die van Je werk; onder de KOR of zonder btw zie je op de telefoon geen btw bij
uitgaven en facturen, zoals thuis. Feedback: niets nieuws.

**Tests.** Domein eerst: een item vóór het koppelen krijgt de echte letter bij het koppelen
en geen `?` gaat naar de cloud; uitgeven en een nummer weigeren op een begonnen telefoon; het
welkomst-item zet de instellingen op een lege computer en niets op een computer met een
bedrijf; volgnummer 0 komt eerst; de eerste kopie zet alles van de telefoon terug (uitgave,
klant, uren, rit, concept). Pagina's: T01 tot T08 in `test_every_page`. Browsertest: op een
begonnen telefoon de vragen, een uitgave en een concept; dan koppelen met een computer, de
welkomstvragen daar ingevuld, de uitgave overgenomen.

**Open vragen voor de PO-agent.**

1. De vragen op de telefoon: bedrijfsnaam, de btw-vraag en "Wat houd je bij" (zonder Bank).
   Geen taal en geen btw verlegd (dat vraagt de computer). Advies: ja.
2. Het welkomst-item met volgnummer 0, gemaakt bij het koppelen uit de huidige antwoorden;
   de computer neemt het alleen over als zijn administratie leeg is. Advies: ja.
3. De stand van wat je toevoegt vóór het koppelen: "Alleen op dit apparaat". Advies: ja.
4. Koppelen andersom: de computer toont de code (H03 tot H06), de telefoon vult hem in (K01
   tot K03). Advies: ja (vraag 2 van de eigenaar hierboven).
5. Wachten op de antwoorden op de computer, met na twee minuten "Zonder antwoorden verder".
   Advies: ja.
6. De link naar de computer: de installeerpagina van de site via het deelvenster. Advies: ja.
7. "Telefoon kwijt": één zin op T02 ("Tot je je computer koppelt, staat alles alleen op deze
   telefoon."). Advies: ja, zonder "dan is het weg" erbij.
8. Een concept op de telefoon na het koppelen blijft "Alleen op dit apparaat" tot je het
   uitgeeft, zoals in 5c. Advies: ja.

**Besluiten** (`huismus-intern/besluiten.md`, 2026-12-06): de PO-agent keurde plan en design met
eisen (teksten zoals gebouwd; "dit apparaat" in de app, "iPhone of iPad" op de computer); de
eigenaar besliste vraag 8: een concept van de telefoon gaat bij het koppelen mee naar de
computer, als concept van de computer (item `draft`), en wordt daar uitgegeven in de gewone reeks.

**Gebouwd in 6e, en wat later komt:**

- Begonnen hangt aan `HUISMUS_IOS`, niet aan `HUISMUS_MAKES_FILES` (6f maakt pdf's op iOS).
- "Stuur de link naar je computer" gebruikt `navigator.share`; zonder staat het adres er als
  link. Of de WebView van iOS het deelvenster zo toont, is nog niet in de simulator getest;
  anders het deelvenster van de app, zoals bij downloaden (6c). Vóór 6d.
- Een concept van de telefoon is na het koppelen even niet te zien, tot de kopie met het
  concept van de computer binnenkomt.
- Later (PO-agent): de datamap van een begonnen telefoon wél in de back-up van het toestel; een
  klant van de telefoon die ook in een import uit Moneybird staat, wordt twee klanten (de
  proefdraai laat het zien); hulp over beginnen in de app met 6d.

## 6f: pdf en mailen op de iPhone zelf (eigenaar, 2026-12-06)

Besluit van de eigenaar (`huismus-intern/besluiten.md`, 2026-12-06): de app voor iPhone en
iPad maakt zelf de pdf en mailt zelf, zodat je onderweg een factuur meteen verstuurt, ook als
je computer thuis uit staat. 6b (het hoofdapparaat maakt de pdf en mailt) blijft het
terugvalpad tot 6f er is. Volgorde: 6b, 6c, 6e, **6f**, dan 6d (de App Store).

### Eerst een proef

Op een eigen branch, niet naar `main`, op een Mac van GitHub in de simulator, zoals de
proef van stap 2. Vergelijk steeds met de pdf van thuis (WeasyPrint op Linux) voor dezelfde
nepfactuur: één regel, veertig regels (twee pagina's), met logo, met KOR-tekst, in het
Nederlands en Engels.

1. **WeasyPrint op iOS (eerst).** WeasyPrint mist op iOS alleen Pango en wat daaronder ligt
   (HarfBuzz, FreeType, fontconfig, glib). Bouw die voor iOS met de werkwijze van BeeWare
   (mobile-forge) en kijk of WeasyPrint dan dezelfde pdf maakt. Lukt dat, dan is er één
   pdf-maker op elk platform en is er geen verschil tussen telefoon en thuis.
2. **De afdrukfunctie van iOS (terugval).** Lukt 1 niet, dan maakt WebKit de pdf van
   dezelfde factuurpagina (de html die WeasyPrint nu leest). Meet het verschil: letters,
   regelafstand, waar een pagina breekt, het logo. Een pdf van de telefoon houdt voorgoed
   zijn eigen opmaak (harde regel 2), dus het verschil moet klein zijn.
3. **Niet:** een tweede pdf-maker in Python met een eigen opmaak. Dan lopen twee opmaken
   uit elkaar.

Uitkomst van de proef: welke weg, hoe groot de app wordt, en hoe de pdf's van telefoon en
thuis naast elkaar eruitzien (schermafbeeldingen voor de eigenaar). Pas daarna een plan.

### Open voor het plan na de proef

- **Mailen:** het mailwachtwoord moet dan op de telefoon. Nu staat het alleen op het
  hoofdapparaat en gaat het niet mee in de kopie. Hoe het erop komt (zelf invullen op de
  telefoon, of versleuteld mee bij het koppelen) is een vraag voor `review-veiligheid` en
  de PO-agent.
- **E-factuur (UBL):** zonder lxml, met `xml.etree` uit de standaardbibliotheek, of het
  hoofdapparaat blijft hem maken.
- **6b:** wat er van het terugvalpad blijft (bijvoorbeeld voor een oud toestel).

### Elk platform

- **iPhone en iPad:** pdf en mailen in de app zelf.
- **Docker, Mac-app, Windows-app:** niets verandert, tenzij de proef kiest voor weg 1 met
  een andere versie van WeasyPrint of Pango; dan overal dezelfde.

Design: nee voor de proef — geen UI. Het plan na de proef zegt het opnieuw.

### Uitkomst van de proef (2026-12-07)

**Weg 1 werkt: WeasyPrint zelf op iOS, met een pdf die gelijk is aan die van thuis.**
Gebouwd op een Mac van GitHub (Xcode 26), gedraaid in de simulator van iOS 26.5 op een
iPhone, op de branch `proef/6f-pdf-ios` (niet naar `main`).

- Pango 1.56.4 met GLib 2.86.0, HarfBuzz, FriBidi, FreeType en Fontconfig, met Meson
  voor iOS gebouwd (zonder CoreText, zonder JIT in PCRE2, expat uit de SDK van iOS), en
  samen in één bibliotheek van 9,1 MB. Die zet Briefcase als framework in de app, zoals
  elke binaire module; zo hoort het ook voor de App Store. Voor een echt toestel bouwt
  hij ook (9,4 MB); draaien op een toestel kan pas met een Apple-account (6d).
- WeasyPrint 70.0, dezelfde als thuis, ongewijzigd. Hij opent Pango bij zijn eigen namen;
  de app wijst die naar de ene bibliotheek. Letters: Liberation Sans, dezelfde bestanden
  als in Docker, mee in de app met een eigen `fonts.conf`.
- Vergeleken met Docker (`python:3.12-slim`, zoals de Dockerfile) voor zes nepfacturen:
  één regel en veertig regels, met logo, met KOR-tekst, Nederlands en Engels. Bij alle zes
  dezelfde pagina's (veertig regels: 4 en 3 pagina's, gelijk), dezelfde tekst en letters,
  en **0,00% van de pixels anders** op elke pagina (100 dpi). Alleen het bestand is iets
  kleiner (13,9 tegen 15,0 kB): HarfBuzz zet de letters er compacter in, wat je niet ziet.
- Snelheid in de simulator: WeasyPrint laden 3,2 s (eenmaal per start), een pdf 0,3 tot
  0,6 s.
- Grootte: de app wordt ongeveer 20 MB groter: Pango 9 MB, Pyphen 6 MB (woordafbreking,
  niet gebruikt in de factuur; kan eruit), fontTools 5 MB, WeasyPrint 1,4 MB, letters
  1,5 MB. Zonder Pyphens woordenboeken ongeveer 14 MB.
- Licenties: GLib, Pango en FriBidi zijn LGPL, samen in een eigen bibliotheek in de app;
  de bouw staat in de repo, dus je kunt hem zelf opnieuw bouwen en vervangen. FreeType
  vraagt een vermelding. Beide voor de pagina met licenties in 6d.

Weg 2 (de afdrukfunctie van iOS) is daarom niet geprobeerd.

### 6f: het plan (2026-12-07)

**Wat de gebruiker merkt (iPhone en iPad, gekoppeld als meekijker).** Wat 5c op een
meekijker met pdf's al doet, doet de app nu ook:

- Een factuur of offerte uitgeven op de telefoon (reeks van de telefoon): de pdf is er
  meteen, gemaakt op de telefoon. Pdf opent hem; geen "De pdf maakt je hoofdapparaat".
- Mailen: de telefoon verstuurt hem zelf, met de mailinstellingen en het wachtwoord uit
  de kopie (al zo sinds stap 4). Offline: "Je mailt hem zodra je internet hebt.", zoals
  op elke meekijker. De mail gaat als item naar het hoofdapparaat (5c), dus de tijdlijn
  thuis klopt.
- Voorbeeld van een concept: de echte pdf met "VOORBEELD", zoals thuis (in plaats van
  de pagina van P09).
- De pdf van een factuur van thuis: uit de kopie zoals nu, of anders op de telefoon
  gemaakt uit de snapshot (dezelfde opmaak).
- De pdf van een rapport (Winst en verlies) kan ook.
- Blijft zoals in 6b: geen Word, geen auditfile, geen HEIC- of XML-bonnetje.

Een begonnen telefoon (6e) blijft zoals hij is: hij geeft niets uit tot hij gekoppeld
is (harde regel 3). Alleen het voorbeeld van een concept wordt de echte pdf.

**Hoe.**

1. **Twee instellingen in plaats van één:** `HUISMUS_MAKES_PDF` (de app: aan) naast
   `HUISMUS_MAKES_FILES` (de app: uit; Word, auditfile, HEIC, XML). `abilities.makes_pdf()`
   vervangt `makes_files()` overal waar het om de pdf gaat (`road_documents`, de
   documentpagina's, mailen, het voorbeeld, `pairing`: "laatst gezien" zegt `makes_pdf`).
   Tests eerst: met pdf aan en bestanden uit doet de meekijker 5c, met beide uit 6b.
2. **De app** (`ios/maak.py`, `ios.yml`): WeasyPrint (versie van `uv.lock`, zonder Pyphens
   woordenboeken) en zijn pure-Python pakketten, `pangostack.so` uit
   `ios/pango/bouw.sh` (de proef, opgeschoond; in CI gebouwd en bewaard op de hash van het
   script), Liberation Sans 2.1.5 (gecontroleerd met sha256, dezelfde als Docker) en
   `fonts.conf`. `huismus_ios/start.py` wijst WeasyPrint naar de bibliotheek. De tests in
   de app maken een pdf van een uitgegeven factuur en vergelijken hem met die van Linux.
3. **6b blijft liggen** voor een meekijker zonder pdf (nu geen enkele; de app staat nog
   niet in de App Store). Opruimen is een eigen issue na 6d.
4. **E-factuur (UBL):** zie open vraag 1.

**Elk platform.** iPhone en iPad: hierboven. Docker, Mac-app en Windows-app: niets in
beeld; de e-factuur komt daar voortaan uit dezelfde maker als op de telefoon (de
standaardbibliotheek in plaats van lxml), met dezelfde bytes.

**Profiel.** Geen onderdeel, geen as, niets in de feedback.

**Tijdlijn** (zonder klik): geen nieuwe; de standen van 5c (Nog niet in je cloud, Nog
niet op je hoofdapparaat) gelden.

Design: nee — geen nieuw scherm, stap of melding: de telefoon krijgt de schermen en
zinnen van 5c (`docs/design/ronde-74-onderweg/`, gekeurd), en de standen van 6b (P01 tot
P08) verdwijnen op de app.

**Tests.** Domein eerst: `makes_pdf` aan en `makes_files` uit: uitgeven met pdf in het
item, mailen zelf met een `mail`-item, offline de zin, voorbeeld als pdf, geen link naar
Word of auditfile. In de app (simulator): een pdf van een uitgegeven factuur, gelijk aan
die van Linux; de bibliotheek laadt.

**Open vragen voor de PO-agent.**

1. **E-factuur op de telefoon.** De e-factuur (UBL) maakt Huismus nu met lxml, dat er op
   iOS niet is. Advies: de UBL schrijven met `xml.etree` uit de standaardbibliotheek, voor
   elk platform (één maker), met een test dat de uitvoer gelijk is aan die van nu. De
   auditfile blijft lxml en blijft thuis. Anders: op de telefoon geen vinkje e-factuur,
   met de zin "De e-factuur stuur je vanaf je computer."
2. **Pyphen zonder woordenboeken** (6 MB kleiner): de factuur breekt geen woorden af
   (geen `hyphens: auto`). Advies: ja.
3. **6b laten liggen** tot na 6d, opruimen in een eigen issue. Advies: ja.
4. **Design: nee** (zie hierboven). Advies: ja.

**Besluit PO-agent (2026-12-07, `huismus-intern/besluiten.md`): goedgekeurd met eisen.**
Geen escalatie (de eigenaar vroeg dit zelf, harde regel 2 wordt niet zwakker; het
mailwachtwoord staat al versleuteld in de kopie, besluit 2026-12-01 e). (1) De e-factuur
met de standaardbibliotheek, byte voor byte gelijk aan lxml, voor KOR, meer tarieven, 0%,
verlegd, een creditnota en de uitersten; de test blijft zolang lxml in het project zit.
(2) Pyphen zonder woordenboeken, met een test dat geen pdf `hyphens` vraagt. (3) 6b blijft
tot na 6d (een issue met `wacht`), met een test dat het hoofdapparaat geen pdf's in de
kopie zet voor een app die ze zelf maakt. (4) Design: nee, zolang er geen eigen
pdf-scherm of wachtstand bijkomt. (5) Mislukt de pdf, dan nooit stil een uitgegeven
factuur zonder pdf; een factuur van thuis uit de snapshot met de uitzondering voor het
logo; `review-veiligheid` over de bouw (bronnen vast) en mailen vanaf de telefoon; de
licenties in het plan van 6d; de flow naar de eigenaar vóór `main`; de laadtijd van
WeasyPrint meten op een echt toestel in 6d.

## 6d: de app in de App Store (plan, 2026-12-07)

6b, 6c, 6e en 6f staan op `main`. 6d brengt de app naar iPhone en iPad van gebruikers:
eerst TestFlight voor de eigenaar, dan de App Store. Wat een Apple-account, een echt
toestel of WordPress nodig heeft, doet de eigenaar; de rest staat vóór dat moment klaar.

### In drie delen

- **6d-1: klaar voor een toestel** (nu, zonder de eigenaar; los te mergen, niets aangekondigd).
  1. **HTTPS in de app.** De app neemt geen basiscertificaten mee: `certifi` zit in de groep
     `desktop`, niet in `ios`. Python op iOS leest de certificaten van iOS niet, dus Dropbox,
     WebDAV en mailen met TLS weigeren dan elke server. `certifi` in de groep `ios`, en
     `start.configure` zet `SSL_CERT_FILE` zoals de desktop-app (`desktop/app.py`). Test in
     de app: `cert_store_stats()` heeft certificaten uit de app, en een echte HTTPS-vraag naar
     de API van Dropbox in de simulator slaagt (een 4xx is goed: TLS werkte).
  2. **Koppelen via WebDAV over HTTPS** (voorwaarde vóór de eerste TestFlight-build, besluit
     2026-12-06): `ios.yml` zet een WebDAV-server met TLS op de runner (`wsgidav`, alleen in
     CI, met een eigen certificaat). Het hoofdapparaat van de test schrijft zijn kopie
     daarheen (de test zet de kopie over HTTPS op de server); de app koppelt via WebDAV, leest en schrijft er. Het
     eigen certificaat vertrouwt alleen de test (`SSL_CERT_FILE` naar certifi plus dat ene
     certificaat); punt 1 bewijst de echte certificaten.
  3. **Bouwen voor een toestel**: `ios.yml` bouwt `pangostack.so` ook voor `iphoneos`
     (eigen cache) en de app voor een toestel zonder ondertekening
     (`CODE_SIGNING_ALLOWED=NO`), zodat een build voor TestFlight niet pas bij de eigenaar
     stukgaat.
  4. **Licenties**: een hulppagina **Licenties** (`docs/hulp/licenties.*.md`) onder "Over
     Huismus" of de laatste groep van Hulp, voor elk platform (Docker en de desktop-apps
     dragen dezelfde Pango, GLib, FriBidi, FreeType, HarfBuzz, Fontconfig en letters mee):
     Huismus AGPL-3.0-or-later met de bron; GLib, Pango en FriBidi LGPL met hoe je ze zelf
     opnieuw bouwt en vervangt (`ios/pango/`, de Dockerfile, `docs/desktop.md`); FreeType
     FTL met de vermelding die de FTL vraagt; Fontconfig, HarfBuzz MIT-achtig; Liberation
     Sans SIL OFL 1.1; de Python-pakketten met hun licentie. In de app bereikbaar via Hulp,
     zoals elke hulppagina. Een test faalt als een pakket uit `ios/maak.py` of
     `ios/pango/wraps/` niet op de pagina staat.
  5. **`cryptography` 47.0.0** (de iOS-build van BeeWare, niet die van `uv.lock`) nagekeken op
     bekende kwetsbaarheden (OSV); de uitkomst in `ios/maak.py`.
  6. **Ondertekenen klaarzetten**: `scripts/ios-ondertekenen.sh` (zoals
     `mac-ondertekenen.sh`): een Apple Distribution-certificaat en een provisioning
     profile voor de bundle-id, als secret in GitHub; nooit in de chat. Een job in
     `ios.yml` (alleen handmatig, `workflow_dispatch`, en alleen als de secrets er zijn)
     bouwt, ondertekent en zet de build in TestFlight met de API-sleutel (`altool`).
     Zonder secrets slaat hij over met een melding.
- **6d-2: TestFlight voor de eigenaar** (escalatie, de eigenaar doet het):
  bundle-id en naam in App Store Connect, het script draaien, dan de job. Op een echt
  toestel: Dropbox koppelen via Safari en terug in de app, HEIC en de foto-kiezer, de
  laadtijd van de eerste pdf na een start (is die merkbaar langer dan in de simulator,
  dan laadt de app WeasyPrint na de start alvast, zonder iets in beeld), en "Stuur de link
  naar je computer" (`navigator.share` in de WebView; anders het deelvenster van de app).
- **6d-3: de App Store** (escalatie): de privacyverklaring, Apples vraag over versleuteling
  (`ITSAppUsesNonExemptEncryption`), wie de app ziet; daarna in dezelfde PR: de hulp over
  de app in `apparaten.*.md` (beginnen in de app, pdf en mailen op de app, stand 7), een
  regel in `nieuw.*.md`, de app van `COMING` naar `FEATURES`, en "App op iPhone of iPad" in
  het formulier op de site (nadat de eigenaar Contact Form 7 heeft aangevuld).

### Elk platform

- **Docker, Mac-app, Windows-app:** de hulppagina Licenties; verder niets.
- **iPhone en iPad:** HTTPS werkt (6d-1.1), de hulppagina, en na 6d-2/6d-3 de app zelf.
- **Android:** niet.

### Plaats in het profiel

Geen onderdeel, geen as; de hulppagina staat voor elke btw-situatie. Niets in de feedback.

Design: nee — 6d-1 heeft geen nieuw scherm: Licenties is een hulppagina in de bestaande
opmaak, de rest is bouw en CI. De knop op T06 (vraag 1 hieronder) is, als hij komt, een
bestaande knop op een bestaande plek.

### Tijdlijn

Niets nieuws zonder klik. HTTPS zelf verandert niets wat je ziet, behalve dat koppelen en
mailen in de app werken in plaats van een foutmelding.

### Tests

`ios/tests`: certificaten uit de app en een echte HTTPS-vraag; koppelen via WebDAV over
TLS (simulator). `tests/core/test_help.py` (bestaand) plus een test dat elk pakket van de
app op Licenties staat. `test_every_page` krijgt de nieuwe hulppagina vanzelf (hulp).

### Open vragen voor de PO-agent

1. **"Ik ben op mijn iPhone of iPad begonnen" als knop naast Stap voor stap** op de eerste
   start (T06; vraag op het canvas van 6e, nu een link onder de lijn bovenaan). Advies: ja,
   als tweede knop (secundair) naast **Stap voor stap beginnen**: wie de app eerst
   gebruikte, is precies wie Huismus straks via de App Store leert kennen. Eigenaar besliste
   2026-12-07 "links onder de lijn"; dit verandert dat, dus naar de eigenaar?
2. **Licenties als hulppagina voor elk platform** (geen eigen scherm in de app). Advies: ja.
3. **TestFlight-job alleen handmatig**, niet bij elke release, tot de App Store er is.
   Advies: ja; daarna bouwt `release.yml` hem bij elke tag.
4. **Bundle-id `nl.mijnhuismus.huismus` en naam "Huismus"** gaan naar de eigenaar
   (besluit 2026-12-06); tot hij ja zegt blijft het script en de job op een instelling.

### Besluit PO-agent over 6d (2026-12-07, `huismus-intern/besluiten.md`)

6d-1 goedgekeurd met eisen; vraag 1 (de knop op T06) gaat naar de eigenaar, advies van de
PO-agent: een link laten. Licenties komt in "Installeren en bijwerken", vóór
`nieuwe-computer`; per platform eerlijk waar Pango vandaan komt; alleen licentienamen, de
vermeldingen die licenties vragen, en links naar bron en licentietekst; een test over elk
meegeleverd pakket uit `uv.lock`. Of LGPL-bibliotheken in één `pangostack.so` in de App
Store mogen, gaat bij 6d-3 naar de eigenaar. TestFlight-job alleen handmatig, groen
overslaan zonder secrets. Bundle-id en naam naar de eigenaar in 6d-2, op een instelling
(`IOS_BUNDLE_ID`), niet vast in de code. Een server zonder vertrouwd certificaat geeft de
foutmelding die het scherm al heeft (test in de app). Niet in 6d-1: `nieuw.*.md`,
`FEATURES`, het formulier op de site, hulp over de app, een link naar de App Store,
`release.yml`.

**Gebouwd in 6d-1:** `certifi` in de app; tests in de app voor de certificaten, Dropbox over
HTTPS, koppelen via WebDAV over TLS en een server die de app niet vertrouwt; de job
`toestel`; `scripts/ios-ondertekenen.sh`; `ios/ios_builds.py`; de hulppagina Licenties.
`cryptography` 47.0.0 (de iOS-build van BeeWare) heeft zeven bekende meldingen: drie over
X.509 en PKCS#7 (gebruikt Huismus niet), één over de OpenSSL in het wiel. Ophogen zodra
BeeWare een nieuwere iOS-build heeft, vóór de App Store; `ios_builds.py` faalt dan.
