# Overstappen uit SnelStart

Heb je je administratie in SnelStart? Dan haal je je gegevens eruit, laat je
ze door een AI-assistent omzetten naar het sjabloon van Huismus en importeer
je ze. Huismus doet eerst een proefdraai en slaat pas iets op als jij dat
kiest.

## Je gegevens uit SnelStart halen

Deze stappen zijn voor SnelStart Web, de versie in je browser. Daar haal je
per boekjaar twee dingen op: je bijlagen en je auditfile.

1. Open je administratie in SnelStart Web en klik rechtsboven op de drie
   verticale boekjes. Ga naar **Bestanden downloaden**.
2. Kies het boekjaar en vink **Bijlagen** en **Auditfiles** aan. Klik op
   **Versturen**.
3. Binnen 24 uur krijg je een e-mail. Klik in de mail op **Bijlagen
   downloaden in SnelStart Web**, log opnieuw in en download de bestanden.
4. Doe dat voor elk jaar waarin je SnelStart gebruikte.

[Zo beschrijft SnelStart het in zijn hulp](https://kennispleinweb.snelstart.nl/nl/bestanden-en-bijlagen-downloaden-in-snelstart-web).

In de bijlagen staan alle bijlagen uit je dagboeken verkoop en inkoop.
Volgens SnelStart zijn dat alle bonnetjes en facturen van dat jaar, in een
zip. [Zo beschrijft SnelStart het in zijn
productnieuws](https://www.snelstart.nl/productnieuws/weer-een-idee-gerealiseerd-bijlagen-makkelijk-downloaden).
In de auditfile staan je boekingen.

Je klanten kun je in SnelStart Web niet naar Excel exporteren. In SnelStart 12,
het programma op je computer, kan dat vanaf het pakket inKaart: open
**Relaties → Klanten** en kies **Exporteren**. [Zo beschrijft SnelStart het in
zijn hulp](https://kennisplein.snelstart.nl/klanten/s/article/klanten-exporteren-naar-excel).

Een export van je facturen of offertes staat niet in de hulp van SnelStart
Web. Ook niet of je factuurregels in de auditfile staan. De assistent leest je
facturen daarom uit de pdf's, met hun regels en je klanten. Je offertes komen niet mee. Dat is veel werk,
dus doe het per jaar als je veel facturen hebt. De proefdraai rekent daarna
elk totaal na. Mist er een pdf, dan download je hem in SnelStart Web los:
kies de factuur en klik op het downloadicoontje. [Zo beschrijft SnelStart het
in zijn hulp](https://kennispleinweb.snelstart.nl/nl/een-factuur-maken-in-snelstart-web). Zit de pdf van een factuur er niet bij, dan maakt
Huismus hem zelf, met je bedrijfsgegevens van nu. Bewaar daarom de pdf's die
je klanten kregen ook zelf.

## Omzetten met een AI-assistent

1. Open in Huismus **Importeren**, kies **Uit een ander pakket of Excel** en
   klik op **Sjabloon downloaden**.
2. Open een AI-assistent, zoals ChatGPT of Claude. Dit is een gewone chat
   waarin je bestanden zet, niet de koppeling bij
   [AI-assistenten](ai-assistenten.nl.md).
3. Zet het sjabloon en al je bestanden uit SnelStart in de chat. Kopieer de
   opdracht hieronder en plak hem erbij.

Je laat die dienst dan wel je administratie lezen.

```text
Ik stap over van SnelStart naar Huismus. Zet mijn gegevens om naar het importsjabloon van Huismus.

Wat ik je geef:
- het importsjabloon van Huismus (een zip);
- mijn export uit SnelStart: per boekjaar een zip met bijlagen en een auditfile (XML). Misschien ook een Excel-bestand met mijn klanten.

Waar het hoort:
- Mijn klanten → klanten.csv. Staat er geen bestand met klanten bij, haal ze dan uit mijn facturen en de auditfile.
- Elke pdf van een factuur of creditnota die ik zelf stuurde → een rij in facturen.csv en de regels in regels.csv, zoals ze op de pdf staan. De pdf zelf → de map voor pdf's van facturen of creditnota's.
- Uitgaven haal je uit de boekingen in de auditfile → uitgaven.csv en uitgaveregels.csv. Neem alleen boekingen van inkopen en kosten mee als uitgave, geen verkoop, bank of betalingen.
- Bonnetjes en inkoopfacturen (facturen die ik kreeg) uit de bijlagen → de map voor bonnetjes. Een factuur die ik kreeg is een uitgave, geen factuur van mij.
- Gebruik de auditfile ook om te controleren of er een factuur ontbreekt of een totaal afwijkt.

Zo vul je het sjabloon:
- Lees eerst LEESMIJ.txt in het sjabloon. Schrijf bedragen, datums en mapnamen zoals daar staat.
- Laat de eerste rij met kolomnamen van elk bestand precies zoals hij is. Vervang de voorbeeldrij door mijn gegevens.
- Verzin niets. Staat iets niet in mijn bestanden, laat de cel dan leeg. Weet je niet welke kolom bij welke hoort, vraag het me eerst.
- Neem bedragen over zoals ze in mijn bestanden staan, tot op de cent. Reken geen totalen opnieuw uit en rond niets af.
- Neem factuur- en creditnotanummers precies over. Nummer niets opnieuw.
- Geef elke klant een klantnummer en gebruik dat nummer ook bij zijn facturen en offertes.
- Een creditnota krijgt als soort "creditnota", negatieve bedragen, en in "gecrediteerde factuur" het nummer van de factuur waar hij bij hoort.
- Neem van elke factuurregel het btw-tarief over, ook als het 0 is. Staat er bij een factuurregel geen tarief, vul dan niets in maar vraag het me.
- Neem van elke uitgave het btw-tarief en het btw-bedrag over, ook als ze 0 zijn. Staat er bij een uitgave geen tarief, laat het dan leeg.
- Concepten neem je niet mee.
- Zet de pdf's van facturen en creditnota's in de mappen die LEESMIJ.txt noemt, met het nummer als naam. Bonnetjes gaan in de map bonnetjes, met hun bestandsnaam in de kolom bonnetjes van uitgaven.csv. Meer bonnetjes bij één uitgave scheid je met " | ".
- Geef me alles terug als één zip, met dezelfde bestandsnamen als het sjabloon. Een bestand waar niets in komt, laat je weg.

Zet onder de zip een lijstje: wat je niet kon overnemen, wat je leeg liet en waar mijn bestanden elkaar tegenspreken.
```

Je krijgt een zip terug. Lees het lijstje eronder: wat de assistent niet
kon overnemen, vul je zelf aan of laat je weg.

## Importeren en nakijken

Sleep de zip in Huismus naar het vak bij **Uit een ander pakket of Excel** en
klik op **Proefdraai starten**. De proefdraai slaat niets op. Huismus rekent
elke factuur na, tot op de cent, en zegt wat niet klopt. Wat je dan ziet,
lees je bij [Importeren uit een ander pakket of
Excel](importeren.nl.md#wat-de-proefdraai-laat-zien).

Klopt alles, klik dan op **Nu echt importeren**. Vergelijk daarna per jaar je
omzet bij **Rapporten › Jaaroverzicht** met die in SnelStart.

## Als je opzegt

Volgens SnelStart blijft je administratie na het opzeggen nog 90 dagen online.
Zet je je pakket in die tijd weer aan, dan kun je direct verder. [Zo
beschrijft SnelStart het in zijn hulp](https://kennispleinweb.snelstart.nl/nl/mijn-snelstart-abonnement-heractiveren).
Na de verloopdatum van je abonnement worden je online administratie en je
online back-ups na enige tijd verwijderd. SnelStart raadt aan om je
administratie eerst lokaal op te slaan; dat kan alleen in SnelStart 12. [Zo
beschrijft SnelStart het in zijn hulp](https://kennisplein.snelstart.nl/klanten/s/article/abonnement-opzeggen-met-in-pakket).
In SnelStart Web zelf kun je geen back-up maken. [Zo beschrijft SnelStart het
in zijn hulp](https://kennispleinweb.snelstart.nl/nl/een-back-up-van-je-administratie-maken).
