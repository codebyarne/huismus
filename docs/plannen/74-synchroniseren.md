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
