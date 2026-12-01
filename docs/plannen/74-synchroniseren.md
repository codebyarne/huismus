# Plan #74: synchroniseren via je eigen cloudmap

Stand: 2026-12-01, plan. Nog niets gebouwd. Bron: issue #74 met de besluiten van de
eigenaar van 2026-11-13 (een reeks per apparaat) en 2026-11-28 (eerst een plan, in
de plaats van #143).

## Wat de gebruiker merkt

Je hebt Huismus op meer dan één apparaat: de laptop thuis en een tweede laptop, later
ook je telefoon of tablet. Op elk apparaat staat dezelfde administratie. Wat je op het
ene doet, staat binnen een paar minuten op het andere. Dat gaat via de cloudmap die je
al hebt (Dropbox, WebDAV, of een map die je computer synchroniseert, zoals iCloud
Drive of OneDrive). Huismus zelf blijft onbereikbaar vanaf internet. Er komt geen
server van Huismus bij.

Elk apparaat kan zelf facturen uitbrengen, ook zonder internet. Daarvoor krijgt elk
apparaat een eigen factuurreeks.

## Hoe het werkt (kort)

1. **Een dagboek per apparaat.** Elke wijziging in de administratie komt als regel in
   het dagboek van het apparaat waarop je hem deed. Een apparaat schrijft alleen in
   zijn eigen dagboek.
2. **Versleuteld in je cloudmap.** Het dagboek gaat in kleine stukjes naar de map
   `Huismus › Apparaten › <apparaat>`. Elk stukje wordt eerst versleuteld met de
   herstelcode die je al voor back-ups hebt (M15, dezelfde `age`-versleuteling). Een
   stukje verandert nooit meer, dus in de map botst niets. Bonnetjes en logo's gaan als
   versleutelde bestanden mee.
3. **Meelezen.** De andere apparaten kijken in de map zoals Huismus nu naar
   bonnetjes kijkt (M20: meteen bij een wijziging, anders elke 10 minuten) en voeren
   nieuwe regels bij zichzelf door. Een apparaat dat uit stond, haalt later in.
4. **Botsingen.** Veranderen twee apparaten hetzelfde veld, dan wint de laatste
   wijziging. Huismus zegt het onder Apparaten, met wat er van de andere kant was.
5. **Nummers: een reeks per apparaat.** Bij het koppelen krijgt elk apparaat een
   letter (`A`, `B`, …). Het eerste apparaat houdt zijn reeks zoals hij is, zonder
   letter. Een ander apparaat deelt alleen nummers in zijn eigen reeks uit, zonder
   gaten. Een creditnota volgt de reeks van het apparaat dat hem maakt.
6. **Een apparaat erbij.** Op een gekoppeld apparaat geeft "Apparaat toevoegen" een
   koppelcode (met QR-code, hergebruikt van de branch `feat/telefoon-koppelen`). Het
   nieuwe apparaat kiest dezelfde cloud, vult de code in, haalt een volledige kopie
   op en leest daarna mee.

## Wat er technisch onder ligt

- **Een vaste id per rij.** Elke rij die mee synchroniseert krijgt een eigen id die
  op elk apparaat hetzelfde is (een UUID-veld naast de huidige id). Een migratie voegt
  dat veld toe en vult het voor bestaande rijen. Er verandert geen bestaand gegeven.
- **Wijzigingen vangen op één plek.** Een SQLite-trigger per tabel schrijft elke
  insert, update en delete in een tabel `sync_change` (tabel, id, de nieuwe waarden,
  een klok per apparaat). Zo hoeft niet elke functie in Huismus er zelf aan te denken,
  en werkt elke toekomstige wijziging vanzelf als dagboekregel. Een test faalt als een
  model geen trigger heeft of bewust is uitgezonderd (zoals de instellingen die bij een
  apparaat horen: back-upmap, wachtwoord, mail-wachtwoord).
- **Doorvoeren** gebeurt in één transactie per stukje, met de triggers voor
  onveranderlijkheid gewoon aan (harde regel 2). Een uitgegeven factuur van een ander
  apparaat komt binnen als nieuwe rij; "Toch bewerken" komt binnen als de update die
  die knop zelf ook doet.
- **Versies.** Elk stukje zegt met welke versie van Huismus en welke migraties het
  geschreven is. Een apparaat dat ouder is, leest niet verder en zegt: "Werk Huismus op
  dit apparaat bij om verder te synchroniseren."
- **Back-up terugzetten** met meerdere apparaten: terugzetten maakt van dit apparaat een
  nieuw apparaat met een verse volledige kopie in de map, en de andere apparaten krijgen
  de vraag of zij die stand overnemen. Zo zet een ander apparaat zijn nieuwere wijzigingen
  er niet stil overheen.

## Stappen (elk los te mergen, `main` blijft uit te brengen)

1. **Plan en spec** (deze PR): dit plan en een voorstel voor `SPEC.md`. Geen code.
2. **Vaste ids en het dagboek**, zonder dat de gebruiker iets ziet: UUID's, triggers,
   `sync_change`, tests dat elke wijziging erin komt en dat het dagboek van A op een
   lege B dezelfde administratie geeft (op totalen, nummers, pdf's).
3. **Reeks per apparaat**: de letter in het nummer, gap-free per reeks, lijsten en
   jaaroverzicht met meer reeksen, import die de reeks herkent.
4. **Instellingen → Apparaten** in de desktop-app en Docker: koppelen, meelezen,
   status, botsingen, een apparaat weghalen. Design eerst.
5. **De app voor iPhone en iPad**: Huismus op het apparaat zelf in een eigen venster
   (BeeWare), als nieuw soort apparaat. Eigen plan. Alleen de App Store (besluit
   eigenaar 2026-12-01); Android niet.

## Elk platform

- **Mac-app en Windows-app:** krijgen dit het eerst; ze hebben het het meest nodig, want
  ze zijn alleen open als de laptop open is.
- **Docker:** werkt hetzelfde. De Pi kan ook een apparaat zijn (via Dropbox, WebDAV of
  een gekoppelde map), bijvoorbeeld naast een laptop.
- **iPhone en iPad:** pas in stap 5, als app. Android niet (besluit eigenaar 2026-12-01). Tot die tijd: Huismus op de Pi in de
  browser, of het bonnetje via de bonnetjesmap.

## Plaats in het profiel

1. Deel van Instellingen (een kaart **Apparaten**), geen eigen onderdeel in het menu.
2. Hoort bij elke btw-situatie (KOR, btw, geen btw); niets verdwijnt.
3. In beeld zodra er een tweede apparaat gekoppeld is: dan zegt het overzicht het als
   synchroniseren mislukt, en staat de reeksletter bij nummers.
4. Geen vraag in de wizard. De kaart staat er altijd, "Uit" tot je koppelt.
5. Geen nieuwe as: "aantal apparaten" volgt uit de gegevens.
6. Uit: alleen de kaart met "Uit". Niets in het menu of bij "Nieuw".
7. Feedback: alleen het aantal gekoppelde apparaten. Nooit een naam of bedrag.
8. Mac, Windows en Docker: hetzelfde, behalve waar de map vandaan komt (zoals bij
   back-ups en de bonnetjesmap).

## Tijdlijn (loopt zonder klik)

- Uit: niets, geen verzoeken.
- Aan, niets nieuw: Apparaten zegt "Bijgewerkt om 14:32".
- Bezig: Apparaten zegt "Bezig met synchroniseren…". Het overzicht zegt niets.
- Binnengekomen: geen melding; de lijsten tonen het nieuwe bij herladen.
- Botsing: op Apparaten een oranje regel "2 keer kwam een wijziging van twee apparaten
  tegelijk. Bekijken".
- Mislukt (map weg, cloud weigert, andere herstelcode): rood op Apparaten, en op het
  overzicht na 24 uur zonder gelukte ronde: "Synchroniseren lukt al een dag niet."
- Ander apparaat heeft een nieuwere versie: oranje op Apparaten: "Werk Huismus bij om
  verder te synchroniseren."

Design: ja — een nieuwe kaart en pagina (Apparaten), koppelen met een code, botsingen,
de standen hierboven, en de reeksletter in nummers.

## Open vragen

Voor de eigenaar (escalatielijst):

1. **Harde regel 3 en invariant 2** (punten 6 en 8). Regel 3 wordt: "Numbers are
   gap-free per series, and each series is allocated by one device only, inside the
   transaction that issues the document." Invariant 2, "one installation per
   administration", wordt: "één administratie, op een of meer gekoppelde apparaten,
   die elk alleen hun eigen dagboek en hun eigen reeks schrijven". De bron zegt "1 of
   meer reeksen" (`docs/invoice-requirements.md`); waar een reeks bij hoort, zegt hij
   niet. **Besluit eigenaar 2026-12-01: akkoord, zo aanpassen.**
2. **Kosten van de app-winkels** (punt 2), alleen voor stap 5: Apple circa €99 per
   jaar, Google eenmalig circa $25. **Besluit eigenaar 2026-12-01: alleen Apple.**
   Stap 5 wordt een app voor iPhone en iPad; Android niet.

Voor de PO-agent:

3. Het eerste apparaat zonder letter, de volgende `B`, `C`: of liever iedereen een
   letter, ook het eerste?
4. De letter in het nummer: als voorvoegsel (`B2026-001`) of in het formaat van de
   gebruiker als `{device}`?
5. Een apparaat weghalen: de letter wordt nooit opnieuw uitgedeeld.
6. Docker als apparaat: ja (zelfde code), of in de eerste versie alleen de desktop-apps?
7. Botsingen per veld met de laatste wijziging: genoeg, of voor een concept per document?
