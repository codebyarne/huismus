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
- **De app komt alleen voor iPhone en iPad** (App Store, circa €99 per jaar). Android
  niet.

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
3. **Reeks per apparaat**: de letter vooraan in het nummer, zonder gaten per reeks, met
   lijsten en jaaroverzicht die meer reeksen tonen. Ook voor offertes. Design eerst.
4. **De kopie en meekijken**, in de desktop-app en Docker: Instellingen → Apparaten,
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

## Open vragen (voor de PO-agent)

1. **Concepten onderweg.** Een concept dat je onderweg maakt, blijft op de meekijker tot
   je het uitbrengt. Of gaat het als concept naar het hoofdapparaat? Mijn advies: het
   blijft op de meekijker en gaat pas mee bij uitbrengen; dan bestaat het nooit op twee
   plekken.
2. **Klantnummer onderweg.** Een nieuwe klant van onderweg krijgt zijn klantnummer pas op
   het hoofdapparaat. Bevat het nummerformaat `{customer}` (de standaard van Moneybird),
   dan kan de meekijker zo'n factuur niet nummeren. Advies: dan kan uitbrengen voor een
   nieuwe klant pas als het hoofdapparaat hem verwerkt heeft, met die uitleg erbij.
3. **Ander hoofdapparaat** (nieuwe laptop): via een back-up terugzetten zoals nu, en de
   meekijkers volgen vanzelf? Of een knop "Maak dit het hoofdapparaat"?
4. **Betaald zetten onderweg**: niet op het lijstje van de eigenaar. Zo laten?
5. Wat er nog geldt uit de keuring van het vorige plan (PO-agent, 2026-12-01): het eerste
   apparaat zonder letter, `B-` vooraan, letters nooit opnieuw, Docker als apparaat,
   pas binnen met bonnetje en pdf. Graag bevestigen of aanpassen.
