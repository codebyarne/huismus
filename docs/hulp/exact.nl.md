# Overstappen uit Exact Online

Heb je je administratie in Exact Online? Dan haal je je gegevens eruit,
laat je ze door een AI-assistent omzetten naar het sjabloon van Huismus en
importeer je ze. Huismus doet eerst een proefdraai en slaat pas iets op als
jij dat kiest.

## Je gegevens uit Exact Online halen

Exact Online heeft geen export met alles erin. Je haalt per onderdeel een
bestand op. Exact noemt zo'n onderdeel een onderwerp, zoals relaties,
verkoopfacturen en transacties.

1. **Relaties, verkoopfacturen en transacties:** klik op de naam van je
   administratie en kies **Import/Export**. Kies bij **Methode** voor
   **CSV/Excel**. Klik bij het onderwerp op **Export**, vul de filters in en
   klik op **Exporteren**. Doe dat voor je relaties, je verkoopfacturen en je
   transacties. Heb je veel gegevens, dan krijg je meer bestanden: Exact zet
   hooguit 100 facturen of boekingen in één bestand. [Zo beschrijft Exact het
   in zijn hulp](https://support.exactonline.com/community/s/article/All-All-HNO-Task-general-importexport-gen-impexp-expdataincsvexct?language=nl_NL).
2. **Bijlagen:** klik op de naam van je administratie en kies **Stamgegevens ›
   Gegevensbeheer › Bijlagen downloaden**. Klik op **Start**. Je krijgt een
   zip met je bijlagen: pdf's, afbeeldingen en e-mails. Download hem binnen
   zeven dagen. Na een download kun je pas na 14 dagen een nieuwe zip maken.
   Doe dit dus als laatste, als je in Exact niets meer toevoegt. Zie je
   **Bijlagen downloaden** niet, dan mist je gebruiker de rol
   **Administraties aanmaken/verwijderen**. [Zo beschrijft Exact het in zijn
   hulp](https://support.exactonline.com/community/s/article/All-All-HNO-Task-general-backup-genbackup-downattacht?language=nl_NL).

Hoe je offertes exporteert, staat niet in de hulp van Exact. Ook niet hoe je
alleen je inkoopfacturen exporteert. De assistent haalt je uitgaven daarom
uit de transacties.

Of de factuurregels in de export van verkoopfacturen staan, en welke pdf's in
de zip met bijlagen zitten, staat er ook niet. Staan de regels er niet in, dan
leest de assistent ze uit de pdf's. Zit de pdf van een factuur er niet bij,
dan maakt Huismus hem zelf, met je bedrijfsgegevens van nu. Bewaar daarom de
pdf's die je klanten kregen ook zelf.

## Omzetten met een AI-assistent

1. Open in Huismus **Importeren**, kies **Uit een ander pakket of Excel** en
   klik op **Sjabloon downloaden**.
2. Open een AI-assistent, zoals ChatGPT of Claude. Dit is een gewone chat
   waarin je bestanden zet, niet de koppeling bij
   [AI-assistenten](ai-assistenten.nl.md).
3. Zet het sjabloon en al je bestanden uit Exact Online in de chat. Kopieer de
   opdracht hieronder en plak hem erbij.

Je laat die dienst dan wel je administratie lezen.

```text
Ik stap over van Exact Online naar Huismus. Zet mijn gegevens om naar het importsjabloon van Huismus.

Wat ik je geef:
- het importsjabloon van Huismus (een zip);
- mijn export uit Exact Online: relaties, verkoopfacturen en transacties als CSV of Excel (soms verdeeld over meer bestanden), en een zip met bijlagen.

Waar het hoort:
- Relaties die klant zijn → klanten.csv, hun contactpersonen → contactpersonen.csv.
- Verkoopfacturen → facturen.csv, hun regels → regels.csv. Zitten er creditnota's tussen, dan ook die. Staan de regels niet in de export, lees ze dan uit de pdf, als die in de bijlagen zit.
- Uitgaven haal je uit de transacties → uitgaven.csv en uitgaveregels.csv. Neem alleen boekingen van inkopen en kosten mee als uitgave, geen verkoop, bank of betalingen.
- Zitten er bonnetjes of inkoopfacturen in de bijlagen → de map voor bonnetjes.
- Gebruik de transacties ook om te controleren of er een factuur ontbreekt of een totaal afwijkt.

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
omzet bij **Rapporten › Jaaroverzicht** met die in Exact Online.

## Als je opzegt

Volgens Exact kun je na opzeggen nog in je administratie werken tot de einddatum
van je abonnement. Tot drie maanden na de dag dat je opzegt, kun je het
abonnement weer aanzetten. Daarna worden je gegevens verwijderd. Exact raadt
aan om eerst een back-up en een auditfile te maken; de back-up werkt alleen
in Exact Online zelf. [Zo beschrijft Exact het in zijn
hulp](https://support.exactonline.com/community/s/article/All-All-HNO-Task-general-genmysubs-cnlsubst?language=nl_NL).
