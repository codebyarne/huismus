# Overstappen uit MoneyMonk

Heb je je administratie in MoneyMonk? Dan haal je je gegevens eruit, laat je
ze door een AI-assistent omzetten naar het sjabloon van Huismus en importeer
je ze. Huismus doet eerst een proefdraai en slaat pas iets op als jij dat
kiest.

## Je gegevens uit MoneyMonk halen

MoneyMonk heeft geen export met alles erin. Je haalt per onderdeel een
bestand op. [Zo beschrijft MoneyMonk het in zijn hulp](https://www.moneymonk.nl/help/445-welke-gegevens-kan-ik-exporteren-uit-moneymonk-).

1. **Contacten:** kies **Rapportages › Exporteren › Exporteer in CSV**. Je
   krijgt een CSV met al je contacten. [Zo beschrijft MoneyMonk het in zijn
   hulp](https://www.moneymonk.nl/help/447-hoe-kan-ik-mijn-contacten-exporteren-naar-excel).
2. **Bestanden:** kies **Rapportages › Exporteren › Per boekjaar**. Kies het
   boekjaar en klik op **Genereer export**. Is de export klaar, klik dan op
   **Download export**. Je krijgt een zip met mappen, onder meer
   **Verkoopfacturen**, **Offertes** en **Inkoopfacturen**. Doe dat voor elk
   jaar. [Zo beschrijft MoneyMonk het in zijn hulp](https://www.moneymonk.nl/help/446-hoe-kan-ik-mijn-bestanden-uit-moneymonk-exporteren).
3. **Boekingen:** kies **Rapportages › Grootboekmutatiekaart**, klik
   rechtsboven op **Downloaden** en kies CSV. [Zo beschrijft MoneyMonk het in
   zijn hulp](https://www.moneymonk.nl/help/89-hoe-download-ik-de-grootboekmutatiekaart).
4. **Auditfile:** kies **Rapportages › Auditfile**. Kies het jaar en klik op
   **Download XML Auditfile**. Doe dat voor elk jaar. Daarmee controleert de
   assistent of er een factuur ontbreekt. [Zo beschrijft MoneyMonk het in
   zijn hulp](https://www.moneymonk.nl/help/127-hoe-kan-ik-een-auditfile-downloaden).

Volgens MoneyMonk staan je eigen verkoopfacturen en de bonnen die je scande
in de zip. [Zo beschrijft MoneyMonk het in zijn hulp](https://www.moneymonk.nl/help/525-welke-stappen-moet-ik-doorlopen-om-mijn-boekjaar-af-te-sluiten-in-moneymonk).
Een export van al je facturen als CSV staat niet in de hulp van MoneyMonk,
alleen een van je openstaande facturen. [Zo beschrijft MoneyMonk het in zijn
hulp](https://www.moneymonk.nl/help/317-welke-rapportages-kan-ik-maken-in-moneymonk). De assistent leest je facturen daarom uit de pdf's, met hun
regels. Dat is veel werk, dus doe het per jaar als je veel facturen hebt. De
proefdraai rekent daarna elk totaal na. De pdf's gaan mee: in Huismus staat
bij elke factuur de pdf die je klant kreeg.

Een creditnota heet in MoneyMonk een creditfactuur. Hij hoort altijd bij een
factuur. [Zo beschrijft MoneyMonk het in zijn hulp](https://www.moneymonk.nl/help/38-hoe-maak-ik-een-creditfactuur-op-een-verkoopfactuur).

## Omzetten met een AI-assistent

1. Open in Huismus **Importeren**, kies **Uit een ander pakket of Excel** en
   klik op **Sjabloon downloaden**.
2. Open een AI-assistent, zoals ChatGPT of Claude. Dit is een gewone chat
   waarin je bestanden zet, niet de koppeling bij
   [AI-assistenten](ai-assistenten.nl.md).
3. Zet het sjabloon en al je bestanden uit MoneyMonk in de chat. Kopieer de
   opdracht hieronder en plak hem erbij.

Je laat die dienst dan wel je administratie lezen.

```text
Ik stap over van MoneyMonk naar Huismus. Zet mijn gegevens om naar het importsjabloon van Huismus.

Wat ik je geef:
- het importsjabloon van Huismus (een zip);
- mijn export uit MoneyMonk: mijn contacten (CSV), per boekjaar een zip met bestanden, de grootboekmutatiekaart (CSV) en per boekjaar een auditfile (XML).

Waar het hoort:
- Contacten die klant zijn → klanten.csv.
- Elke pdf van een factuur of creditfactuur in de map Verkoopfacturen → een rij in facturen.csv en de regels in regels.csv, zoals ze op de pdf staan. Een creditfactuur is een creditnota. De pdf zelf → de map voor pdf's van facturen of creditnota's.
- Elke pdf in de map Offertes → offertes.csv en regels.csv.
- Uitgaven haal je uit de grootboekmutatiekaart → uitgaven.csv en uitgaveregels.csv. Neem alleen boekingen van inkopen en kosten mee als uitgave, geen verkoop, bank of betalingen.
- Bestanden in de map Inkoopfacturen → de map voor bonnetjes.
- De auditfile gebruik je om te controleren of er een factuur ontbreekt of een totaal afwijkt.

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
omzet bij **Rapporten › Jaaroverzicht** met die in MoneyMonk.

## Als je opzegt

Volgens MoneyMonk krijg je na het opzeggen, aan het eind van je lopende
periode, een gratis Uitloopabonnement van 12 maanden. Daarin kun je inloggen
om je gegevens te bekijken en te downloaden, maar niets meer toevoegen of
wijzigen. MoneyMonk raadt aan om de auditfile van al je boekjaren te
exporteren, en per boekjaar een export van je bestanden. [Zo beschrijft
MoneyMonk het in zijn hulp](https://www.moneymonk.nl/help/196-wat-gebeurt-er-met-mijn-data-als-ik-mijn-abonnement-opzeg).
