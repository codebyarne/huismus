# Uitgaven

Houd je kosten bij met het bonnetje erbij. Op het jaaroverzicht zie je dan je
omzet, je kosten en wat je overhoudt.

## Een uitgave toevoegen

Klik bij **Uitgaven** op **Nieuwe uitgave**, of op het overzicht op
**Uitgave**. Vul de datum, de leverancier en een omschrijving in, en per
regel het bedrag en een categorie.

Vul het bruto bedrag in: wat je echt betaald hebt, inclusief eventuele btw.
Gebruik je de kleineondernemersregeling (KOR), dan is de btw optioneel. Wil je hem erbij zien, vul hem dan
ook in. Dat is alleen ter informatie en telt nergens mee.

Gebruik je de KOR niet, dan vul je bij elke regel de btw in zoals op het
bonnetje, en kies je het btw-tarief: 21%, 9%, 0% of geen btw, of btw verlegd
(Nederland, ander EU-land of buiten de EU). Staat er geen btw op het
bonnetje, vul dan 0 in en kies 0% of geen btw. Huismus rekent de btw niet
zelf uit: het bewaart wat jij invult.

Betaalde je voor dingen uit verschillende categorieën in één keer, zoals een
laptop en een tas? Gebruik dan **Regel toevoegen** en geef elke regel zijn
eigen categorie.

**Privé betaald.** Betaalde je iets voor de zaak met je eigen geld, niet van
de zakelijke rekening? Vink dan **Privé betaald** aan, ook als je contant
betaalde. De uitgave telt gewoon
mee in je kosten. Huismus zoekt er geen afschrijving bij en boekt het als
privéstorting. Je boekhouder ziet het in de auditfile.

**Geen zakelijke rekening?** Zet dan bij **Instellingen → Bedrijf** **Alleen een
privérekening, geen zakelijke rekening** aan. Het vinkje verdwijnt en Huismus
boekt elke nieuwe uitgave en betaling als privé. Klopt een oudere uitgave nog
niet, open hem dan en vink **Privé betaald** aan.

## Nog te betalen

Kreeg je een rekening die je later betaalt? Kies bij **Betaling** voor
**Nog te betalen** en vul de **Vervaldatum** in, als die op de rekening staat.
Huismus zet hem bij **Te doen** als hij bijna vervalt, en bij de uitgaven staat
hij als **Open**, of als **Te laat** na de vervaldatum. Kies bij de uitgaven
**Nog te betalen** om alleen die te zien, van alle jaren.

Betaald? Leest Huismus je bankafschrift, dan vindt het de afschrijving zelf.
Anders klik je op de uitgave op **Betaald** en vul je de datum in. Betaalde je
met je eigen geld, vink dan **Privé betaald** aan. Klopt het niet, dan zet
**Terugdraaien** hem weer open.

Betaal je in delen? Vul bij **Betaald** het **Bedrag** in dat je nu betaalt. De
rest blijft open, en de uitgave staat als **Deels betaald**. Elke betaling staat
op de uitgave, met **Terugdraaien**. Een afschrijving die lager is dan wat
openstaat, boekt Huismus ook als deelbetaling.

De kosten tellen op de datum van de uitgave, ook als je pas later betaalt. Tot
je betaalt, staat het bedrag in je boekhouding bij crediteuren: wat je nog moet
betalen.

### Btw verlegd

Staat er op een bonnetje of e-factuur "btw verlegd", dan rekende je leverancier
geen btw. Die btw geef je zelf aan in je btw-aangifte, bij vraag 2a, 4a of 4b.
Onder voorwaarden mag je hem bij 5b weer aftrekken. Kies bij de regel **Btw
verlegd** (Nederland, ander EU-land of buiten de EU) en vul bij **Btw** de btw
in die je zelf aangeeft. Huismus zet die regel dan in je btw-aangifte. Wat voor
jouw geval geldt, staat in de [Toelichting bij de btw-aangifte
2026](https://download.belastingdienst.nl/belastingdienst/docs/toelichting_bij_btw_aangifte_ob0731t63fd.pdf)
van de Belastingdienst.

## Bonnetjes

Sleep een bonnetje op de uitgave, of kies een bestand: een foto (JPG, PNG of
HEIC), een pdf of een e-factuur (xml). Een HEIC-foto bewaart Huismus als JPG, en een grote foto kleiner: hooguit 2000
pixels aan de lange kant, dat leest nog goed. Bij een nieuwe uitgave kan dat al bovenaan het formulier, voordat je op
**Opslaan** klikt. Een uitgave kan meer bonnetjes hebben: de rest voeg je toe
na het opslaan.

Op je telefoon kies je bij een nieuwe uitgave eerst: een foto maken, een
foto of bestand kiezen, of zonder bonnetje. Zie [Op je
telefoon](telefoon.nl.md).

Bonnetjes van onderweg kun je ook in een map zetten die Huismus zelf
ophaalt. Zie [Bonnetjes onderweg](bonnetjes.nl.md).

## Een e-factuur

Steeds meer leveranciers sturen hun factuur ook als e-factuur: een xml-bestand
(UBL). Daar staan de leverancier, de datum, de bedragen en de btw per tarief al
in. Kies zo'n bestand bij **Nieuwe uitgave** in het vak **Bonnetje**, of zet
het in je bonnetjesmap. Huismus vult de uitgave dan zelf in, zonder AI-dienst:

- de datum en de leverancier van de factuur;
- als omschrijving "Factuur" met het nummer van de leverancier;
- een regel per btw-tarief, met het bedrag inclusief btw en de btw, tot op
  de cent zoals op de factuur.

De uitgave staat daarna bij **Verwerken** om na te kijken. Kies een categorie
en klik op **Klopt**.

Zit er een pdf in de e-factuur, dan is die het bonnetje. Zo niet, dan maakt
Huismus een pdf om de factuur te bekijken. Het xml-bestand blijft altijd bij
de uitgave: dat is het origineel.

Is de btw verlegd, dan staat er op de e-factuur geen btw. Het tarief vult
Huismus in; de btw die je zelf aangeeft, vul jij in.

Kan Huismus het bestand niet invullen, bijvoorbeeld een creditnota of een
factuur in dollars, dan komt het bij **Bonnetjes zonder uitgave**. Daar maak
je de uitgave zelf.

## Categorieën

Mis je een categorie terwijl je een uitgave invult? Typ de naam in het veld
**Categorie**. Huismus maakt hem als je de uitgave opslaat. Een
nieuwe regel begint met de categorie van de regel erboven.

Via **Categorieën** in het menu, onder Uitgaven, maak, hernoem en sorteer je je
categorieën. Op je telefoon staat het boven aan Uitgaven. Sleep een categorie aan de greep naar een andere plek, of gebruik
de pijltjes omhoog en omlaag. Huismus bewaart de volgorde meteen. In die
volgorde staan ze ook in keuzelijsten. Klik op een categorie om de uitgaven
erin te zien, van alle jaren.

Bij **Bewerken** kies je ook de **Soort kosten**. Huismus stelt er een voor bij
de naam, zoals Telefoonkosten bij "Telefoon". Je boekhouder ziet die code (uit
het Referentie Grootboekschema, RGS) in de [auditfile](exporteren.nl.md#de-auditfile).
Kies je niets, dan verandert het voorstel mee als je de naam verandert.

## Projecten

Een categorie zegt wat voor kosten het zijn. Een **project** zegt waar een
uitgave, factuur of offerte bij hoort: een opdracht, een klant of een onderdeel
van je bedrijf. Zo zie je wat een opdracht je opbracht en kostte, zonder
categorieën als "Reiskosten project A" en "Reiskosten project B". Boekhouders
noemen dit ook kostenplaatsen.

- Je maakt projecten via **Projecten** in het menu, onder Uitgaven. Op je
  telefoon staat het boven aan Uitgaven. Daar hernoem en sorteer je ze ook, net als categorieën.
- Heb je een project, dan staat bij elke uitgaveregel het veld **Project**, en
  ook bij elke regel van een factuur, offerte of creditnota. Kiezen hoeft niet.
- Geef je een artikel een project, dan krijgt een regel uit dat artikel het
  vanzelf.
- In de lijst Uitgaven filter je op een project. Je ziet dan alleen de
  bedragen van de regels met dat project.
- In het jaaroverzicht staat het blok **Per project**: per project je omzet, je
  kosten en je winst, met de rest onder **Zonder project**. Klik op de kosten
  van een project om die uitgaven te zien.
- Is een project klaar, dan **archiveer** je het. Je kiest het dan niet meer bij
  een nieuwe regel, maar de uitgaven houden het en het blijft in het
  jaaroverzicht. Verwijderen kan alleen als er geen uitgave, factuur of offerte
  bij hoort.

## Investeringen

Iets wat je een paar jaar gebruikt, zoals een laptop, trek je niet in één
keer af. Je verdeelt de kosten over de jaren
([Wat is afschrijven?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/afschrijving/wat_is_afschrijven)).

1. Open **Uitgaven → Investeringen**. Onder
   **Mogelijke investeringen** staan je uitgaven van € 450 of meer die nog geen
   investering zijn. Klik op **Maak er een investering van**. Op zo'n uitgave
   zelf staat dezelfde link onder de regels. Huismus
   bewaart eerst wat je veranderde.
2. Horen andere regels van de uitgave erbij, zoals een computer en zijn
   beeldscherm? Vink ze aan bij **Hoort erbij**.
3. Kies de soort, de maand dat je het in gebruik nam, hoeveel jaar je het
   denkt te gebruiken en wat het aan het eind nog waard is.

De aanschafwaarde komt van de regels: zonder btw als je de btw aftrekt, met
btw als je dat niet doet, zoals met de KOR
([Afschrijving berekenen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/afschrijving/hoe_berekent_u_het_bedrag_van_de_afschrijving)).
Per jaar mag je hoogstens 20% van de aanschafwaarde afschrijven, bij goodwill
10%. Onder € 450 mag je het bedrag in 1 keer als kosten nemen
([Investeren in bedrijfsmiddelen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/investeren_in_bedrijfsmiddelen)).

Huismus verdeelt het bedrag gelijk over de maanden, vanaf de maand dat je het
in gebruik nam. Wat in een jaar valt, staat in de
**Winst-en-verliesrekening** onder **Afschrijvingen**. Per investering zie je
het onder **Uitgaven → Investeringen**, met de boekwaarde aan het begin en
eind van het jaar. Een uitgave of regel met een investering verwijder je pas
na **Geen investering meer**.

## Zoeken en het jaaroverzicht

Bovenaan de lijst zoek je op leverancier of omschrijving, en filter je op
jaar en categorie. Klik op **Datum**, **Leverancier** of **Bedrag** boven de
lijst om erop te sorteren; nog een keer klikken draait de volgorde om. Op een
telefoon doe je dat met **Sorteren**.

Onder **Rapporten → Jaaroverzicht** staan per jaar je omzet, je kosten en het
verschil, ook per kwartaal. Gebruik je de KOR niet, dan zijn dat je kosten
zonder btw, met de voorbelasting apart (zie [KOR en btw](kor-en-btw.nl.md)).
Daar download je ook een CSV, of een export met alles erbij. Zie [Exporteren](exporteren.nl.md).
