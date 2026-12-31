# Belastingregels

Naslag voor de `product-owner`-agent (`.claude/agents/product-owner.md`,
"Boekhouden in Nederland") en voor wie aan bedragen, btw of uitgaven in deze
codebase werkt. Hier staat wat de Belastingdienst over de btw publiceert, en sinds
sectie 7 over de winst voor de inkomstenbelasting (en sectie 9 over afschrijving), met de bronpagina erbij. **Dit is geen boekhoudkundig of fiscaal advies.** Regels
kunnen wijzigen na het nakijken. Controleer bij twijfel de bronpagina's zelf
of vraag een boekhouder.

Nagekeken op 6 november 2026; sectie 6 op 22 november 2026; sectie 7 op 23
november 2026; sectie 8 op 28 november 2026; sectie 9 op 19 december 2026; in sectie 6 "Gedeeltelijk aftrekbaar" op 19 december 2026. Op 22 november
2026 ook opnieuw nagekeken, voor de pagina's van Uitleg op de site
(`docs/uitleg/`, issue #308): de bronpagina's van sectie 1 (voorwaarden,
meedoen, aanmelden, afmelden), sectie 4 (de eerste twee bronpagina's) en
sectie 5 (de drie webpagina's); wat daarbij anders bleek, staat erbij. Alleen officiële bronnen: belastingdienst.nl (ook
de pdf's op `download.belastingdienst.nl`) en
Ondernemersplein (sinds kort `ondernemersplein.overheid.nl`; het oude adres
`ondernemersplein.kvk.nl` stuurt daarheen door). Citaten staan tussen
aanhalingstekens en zijn letterlijk overgenomen, ook de u-vorm. Een bedrag of
termijn staat hier alleen als hij letterlijk op de bronpagina staat; anders
staat er **Bron ontbreekt**.

Wat hier staat, mag Huismus in schermen en hulp uitleggen, in gewone taal en
met de bronpagina erbij (`CLAUDE.md`; besluit eigenaar 2026-11-22: richting
geven hoort bij boekhouden makkelijk maken). Wat hier niet staat, of "Bron
ontbreekt" heeft, beweert Huismus niet. Factuureisen staan in
`docs/invoice-requirements.md`.

## 1. KOR (kleineondernemersregeling)

### Omzetgrens

- "Per kalenderjaar hebt u een omzet van maximaal € 20.000. De maximale
  omzet van € 20.000 geldt voor het kalenderjaar waarin u zich aanmeldt, én
  voor het kalenderjaar daarvóór."
- Andere voorwaarden: de onderneming is in Nederland gevestigd, en de
  geleverde goederen of diensten zijn met btw belast.
- Omzet zonder KOR telt exclusief btw; met KOR: "het totaal van alle bedragen
  die u aan uw klant berekent."
- Meerdere subnummers binnen één onderneming: omzet bij elkaar optellen; de
  KOR geldt voor alle subnummers of voor geen enkele.

Bron: [Voorwaarden voor deelname aan de kleineondernemersregeling (KOR)](https://www.belastingdienst.nl/wps/wcm/connect/nl/btw/content/kor-voorwaarden)
(Belastingdienst)

### Wat meedoen betekent

- "U berekent geen btw aan uw klanten. U draagt dus ook geen btw af."
- "U vermeldt geen btw op uw facturen. U hoeft zelfs helemaal geen facturen
  te versturen voor de btw. U moet wel uw inkoopfacturen bewaren."
- Factureer je toch: "U vermeldt dan op de factuur dat een vrijstelling van
  toepassing is." Een vaste formulering staat niet op de pagina (zie ook
  `docs/invoice-requirements.md`, KOR; in Huismus is het de instelbare
  `kor_text`).
- "U doet geen btw-aangifte meer. Behalve in een aantal gevallen, dan moet u
  toch incidentele aangifte doen."
- "U trekt de btw over uw zakelijke kosten en investeringen niet af." Ook
  niet voor btw uit een ander EU-land. "Bewaar uw inkoopfacturen wel."
- "In sommige gevallen moet u de btw herzien die u eerder hebt afgetrokken."
- Boven de grens zegt deze pagina (22 november 2026): "Maar let op: zodra uw
  omzet boven de € 20.000 komt in 1 kalenderjaar, moet u zich meteen afmelden
  voor de KOR. Uw afmelding gaat dan direct in."

Bron: [Wat betekent meedoen met de kleineondernemersregeling (KOR)?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/kleineondernemersregeling/wat-betekent-meedoen-met-de-kleineondernemersregeling/wat-betekent-meedoen-met-de-kleineondernemersregeling)
(Belastingdienst)

Op de pagina over facturen onder de KOR staat het als vrijstelling: "Als u
hebt gekozen voor de kleineondernemersregeling, dan levert u vrijgestelde
goederen of diensten." Bron: [U maakt gebruik van de kleineondernemersregeling](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/factuureisen/aangepaste_regels_facturen/u_maakt_gebruik_van_de_kleineondernemersregeling)
(Belastingdienst, gewijzigd 2023-05-09; gelezen 2026-11-29). Daarom krijgt
een regel onder de KOR in de e-factuur de categorie "vrijgesteld"
(`docs/invoice-requirements.md`, "E-factuur (UBL)").

### Aanmelden

- Online in Mijn Belastingdienst Zakelijk, pas nadat je als btw-ondernemer
  geregistreerd bent (brief met omzetbelastingnummer en
  btw-identificatienummer).
- "uw aanmelding [moet] uiterlijk 4 weken vóór de ingangsdatum van de KOR bij
  ons binnen zijn." Bij kwartaalaangifte: 3 maart (vanaf 1 april), 2 juni
  (1 juli), 2 september (1 oktober), 3 december (1 januari).
- Binnen 8 weken een brief met de definitieve ingangsdatum; tot dan blijf je
  btw-aangifte doen.

Bron: [Aanmelden voor de kleineondernemersregeling (KOR)](https://www.belastingdienst.nl/wps/wcm/connect/nl/btw/content/aanmelden-kor)
(Belastingdienst)

### Afmelden, minimale duur en boven de grens

- Vrijwillig: "Dan mag u zich op elk moment afmelden. Uw afmelding gaat dan
  in op de 1e dag van het volgende kwartaal." De afmeldpagina: "met ingang
  van de 1e dag van uw aangiftetijdvak", en "uiterlijk 4 weken voor u de
  afmelding in wilt laten gaan."
- Een minimale deelnameduur noemen de pagina's niet. Wel een wachttijd na
  afmelden: "de rest van het kalenderjaar waarin u bent afgemeld, en het jaar
  erop." Daarna kun je je opnieuw aanmelden.
- Boven de grens: "Zodra uw omzet boven de € 20.000 in 1 kalenderjaar komt,
  mag u namelijk geen gebruik meer maken van de KOR. U moet zich op dat
  moment direct afmelden." En: "Ook de omzetoverschrijdende handeling zelf
  valt niet meer onder de btw-vrijstelling. U moet daarom over het volledige
  bedrag van die levering of dienst btw aan uw klant in rekening brengen."
- Afmelden in Mijn Belastingdienst Zakelijk; een papieren formulier wordt niet
  meer behandeld. Binnen 8 weken een brief met de definitieve einddatum.

Bron: [Afmelden voor de kleineondernemersregeling (KOR)](https://www.belastingdienst.nl/wps/wcm/connect/nl/btw/content/afmelden-kor)
(Belastingdienst), [Wat betekent meedoen met de kleineondernemersregeling (KOR)?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/kleineondernemersregeling/wat-betekent-meedoen-met-de-kleineondernemersregeling/wat-betekent-meedoen-met-de-kleineondernemersregeling)
(Belastingdienst)

### Wijzigingen per 2025 en 2026

- 2025: "Sinds 1 januari 2025 is het voor ondernemers die zakendoen in andere
  EU-landen mogelijk om deel te nemen aan de kleineondernemersregeling in de
  EU (EU-KOR)." Volgens Ondernemersplein: "Uw totale omzet mag dan maximaal
  €100.000 per kalenderjaar zijn."
- Registratiedrempel: "Hebt u een jaaromzet van maximaal € 2.200? En bent u
  niet verplicht uw onderneming in te schrijven bij de Kamer van Koophandel
  (KVK)?" Dan hoef je je niet als btw-ondernemer aan te melden en gelden
  dezelfde gevolgen als bij de KOR. Sinds wanneer: **Bron ontbreekt**.
- Andere wijzigingen per 2025 (bijvoorbeeld van de deelnameduur) of per 2026:
  **Bron ontbreekt**. De nagekeken pagina's noemen er geen.

Bron: [Kleineondernemersregeling (KOR)](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/kleineondernemersregeling/)
(Belastingdienst), [Registratiedrempel voor kleine ondernemers](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/kleineondernemersregeling/registratiedrempel-voor-kleine-ondernemers)
(Belastingdienst), [Btw-regelingen en -vrijstellingen](https://ondernemersplein.overheid.nl/geldzaken-en-belastingen/omzetbelasting-btw/btw-regelingen/)
(Ondernemersplein, gepubliceerd door de Belastingdienst)

## 2. Btw-tarieven en btw verlegd

- "Het algemene btw-tarief is 21%. Voor sommige goederen en diensten geldt het
  lage tarief van 9%, het 0%-tarief of een vrijstelling."
- 21 % geldt voor alles wat niet vrijgesteld is en niet onder 9 % of 0 % valt.
  9 % geldt voor "een beperkt aantal goederen" en "een aantal diensten".
- 0 % meestal bij levering van goederen aan het buitenland; "u [vermeldt] op
  de factuur dat het 0%-tarief is toegepast."
- Welke goederen en diensten precies onder 9 % of 0 % vallen: niet hier
  overgenomen, zie de subpagina's van de bron.

Bron: [Tarieven en vrijstellingen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/)
(Belastingdienst)

- Btw verlegd: "In een aantal gevallen betaalt niet u de btw, maar de
  ondernemer aan wie u diensten of goederen levert." Onder meer bij zakendoen
  met het buitenland, onderaanneming in bouw, schoonmaak en hoveniers, en
  mobiele telefoons, chips, laptops en tablets.
- Op de factuur: "rekent u geen btw, maar vermeldt u op de factuur: 'btw
  verlegd' en het btw-identificatienummer van die afnemer. De vergoeding
  vermeldt u per btw-tarief."

Bron: [Verleggingsregeling](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_berekenen_aan_uw_klanten/waarover_btw_berekenen/verleggingsregeling/)
(Belastingdienst), [Wanneer btw verleggen?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_berekenen_aan_uw_klanten/waarover_btw_berekenen/verleggingsregeling/wanneer_btw_verleggen/wanneer_btw_verleggen)
(Belastingdienst), [U maakt gebruik van de verleggingsregeling](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/factuureisen/aangepaste_regels_facturen/u_maakt_gebruik_van_de_verleggingsregeling)
(Belastingdienst)

## 3. Zonder KOR: voorbelasting aftrekken

- "Als u uitgaven doet voor uw onderneming, mag u de btw hierover aftrekken.
  Dit noemen we: aftrekken als voorbelasting. U doet dit in uw btw-aangifte."
  Over inkopen, kosten en investeringen.
- Voorwaarden: je gebruikt het voor omzet belast met 21 %, 9 % of 0 % of met
  verlegde btw (niet voor vrijgestelde omzet); "U krijgt een factuur waarop
  btw staat. Deze factuur moet voldoen aan de eisen voor een btw-factuur.";
  en het is echt aan je geleverd.
- "Als ondernemer moet u zelf kunnen aantonen dat u btw mag aftrekken over
  zakelijke uitgaven."
- Wanneer: "in het aangiftetijdvak waarin die btw aan u in rekening is
  gebracht. Ook als u uw leveranciers nog niet hebt betaald."
- Niet aftrekbaar onder meer: privégebruik; relatiegeschenken en
  personeelsvoorzieningen maar beperkt.

Bron: [Welke btw mag u aftrekken?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/welke_btw_is_aftrekbaar/welke_btw_mag_u_aftrekken)
(Belastingdienst), [Hoe werkt aftrekken van btw?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/welke_btw_is_aftrekbaar/hoe_werkt_aftrekken_van_btw)
(Belastingdienst), [Btw aftrekken? Houd dan rekening met deze regels en voorwaarden](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/)
(Belastingdienst)

### Eisen aan een inkoopfactuur of kassabon

- Een inkoopfactuur moet aan de gewone factuureisen voldoen; die staan in
  `docs/invoice-requirements.md`.
- Vereenvoudigde factuur: mag bij "het factuurbedrag is maximaal € 100
  (inclusief btw)". Daarop in elk geval: de datum van uitreiken, naam en
  adresgegevens van de leverancier, welke goederen of diensten, en "de btw of
  de gegevens aan de hand waarvan de btw kan worden berekend".
- Brandstofbon voor een landvoertuig: tot en met € 100 volstaat "aannemelijk
  [...] maken dat u de afnemer bent"; boven € 100 "moet u te identificeren zijn
  als afnemer", bijvoorbeeld door met pinpas, creditcard of tankpas te betalen.
- Openbaar vervoer en taxi: "Het vervoersbewijs geldt dan als factuur. U mag
  dan zelf 9% btw uit de factuur of het vervoersbewijs opvoeren als
  voorbelasting."
- Een gewone kassabon als zodanig: de nagekeken pagina's zeggen er niets apart
  over; ze spreken van een (vereenvoudigde) factuur. **Bron ontbreekt** voor
  een eigen regel over kassabonnen.

Bron: [Vereenvoudigde factuur](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/facturen_maken/factuureisen/aangepaste_regels_facturen/vereenvoudigde_factuur)
(Belastingdienst), [Btw aftrekken bij bijzondere facturen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/welke_btw_is_aftrekbaar/bijzondere_situaties/bijzondere_facturen)
(Belastingdienst)

## 4. Btw-aangifte

- "U kunt btw-aangifte doen per maand, per kwartaal of per jaar." "De meeste
  ondernemers doen btw-aangifte per kwartaal." Je krijgt een brief met je
  tijdvak.
- Ook zonder btw in een periode: "U moet altijd btw-aangifte doen" (een
  0-aangifte of nihilaangifte).
- Uiterste datum: per kwartaal of maand "uiterlijk op de laatste dag van de
  maand die volgt op het kwartaal of de maand waarover u aangifte doet"; per
  jaar "vóór 1 april van het eerstvolgende jaar." Uitstel alleen bij een
  calamiteit.
- Te laat aangifte doen of betalen: een naheffingsaanslag en boetes.

Bron: [Btw-aangifte: waar moet u aan denken?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aangifte_doen_en_betalen/btw-aangifte-waar-moet-u-aan-denken/)
(Belastingdienst)

### Welke bedragen erin komen

- "U geeft in uw aangifte de btw aan die u hebt berekend aan uw klanten, en de
  btw die u kunt aftrekken." (Btw-aangifte: waar moet u aan denken?, sectie 4
  hierboven; nagekeken 22 november 2026. De zin die hier eerder stond, "In de
  aangifte vermeldt u de btw die u hebt berekend aan uw klanten, en de btw die
  uw leveranciers aan u hebben berekend.", staat niet meer op de nagekeken
  pagina's.) Het verschil betaal je of krijg je terug.
- Rubrieken die het stap-voor-stap-voorbeeld noemt:
  - 1a "Levering/diensten belast met hoog tarief": links de omzet exclusief
    btw, rechts de btw.
  - 3 en 4: leveringen en diensten met het buitenland.
  - 5a "Verschuldige btw (rubrieken 1 t/m 4)": het totaal.
  - 5b "Voorbelasting": de aftrekbare btw op inkopen.
- Alle rubrieken volgens de Toelichting 2026 (voor ondernemers in
  Nederland):
  - 1a en 1b "Leveringen/diensten belast met hoog of laag tarief": "Vul in de
    kolom 'Omzet' het bedrag waarover btw wordt berekend in. Vul in de kolom
    'Btw' het btw-bedrag in."
  - 1c "Leveringen/diensten belast met overige tarieven, behalve 0%" (het
    voorbeeld is een sportkantine met een forfaitair tarief).
  - 1d "Privégebruik": "Vul deze vraag alleen in de laatste aangifte van het
    jaar in."
  - 1e "Leveringen/diensten belast met 0% of niet bij u belast": onder meer
    het 0%-tarief in Nederland en "leveringen van goederen en diensten waarbij
    de btw verlegd is naar een andere ondernemer".
  - 2a "Leveringen/diensten waarbij de btw naar u is verlegd": je rekent de
    verlegde btw zelf uit en mag hem onder voorwaarden aftrekken bij 5b. "Toch
    moet u vraag 2a en 5b invullen."
  - 3a uitvoer buiten de EU, 3b leveringen naar of diensten in andere
    EU-landen (ook in de opgaaf ICP), 3c installatie en afstandsverkopen
    binnen de EU.
  - 4a en 4b leveringen en diensten uit landen buiten en binnen de EU, met de
    btw die je zelf aangeeft en bij 5b weer aftrekt.
  - 5b "Voorbelasting": "De btw die u als voorbelasting aftrekt, moet u kunnen
    aantonen met facturen die aan de wettelijke eisen voldoen."
- "Leveringen van goederen en diensten die onder een vrijstelling vallen, hoeft
  u niet aan te geven."
- "Rond alle bedragen af op hele euro's. Dit mag u in uw voordeel doen."
- In de laatste aangifte van het jaar komen afrekeningen over het kalenderjaar,
  zoals privégebruik.

Bron: [Ik moet btw-aangifte doen - hoe vul ik die in?](https://www.belastingdienst.nl/wps/wcm/connect/nl/btw/content/ik-moet-btw-aangifte-doen-hoe-vul-ik-die-in)
(Belastingdienst), [Btw-aangifte invullen en versturen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aangifte_doen_en_betalen/btw-aangifte-waar-moet-u-aan-denken/hoe-btw-aangifte-invullen-en-versturen)
(Belastingdienst), [Toelichting bij de btw-aangifte (omzetbelasting) 2026](https://download.belastingdienst.nl/belastingdienst/docs/toelichting_bij_btw_aangifte_ob0731t63fd.pdf)
(Belastingdienst, pdf, oktober 2026)

### Rubrieken in detail (Toelichting 2026)

Nagekeken op 7 november 2026 voor het btw-aangifterapport (SPEC.md M21, deel
4). Letterlijk uit de Toelichting 2026 (pdf hierboven), met de bladzijde.

- Titels zoals in de toelichting (blz. 11–15): 1a en 1b "Leveringen/diensten
  belast met hoog of laag tarief"; 1e "Leveringen/diensten belast met 0% of
  niet bij u belast"; 2a "Leveringen/diensten waarbij de btw naar u is
  verlegd"; 3a "Leveringen naar landen buiten de EU (uitvoer)"; 3b "Leveringen
  naar of diensten in landen binnen de EU"; 4a "Leveringen/diensten uit landen
  buiten de EU"; 4b "Leveringen/diensten uit landen binnen de EU"; 5b
  "Voorbelasting". Engels (blz. 36–39): 1e "Supplies/services taxed at 0% or
  not taxed to you", 2a "Supplies/Services where the VAT has been reversed to
  you", 3b "Supplies to or services in countries within the EU", 4a
  "Supplies/services from countries outside the EU", 4b "Supplies/services
  from countries within the EU", 5b "Input VAT".
- 1e (blz. 12): "Vul hier de omzet in van goederen en diensten die u in
  Nederland levert tegen het 0%-tarief of die niet bij u belast zijn." Onder
  meer het 0%-tarief, "behalve export (vraag 3a) of intracommunautaire
  leveringen (vraag 3b)", en "leveringen van goederen en diensten waarbij de
  btw verlegd is naar een andere ondernemer".
- 3b (blz. 13): "het bedrag [...] van de goederen en diensten die u hebt
  geleverd naar en in andere landen binnen de EU", ook in de opgaaf ICP.
  "Bij de intracommunautaire diensten gaat u uit van het tijdvak waarin deze
  diensten worden geleverd. De factuurdatum is hierbij niet van belang."
  Intracommunautaire diensten: "diensten die u hebt geleverd aan een
  ondernemer in een ander EU-land."
- Diensten aan een ondernemer buiten de EU: de toelichting noemt ze niet
  apart; ze verwijst naar het hulpmiddel "Btw bij diensten in en uit het
  buitenland" (blz. 14). Ondernemersplein: "Deze diensten zijn meestal belast
  in het land van de afnemer van de dienst." En bij een afnemer buiten de EU:
  "U zet geen btw op de factuur. En u geeft deze dienst niet aan in uw
  Nederlandse btw-aangifte." Een rubriek (1e, 3a of 3b) noemen de nagekeken
  pagina's hiervoor niet; 3a gaat over uitvoer van goederen.
  Bron: [Btw bij diensten in het buitenland](https://ondernemersplein.overheid.nl/internationaal-ondernemen/douane-en-belastingen/btw-bij-diensten-in-het-buitenland/)
  (Ondernemersplein, nagekeken 7 november 2026).
- 4a en 4b (blz. 14–15): diensten afgenomen van een ondernemer buiten of
  binnen de EU, "die de btw naar u heeft verlegd". "Vul in de linkerkolom de
  waarde in [...]. In de rechterkolom vult u de btw in. U hoeft deze bedragen
  niet te splitsen naar de verschillende btw-tarieven." Bij 4b: "Dit geldt
  niet voor diensten aan onroerende zaken. Die vult u in bij vraag 2a."
- 5b (blz. 15): "U doet dat in het aangiftetijdvak waarin die btw aan u in
  rekening is gebracht." "De voorbelasting bestaat onder meer uit: btw die
  andere ondernemers aan u in rekening hebben gebracht [en] btw die u moet
  aangeven, omdat de btw naar u is verlegd", zoals bij 2a, 4a of 4b.
- In welk tijdvak een gewone verkoopfactuur in Nederland meetelt (de
  factuurdatum of iets anders): **Bron ontbreekt** in de nagekeken
  toelichting.

### Opgaaf ICP

Nagekeken op 28 november 2026 voor het overzicht bij de opgaaf ICP (issue
#168). Letterlijk uit de pagina's en de toelichting hieronder.

- Wanneer: "U doet naast uw btw-aangifte een opgaaf ICP als u:
  intracommunautair goederen of diensten levert aan klanten in andere
  EU-landen die hun juiste btw-identificatienummer aan u hebben verstrekt"
  (toelichting 2024, blz. 2). Bij een dienst aan een ondernemer in een ander
  EU-land: "U stuurt een factuur zonder btw waarop u noteert: 'btw
  verlegd'.", "U geeft deze dienst aan in uw btw-aangifte." en "U geeft deze
  dienst op in uw 'Opgaaf intracommunautaire prestaties'." (pagina Btw
  berekenen bij diensten).
- Wat erin komt: "Vermeld per afnemer: het btw-identificatienummer [en] het
  totaalbedrag van de leveringen van goederen of diensten in het tijdvak"
  (toelichting, blz. 8, rubriek 3).
- Creditnota's: "Creditnota's (bijvoorbeeld door annulering of
  prijsvermindering) vermeldt u in rubriek 3 'Gegevens intracommunautaire
  prestaties'." (blz. 8). Een fout in een eerdere opgaaf: "U corrigeert die
  door in de volgende opgaaf ICP de juiste gegevens in te vullen." (pagina
  Opgaaf ICP), per regel met tijdvak, btw-identificatienummer en een bedrag
  met "'+' of een '-'" (toelichting, blz. 7, rubriek 2).
- Tijdvak van een dienst: "Intracommunautaire diensten geeft u aan in het
  tijdvak waarin u de dienst hebt geleverd. U hoeft geen opgaaf ICP te doen
  als u in een tijdvak niets hebt geleverd." (pagina Opgaaf ICP). "De
  factuurdatum is hierbij niet van belang." (toelichting, blz. 8).
- Hoe vaak: "De opgaaf ICP over uw diensten mag u per maand, per kwartaal of
  per jaar doen. Wilt u per jaar uw opgaaf ICP doen, dan moet u daarvoor een
  vergunning hebben." (pagina Tijdvak opgaaf ICP).
- Gelijk aan 3b: "Het totaal van de opgaaf ICP moet dus gelijk zijn aan het
  bedrag dat u over dezelfde periode invult in uw btw-aangifte bij Rubriek 3b
  'Leveringen naar/diensten in landen binnen de EU'." (pagina Opgaaf ICP).
  "Denk er daarbij aan dat het tijdvak waarover u uw btw-aangifte moet doen,
  niet gelijk hoeft te zijn aan de periode waarover u deze opgaaf ICP doet."
  (toelichting, blz. 8).
- Niet in de opgaaf: "intracommunautaire diensten die in het land van uw
  afnemer zijn vrijgesteld van btw", "[...] belast met 0%", diensten onder
  het éénloketsysteem (OSS), "diensten die te maken hebben met onroerend
  goed", toegang tot evenementen, en "diensten die restaurants en
  cateringbedrijven leveren" (toelichting, blz. 5).
- Waar: via Mijn Belastingdienst Zakelijk, "ruimte voor maximaal 100
  regels" (toelichting, blz. 3).
- Afronden op hele euro's: **Bron ontbreekt** in de nagekeken pagina's en
  toelichting.
- De opgaaf ICP met de KOR: **Bron ontbreekt**. De nagekeken pagina's van de
  Belastingdienst over de KOR en over de opgaaf ICP zeggen er niets over.
- Wanneer de opgaaf binnen moet zijn: **Bron ontbreekt** in de nagekeken
  pagina's (de toelichting heeft een tabel, maar die is voor het
  overzicht niet nodig).

Bron: [Opgaaf ICP bij zakendoen met andere EU-landen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/zakendoen_met_het_buitenland/goederen_en_diensten_naar_andere_eu_landen/opgaaf_icp/opgaaf_icp)
(Belastingdienst), [Tijdvak opgaaf intracommunautaire prestaties (ICP)](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/zakendoen_met_het_buitenland/goederen_en_diensten_naar_andere_eu_landen/opgaaf_icp/tijdvak_opgaaf_icp/tijdvak_opgaaf_icp)
(Belastingdienst), [Btw berekenen bij diensten leveren aan afnemers in andere EU-landen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/zakendoen_met_het_buitenland/goederen_en_diensten_naar_andere_eu_landen/btw_berekenen_bij_diensten/btw_berekenen_bij_diensten_aan_afnemers_in_andere_eu_landen)
(Belastingdienst), [Toelichting bij de opgaaf intracommunautaire prestaties 2024](https://download.belastingdienst.nl/belastingdienst/docs/toelichting-digitale-opgaaf-intracomm-pres-ob1291t41fd.pdf)
(Belastingdienst, pdf)

### Landen van de EU

De 27 lidstaten volgens de EU zelf: België, Bulgarije, Cyprus, Denemarken,
Duitsland, Estland, Finland, Frankrijk, Griekenland, Hongarije, Ierland,
Italië, Kroatië, Letland, Litouwen, Luxemburg, Malta, Nederland, Oostenrijk,
Polen, Portugal, Roemenië, Slovenië, Slowakije, Spanje, Tsjechië en Zweden.
Bijzondere btw-gebieden (zoals Noord-Ierland) noemt die pagina niet.

Bron: [EU-landen](https://european-union.europa.eu/principles-countries-history/eu-countries_nl)
(Europese Unie)

## 5. Bewaarplicht

- "U bent verplicht uw administratie 7 jaar te bewaren. Gegevens over
  onroerende zaken en rechten op onroerende zaken moet u 10 jaar bewaren."
- De termijn begint pas als een gegeven niet meer actueel is (voorbeeld: een
  leasecontract van 4 jaar, daarna 7 jaar).
- Kortere termijnen kun je afspreken, maar "De basisgegevens [...] zoals
  bijvoorbeeld de debiteuren- en crediteurenadministratie, de in- en
  verkoopadministratie en het grootboek, moet u altijd 7 jaar bewaren."
- Wat: "alle gegevens over uw onderneming die u vastlegt op papier of op een
  digitale manier", ook wat een boekhouder voor je bijhoudt, en ook na het
  stoppen van de onderneming.
- Hoe: "U bewaart de gegevens uit uw administratie in de originele vorm:
  digitaal of op papier." Digitaal: "moet u ervoor zorgen dat wij uw
  programma's en bestanden bij een controle kunnen gebruiken. Het is niet
  voldoende als u uw bestanden uitsluitend in afgedrukte vorm bewaart."
- Onroerende zaken: de webpagina zegt 10 jaar, de brochure "een
  bewaartermijn van 9 jaar, volgend op het jaar waarin het vastgoed in gebruik
  is genomen". Voor Huismus speelt dit niet; noem het niet zonder beide
  bronnen.
- De drie punten over scannen hieronder staan op 22 november 2026 niet op de
  webpagina "Hoe bewaart u uw administratie?". Of ze in de brochure staan, is
  die dag niet nagekeken. Tot dan: niet gebruiken in nieuwe tekst.
- Scannen (conversie): "Een balans en staat van baten en lasten op papier mag
  u niet converteren. Verder mag u alle gegevens converteren als u aan de
  volgende voorwaarden voldoet": je zet alle gegevens over, inhoudelijk juist,
  de nieuwe drager is de hele bewaartermijn beschikbaar, en je kunt ze binnen
  redelijke tijd leesbaar maken en laten controleren.
- "Scant u een document? Dan moet u de informatie op alle bladzijden (voor- en
  achterzijde) en bijlagen van het document converteren." Let ook op
  echtheidskenmerken zoals papiersoort, kleur, logo en watermerk.
- Een ontvangen factuur onderbouw je ook met de betaling (bankafschrift) en
  andere stukken, zoals offertes, orderbevestigingen en e-mails.
- "Voldoet u aan de voorwaarden? Dan hoeft u de originele gegevens niet te
  bewaren na een conversie."

Bron: [Hoe lang moet u uw administratie bewaren voor de btw: 7 of 10 jaar?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/administratie_bewaren/)
(Belastingdienst), [Wat moet u bewaren?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/administratie_bewaren/wat_moet_u_bewaren)
(Belastingdienst), [Hoe bewaart u uw administratie?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/administratie_bewaren/hoe_bewaart_u_uw_administratie)
(Belastingdienst), [Uw geautomatiseerde administratie en de fiscale bewaarplicht](https://download.belastingdienst.nl/belastingdienst/docs/geautomatiseerde_administratie_en_fiscale_bewaarplicht_al0401z14fd.pdf)
(Belastingdienst, pdf, juli 2026)

## 6. Vrijgestelde prestaties en geen ondernemer

Nagekeken op 22 november 2026 (issue #262).

### Wat vrijgesteld is

- "In een aantal branches en voor een aantal activiteiten bent u vrijgesteld
  van btw. U brengt dan geen btw in rekening."
- De lijst op de bronpagina: beleggingsgoud; collectieve
  belangenbehartiging; componisten, schrijvers, cartoonisten en journalisten;
  financiële diensten en verzekeringen; fondsenwervende activiteiten;
  gezondheidszorg; jeugd- en jongerenwerk; kansspelen; kantines;
  kinderopvang; levering roerende bedrijfsmiddelen; lezingen, excursies en
  rondleidingen; onderwijs; onroerende zaken; postdiensten; radio en
  televisie; samenwerkingsverbanden (koepelvrijstelling); sociaal-culturele
  instellingen; sportorganisaties en sportclubs; uitvaartondernemers. Elke
  categorie heeft een eigen pagina met de voorwaarden; die staan hier niet.
- Ondernemersplein: "Bijvoorbeeld als u bepaalde diensten verricht als zzp'er
  in de zorg. Of in het onderwijs."
- Zorg: "Medische handelingen die gericht zijn op de persoonlijke
  gezondheidskundige verzorging van de mens zijn vrijgesteld van btw."
- Onderwijs: "Onderwijs is vrijgesteld van btw. Dat geldt voor
  basisonderwijs tot en met hoger onderwijs, ook als een zelfstandig
  ondernemer dat uitvoert."
- Zorg en onderwijs, per opdracht: "Hebt u meerdere opdrachtgevers? Of
  verschillende overeenkomsten bij dezelfde opdrachtgever? Bepaal dan voor
  elke opdracht afzonderlijk of u btw moet berekenen of dat een vrijstelling
  geldt."

Bron: [Vrijstellingen van btw](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/vrijstellingen/)
(Belastingdienst), [Vrijstelling in de gezondheidszorg](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/vrijstellingen/gezondheidszorg/vrijstelling_in_de_gezondheidszorg)
(Belastingdienst), [Vrijstelling in het onderwijs](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/vrijstellingen/onderwijs/vrijstelling_in_het_onderwijs)
(Belastingdienst), [Btw-regelingen en -vrijstellingen](https://ondernemersplein.overheid.nl/geldzaken-en-belastingen/omzetbelasting-btw/btw-regelingen/)
(Ondernemersplein)

### Wat een vrijstelling betekent

- "Over vrijgestelde prestaties brengt u geen btw in rekening. [...] U mag
  de btw die u hiervoor hebt betaald over kosten en inkoop niet aftrekken in
  uw btw-aangifte."
- "Over vrijgestelde omzet hoeft u geen btw-aangifte te doen. Hebt u alleen
  vrijgestelde omzet? In een aantal gevallen moet u dan toch btw-aangifte
  doen." Welke gevallen: het hulpmiddel Incidentele btw-aangifte op de
  bronpagina.
- Alleen vrijgestelde prestaties: "U hoeft geen btw-aangifte te doen." "U
  hebt geen recht op teruggaaf van btw die u aan leveranciers hebt betaald."
- Wel ondernemer, geen aangifte: "Uw goederen of diensten zijn vrijgesteld
  van btw en er staat geen btw-aangifte voor u klaar in Mijn Belastingdienst
  Zakelijk." Dan: "U berekent dan ook geen btw aan uw klanten en trekt geen
  btw af."

Bron: [Wat moet u doen als u vrijgestelde goederen of diensten levert?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/vrijstellingen/wat_moet_u_doen_als_u_vrijgestelde_goederen_of_diensten_levert)
(Belastingdienst), [Vrijgestelde goederen of diensten leveren](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/wie_moeten_een_btw_administratie_bijhouden/vrijgestelde_goederen_of_diensten_leveren)
(Belastingdienst), [Ondernemer voor de btw](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/voor_wie_geldt_de_btw/ondernemer)
(Belastingdienst)

### Facturen

- "U bent niet verplicht facturen uit te schrijven."
- "Als u wel facturen uitschrijft, mag u hierop geen btw in rekening brengen.
  U vermeldt op de factuur dat een vrijstelling van toepassing is."
- "U vermeldt dus geen btw op uw facturen."
- Een vaste formulering voor die vermelding: **Bron ontbreekt**. De pagina's
  noemen er geen (net als bij de KOR, sectie 1).

Bron: [Vrijgestelde goederen of diensten leveren](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/wie_moeten_een_btw_administratie_bijhouden/vrijgestelde_goederen_of_diensten_leveren)
(Belastingdienst), [Wat moet u doen als u vrijgestelde goederen of diensten levert?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/vrijstellingen/wat_moet_u_doen_als_u_vrijgestelde_goederen_of_diensten_levert)
(Belastingdienst)

### Vrijgesteld en belast naast elkaar

- "Hebt u zowel vrijgestelde als belaste omzet? Dan splitst u deze in uw
  administratie."
- "Levert u deels vrijgestelde en deels niet-vrijgestelde goederen of
  diensten? Dan bent u verplicht een btw-administratie bij te houden."
- Drie soorten uitgaven: alleen voor belaste omzet ("geheel aftrekbaar"),
  alleen voor vrijgestelde omzet ("niet aftrekbaar"), voor beide
  ("gedeeltelijk aftrekbaar"). Voor dat laatste: "U berekent dan welk
  percentage van uw omzet bestaat uit belaste bedrijfsactiviteiten. De btw
  die over deze goederen en diensten is berekend, mag u voor dit percentage
  aftrekken."
- Zorg en onderwijs: "Bent u door ons geregistreerd als ondernemer met alleen
  vrijgestelde prestaties? En verricht u nu ook diensten waarvoor u wel btw
  moet berekenen? Dan moet u periodiek btw-aangifte gaan doen."

Bron: [Vrijgestelde goederen of diensten leveren](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/wie_moeten_een_btw_administratie_bijhouden/vrijgestelde_goederen_of_diensten_leveren)
(Belastingdienst), [Btw aftrekken bij belaste en vrijgestelde omzet](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/belaste_en_vrijgestelde_omzet/belaste_en_vrijgestelde_omzet)
(Belastingdienst), [Vrijstelling in de gezondheidszorg](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/tarieven_en_vrijstellingen/vrijstellingen/gezondheidszorg/vrijstelling_in_de_gezondheidszorg)
(Belastingdienst)

### Gedeeltelijk aftrekbaar: het percentage en de correctie

Nagekeken op 19 december 2026 (issue #282).

- Niet aftrekbaar: "Alleen de btw voor kosten die u maakt voor belaste omzet is
  aftrekbaar." Over kosten voor vrijgestelde omzet: "De btw die u hierover
  betaalt, is niet aftrekbaar."
- Welke omzet aftrek geeft: kosten die u gebruikt "voor omzet die belast is met
  21%, 9% of 0% btw", of "waarbij de heffing van btw is verlegd naar uw
  afnemer". Huismus telt omzet tegen 0% en verlegde omzet daarom mee als omzet
  met btw in het percentage hieronder (besluit product-owner 2026-12-19, #282).
- Het percentage, voor goederen en diensten die geen investeringsgoed zijn: "U
  doet dit op basis van uw omzetcijfers van het aangiftetijdvak waarin de btw aan
  u in rekening is gebracht." Verkoopt u in die periode bedrijfsmiddelen: "Dan
  laat u die opbrengst buiten beschouwing."
- Voorlopig aftrekken: "In het tijdvak waarin u de aanschaf doet, trekt u voor
  het belaste deel de btw af als voorbelasting."
- Werkelijk gebruik in plaats van de omzet: alleen als dat "een betere
  verdeelsleutel van de voorbelasting dan de omzetverhoudingen" is. "Dan moet u
  de btw splitsen op basis van het werkelijke gebruik." "Neem dan contact op met
  uw belastingkantoor." Een formule: **Bron ontbreekt**.
- Aan het eind van het jaar: "bekijkt u aan het einde van het jaar of de bij
  aankoop afgetrokken btw ook juist is". "In uw btw-aangifte geeft u dan een
  extra bedrag aan btw aan, of u trekt een extra bedrag af als voorbelasting."
  Het voorbeeld: "U trekt dan in uw laatste btw-aangifte van het jaar € 175 extra
  af." En: "De aftrek zoals die in het laatste aangiftetijdvak is vast komen te
  staan, is definitief."
- Investeringsgoederen hebben een eigen herziening over meer jaren ("Voor
  roerende investeringsgoederen en -diensten doet u dat 4 jaar.", "Voor
  onroerende zaken doet u dat in de 9 jaar"); niet in deze sectie uitgewerkt.
- Afronding van het percentage of van het bedrag: **Bron ontbreekt** (de
  voorbeelden rekenen met breuken als 2/3).
- Of niet-aftrekbare btw bij de kosten hoort: **Bron ontbreekt** op deze pagina's.

Bron: [Btw aftrekken bij belaste en vrijgestelde omzet](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/belaste_en_vrijgestelde_omzet/belaste_en_vrijgestelde_omzet)
(Belastingdienst), [Welke btw mag u aftrekken?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/welke_btw_is_aftrekbaar/welke_btw_mag_u_aftrekken)
(Belastingdienst), [Inschatting van het gebruik](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/belaste_en_vrijgestelde_omzet/inschatting_van_het_gebruik2/inschatting_van_het_gebruik)
(Belastingdienst), [Herziening aftrek niet-investeringsgoederen en -diensten](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/belaste_en_vrijgestelde_omzet/inschatting_van_het_gebruik2/herziening_aftrek_niet_investeringsgoederen_en_diensten)
(Belastingdienst), [Herziening aftrek bij investeringsgoederen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/belaste_en_vrijgestelde_omzet/inschatting_van_het_gebruik2/herziening_aftrek_bij_investeringsgoederen2/herziening_aftrek_bij_investeringsgoederen)
(Belastingdienst)

### Vrijstelling en de KOR

- Een voorwaarde van de KOR is dat de geleverde goederen of diensten met
  btw belast zijn (sectie 1). Van de vrijgestelde omzet telt alleen een deel mee voor de
  omzetgrens: "Ook telt btw-vrijgestelde omzet mee van leveringen van
  goederen en diensten die betrekking hebben op onroerende zaken,
  betaalmiddelen en effecten, financiële diensten en verzekeringsdiensten in
  Nederland (overige vrijgestelde omzet telt niet mee voor de omzetgrens)."

Bron: [Voorwaarden voor deelname aan de kleineondernemersregeling (KOR)](https://www.belastingdienst.nl/wps/wcm/connect/nl/btw/content/kor-voorwaarden)
(Belastingdienst)

### Geen ondernemer voor de btw

- "U bent ondernemer voor de btw als u zelfstandig een bedrijf of een beroep
  uitoefent."
- Waar de Belastingdienst op let: zelfstandig een bedrijf of beroep
  uitoefenen, "regelmatig inkomsten" hebben ("Het maakt niet uit of u winst
  of verlies maakt."), of "U exploiteert een vermogensbestanddeel of een
  recht."
- "Nadat u uw onderneming bij de Kamer van Koophandel hebt ingeschreven,
  laten wij u weten of u ondernemer bent voor de btw."
- "Maakt u deel uit van een samenwerkingsverband, zoals een maatschap of vof?
  Dan bent u meestal geen ondernemer voor de btw. Het samenwerkingsverband is
  wél ondernemer voor de btw."
- Een holding die alleen aandelen houdt, of een stichting of vereniging
  zonder economische activiteit: **Bron ontbreekt**. De nagekeken pagina's
  noemen ze niet.

Bron: [Voor wie geldt de btw?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/voor_wie_geldt_de_btw)
(Belastingdienst), [Ondernemer voor de btw](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/voor_wie_geldt_de_btw/ondernemer)
(Belastingdienst)

## 7. Winst-en-verliesrekening (inkomstenbelasting)

Voor issue #109 (winst-en-verliesrekening per jaar). Wat de aangifte
inkomstenbelasting van een ondernemer vraagt; investeringen en afschrijving
komen in #124 en staan hier alleen voor zover de aangifte er een regel voor heeft.

### Winst en de aangifte

- "In uw aangifte vermeldt u uw winst uit onderneming."
- "Winst uit onderneming berekent u door bepaalde fiscale regels toe te passen
  op uw commerciële winst-en-verliesrekening en balans."
- "Bij waardering en winstbepaling bepaalt u de jaarwinst volgens goed
  koopmansgebruik."
- "Het zakelijk deel is alleen voor ondernemers." Dat deel is de
  winst-en-verliesrekening ("Hierop staan de inkomsten en kosten van uw bedrijf
  in het afgelopen jaar.") en de balans.
- "Als ondernemer voor de inkomstenbelasting moet u uw aangifte digitaal doen."

### Rubrieken van de winst-en-verliesrekening

De pagina met de cijfers voor de aangifte noemt deze rubrieken (versie voor
de aangifte over 2025; een versie voor 2026 is op 23 november 2026 niet
gevonden):

- **Opbrengsten**: "Uw totale omzet." Je berekent die met je verkoopfacturen.
- **Inkoopkosten**: "Alle kosten voor het inkopen van grondstoffen en
  voorraad."
- **Afschrijvingen**: "Het totaalbedrag dat u in het afgelopen jaar hebt
  afgeschreven op uw bedrijfsmiddelen." (#124)
- **Bedrijfskosten**: "Alle kosten die u maakt om uw werk te kunnen doen."
  Voorbeelden op de pagina: "kosten voor uw auto, telefoon, internet,
  adviseurs, inventaris."
- **Financiële baten en lasten**: rente en notariskosten voor een lening.
- **Buitengewone baten en lasten**: "Denk bijvoorbeeld aan de bijtelling voor
  uw auto" (ook privégebruik van een fiets of woning).

Een verdere indeling van de bedrijfskosten (personeel, huisvesting, auto,
verkoop): **Bron ontbreekt**. De pagina geeft alleen voorbeelden. De
categorieën van de uitgaven in Huismus zijn dus de indeling van de gebruiker,
geen rubrieken van de aangifte.

### Btw in omzet en kosten

- Omzet: "Berekent u btw aan uw klanten? Ga dan uit van uw omzet zonder btw."
  En: "Brengt u geen btw in rekening? Ga dan uit van uw totale omzet." Dat
  laatste geldt ook met de KOR: daar breng je geen btw in rekening (sectie 1).
- Kosten: kun je de btw aftrekken als voorbelasting, "In dat geval trekt u bij
  de winstberekening de kosten af exclusief btw." En: "Soms kunt u de btw niet
  aftrekken. Dan mag u bij de winstberekening de kosten aftrekken inclusief
  btw."
- Met de KOR: "Ook doet u geen btw-aangifte en kunt u geen btw terugvragen
  over uw kosten en investeringen." Samen met de vorige regel: kosten dan
  inclusief btw. Geen nagekeken pagina zegt dat in één zin voor de KOR; noem
  in de app beide bronnen.
- Zo telt Huismus het al (harde regel 7, `CLAUDE.md`): zonder KOR kosten zonder
  btw, met de KOR of zonder btw om een andere reden bruto.

### Kleine kosten en bedragen

- "Koopt u een bedrijfsmiddel voor minder dan € 450? Dan trekt u het bedrag
  wel in 1 keer af als kosten." Met recht op btw-aftrek "neemt u de kostprijs
  exclusief btw"; zonder, "dan gaat u uit van € 450 inclusief btw."
- "Zakelijke kosten mag u helemaal aftrekken." "Kosten die geen zakelijk
  karakter hebben, mag u niet aftrekken."
- "Voor sommige kosten geldt een drempel van € 5.700." Dat gaat om voeding,
  drank en genotmiddelen, representatie, en congressen, seminars en
  studiereizen (Fiscale informatie 2025 en 2026).
- Een staat van baten en lasten in plaats van een winst-en-verliesrekening,
  of een vrijstelling voor kleine ondernemers: **Bron ontbreekt**. De
  nagekeken pagina's noemen het niet.

Bron: [Ondernemer? Bekijk welke cijfers nodig zijn voor uw belastingaangifte 2025](https://www.belastingdienst.nl/wps/wcm/connect/nl/belastingaangifte/content/ondernemer-bekijk-welke-cijfers-u-nodig-hebt-voor-uw-aangifte-inkomstenbelasting)
(Belastingdienst), [Aangifte inkomstenbelasting voor ondernemers](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/aangifte_inkomstenbelasting_voor_ondernemers)
(Belastingdienst), [Winst uit onderneming](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/winst_uit_onderneming)
(Belastingdienst), [Zakelijke kosten](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/zakelijke_kosten/zakelijke_kosten)
(Belastingdienst), [Kosten die u in 1 jaar mag aftrekken](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/zakelijke_kosten/kosten_die_u_in_1_jaar_mag_aftrekken)
(Belastingdienst), [Kleineondernemersregeling (KOR)](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/hoe_werkt_de_btw/kleineondernemersregeling/)
(Belastingdienst), [Winst-en-verliesrekening en balans](https://www.belastingdienst.nl/wps/wcm/connect/fisin/fisin2026/winst_en_verliesrekening_en_balans)
(Belastingdienst, Fiscale informatie 2026)

### Rubrieken van de balans

Voor issue #110 (balans). Nagekeken op 30 december 2026, Fiscale informatie 2026.

- **Activa** (7.6): immateriële vaste activa, materiële vaste activa, financiële
  vaste activa, voorraden, vorderingen, effecten, liquide middelen.
- **Passiva** (7.7): het ondernemingsvermogen, de terugkeerreserve,
  voorzieningen, langlopende schulden, kortlopende schulden.
- Privé (6.4.2): "Privéstortingen zijn ontvangsten die tot een verhoging van het
  ondernemingsvermogen leiden".
- Huismus toont alleen de rubrieken waar het iets op boekt. "Nog in te delen"
  (bankregels die nog niet verwerkt zijn) is van Huismus zelf.
- **Leningen** (7.7): een schuld staat bij de langlopende of de kortlopende
  schulden. Waar de grens ligt: **Bron ontbreekt**. In Huismus kiest de
  gebruiker zelf "Langer dan een jaar" of "Een jaar of korter". De rente hoort bij
  de financiële baten en lasten (hierboven). Dat een aflossing geen kosten is:
  **Bron ontbreekt**; Huismus zegt alleen wat het zelf doet.
- **Voorraad** (nagekeken op 31 december 2026): je waardeert hem aan het eind van
  elk boekjaar, normaal tegen de kostprijs. Lager mag alleen bij goederen die
  bijna niet meer te verkopen zijn (incourant). Of dat met of zonder btw is, zegt
  die pagina niet: **Bron ontbreekt**. Huismus rekent voorraad net als de kosten
  waar hij vanaf gaat: zonder btw als je de btw aftrekt (hierboven, "Btw in omzet
  en kosten"). Bron:
  [Waardering van voorraad](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/waardering-van-voorraad)
  (Belastingdienst).
- Of de aangifte een begin- en een eindbalans vraagt, en hoe je de eerste balans
  opstelt: **Bron ontbreekt**.

Bron: [Winst-en-verliesrekening en balans](https://www.belastingdienst.nl/wps/wcm/connect/fisin/fisin2026/winst_en_verliesrekening_en_balans)
(Belastingdienst, Fiscale informatie 2026), [Winst uit onderneming](https://www.belastingdienst.nl/wps/wcm/connect/fisin/fisin2026/winst_uit_onderneming)
(Belastingdienst, Fiscale informatie 2026)

## 8. Kilometers en rittenregistratie

Nagekeken op 28 november 2026. Wat de Belastingdienst zegt over zakelijke
kilometers van een ondernemer (inkomstenbelasting en btw) en over de
rittenregistratie. Bijtellingspercentages en de waarde van de auto staan hier
niet; zie de bronpagina "Privégebruik auto".

### Privévervoermiddel zakelijk gebruikt

- "Gebruikt u in uw onderneming een vervoermiddel dat uw privé-eigendom is of
  dat u privé huurt, bijvoorbeeld een auto, motor of een fiets? Dan mag u voor
  de zakelijke ritten € 0,25 per kilometer aftrekken van uw winst. In 2024 en
  2025 was dit bedrag € 0,23."
- Per jaar: "Dan mag u in 2026 voor de zakelijke ritten € 0,25 per kilometer
  van uw winst aftrekken. In 2025 was dit € 0,23." En: "Dan mag u in 2025 voor
  de zakelijke ritten € 0,23 per kilometer van uw winst aftrekken. In 2024 was
  dit ook € 0,23."
- "U mag geen kosten (zoals brandstof, verzekering, tol, parkeren) afzonderlijk
  aftrekken van uw winst. Deze kosten zijn verwerkt in het aftrekbare bedrag
  per kilometer."
- Woon-werkverkeer, inkomstenbelasting: "Woon-werkverkeer valt voor de
  inkomstenbelasting onder zakelijke kilometers." Ondernemersplein: "Woon-werkverkeer
  is voor de inkomstenbelasting zakelijk, dus deze kilometers kunt u aftrekken
  van de winst."
- Hoe je de zakelijke kilometers bijhoudt, voor de inkomstenbelasting:
  Ondernemersplein: "U mag zelf kiezen hoe u deze kilometers bijhoudt." Een
  vorm (rittenregistratie of iets anders) of een lijst met gegevens voor de
  € 0,25-aftrek: **Bron ontbreekt**. De pagina "Zakelijk gebruik
  privévervoermiddel" noemt er geen.
- Privé of zakelijk vermogen (inkomstenbelasting), volgens Ondernemersplein:
  "Rijdt u voor 90% of meer privé in uw auto? Dan hoort uw auto voor de
  inkomstenbelasting verplicht bij uw privévermogen." "Rijdt u voor 90% of meer
  zakelijk in uw auto? Dan heeft u een auto van de zaak." "Rijdt u meer
  zakelijke kilometers dan privékilometers? En rijdt u niet meer dan 500
  kilometer per jaar privé met uw auto? Ook dan hoort uw auto bij uw zakelijke
  vermogen." "In andere gevallen mag u zelf kiezen [...]."

Bron: [Zakelijk gebruik privévervoermiddel](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/zakelijk-gebruik-privevervoermiddel)
(Belastingdienst), [Zakelijk gebruik privévervoermiddel 2026](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/veranderingen-inkomstenbelasting-2026/zakelijk-gebruik-privevervoermiddel-2026)
(Belastingdienst), [Zakelijk gebruik privévervoermiddel 2025](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/verandering_inkomstenbelasting_vorige_jaren/veranderingen-inkomstenbelasting-2025/zakelijk-gebruik-privevervoermiddel-2025)
(Belastingdienst), [Uw privéauto zakelijk gebruiken](https://ondernemersplein.overheid.nl/geldzaken-en-belastingen/aftrekposten-en-fiscale-regelingen/uw-priveauto-zakelijk-gebruiken/)
(Ondernemersplein, gepubliceerd door de Belastingdienst)

### Privéauto zakelijk gebruikt: de btw

- "Gebruikt u een auto die tot uw privévermogen behoort, ook voor zakelijke
  doeleinden? [...] Dan kunt u de btw over het onderhoud en gebruik aftrekken.
  U kunt de btw alleen aftrekken over het gedeelte dat voor belaste omzet wordt
  gebruikt. Over het gedeelte dat voor privédoeleinden wordt gebruikt, kunt u
  geen btw aftrekken. Hierbij geldt woon-werkverkeer voor de btw als
  privégebruik."
- "Voor het bepalen van het privégebruik maakt het uit of u een
  kilometeradministratie bijhoudt."
- Met: "Houdt u een sluitende kilometeradministratie bij? Dan kunt u met behulp
  hiervan berekenen wat de verhouding is tussen zakelijk gebruik en
  privégebruik. Daarnaast kunt u berekenen of dat zakelijk gebruik betrekking
  heeft op belaste of vrijgestelde omzet." Het voorbeeld op de pagina: € 945
  btw × 45.000/60.000 km = € 709, "Vul dat bedrag in bij rubriek 5b
  (voorbelasting) van uw btw-aangifte."
- Zonder sluitende kilometeradministratie mag het "op een andere manier",
  "Bijvoorbeeld met gegevens in uw administratie over: de aard van uw
  onderneming; de zakelijke doeleinden waarvoor de auto wordt gebruikt; de
  functie en werkzaamheden van de gebruiker van de auto; de wijze waarop de auto
  voor privédoeleinden mag worden gebruikt of is gebruikt, bijvoorbeeld voor
  woon-werkverkeer". "U kunt ook statistische gegevens gebruiken [...]. U moet
  deze statistische gegevens dan wel combineren met andere gegevens uit uw
  administratie."
- Helemaal geen administratie: "Dan mag u alle btw over het onderhoud en
  gebruik aftrekken. Vervolgens moet u aan het einde van het jaar de afgetrokken
  btw corrigeren wegens het privégebruik. Dit doet u door 1,5% van de
  catalogusprijs van de auto (inclusief btw en bpm) aan te geven als
  verschuldigde btw." In rubriek 1d, linkerkolom "0". "De correctie van het
  privégebruik is nooit hoger dan het btw-bedrag dat u voor het gebruik en
  onderhoud in dat jaar hebt afgetrokken."
- Onder de KOR trek je geen btw af (sectie 1); dit stuk speelt dan niet.

Bron: [Btw en zakelijk gebruik van de privéauto](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/btw_en_de_auto/zakelijk_gebruik_van_de_priveauto/zakelijk_gebruik_van_de_priveauto)
(Belastingdienst), [Uw privéauto zakelijk gebruiken](https://ondernemersplein.overheid.nl/geldzaken-en-belastingen/aftrekposten-en-fiscale-regelingen/uw-priveauto-zakelijk-gebruiken/)
(Ondernemersplein, gepubliceerd door de Belastingdienst)

### Auto van de zaak: bijtelling en rittenregistratie

- "Rijdt u in een auto van uw onderneming? En gebruikt u die auto ook privé?
  Dan moet u voor het privégebruik een bedrag verrekenen met de autokosten van
  uw onderneming. Dit noemen we ook wel 'bijtelling'."
- "De verrekening is maximaal het bedrag dat u aan autokosten (inclusief
  afschrijving) hebt."
- De grens: "Alleen als u (bijvoorbeeld met een rittenregistratie) kunt
  aantonen dat u op jaarbasis niet meer dan 500 kilometer privé rijdt, hoeft u
  niets te verrekenen."
- Woon-werkverkeer: "Woon-werkverkeer valt voor de inkomstenbelasting onder
  zakelijke kilometers."
- Korter dan een jaar: "Het privégebruik op jaarbasis rekent u uit door het
  privégebruik te herrekenen. Als u bijvoorbeeld in 5 maanden tijd 100
  kilometer privé hebt gereden, dan is het privégebruik op jaarbasis: 12/5 x 100
  = 240 kilometer."
- Wat erin moet, letterlijk van de pagina "Rittenregistratie": "Met een
  rittenregistratie in uw administratie kunt u aantonen dat u op jaarbasis niet
  meer dan 500 kilometer privé hebt gereden. In de rittenregistratie moet u het
  volgende vermelden:
  - het merk van de auto
  - het type auto
  - het kenteken van de auto
  - de periode waarin u de auto hebt gebruikt
  - de ritgegevens

  U vermeldt per rit:
  - de datum
  - de begin- en eindstand van de kilometerteller
  - het vertrek- en aankomstadres. Had u een afspraak en reed u daar vanaf uw
    werkadres heen en daarna weer terug, dan hebt u 2 ritten gemaakt.
  - de route die u hebt gereden, als u niet de meest gebruikelijke route hebt
    genomen
  - of het een privérit is of een zakelijke rit
  - de privé-omrijkilometers als tijdens een rit zowel zakelijke als
    privékilometers worden gereden"
- "Als uw rittenregistratie niet voldoet aan deze eisen of als u geen
  rittenregistratie hebt bijgehouden, dan moet u de bijtelling privégebruik
  auto verrekenen met de autokosten van uw onderneming. Kunt u echter op een
  andere manier aantonen dat u op jaarbasis niet meer dan 500 kilometer privé
  hebt gereden, dan hoeft u niets te verrekenen." Ondernemersplein: "U mag zelf
  weten hoe u dit aan de Belastingdienst laat zien. Bijvoorbeeld met een
  ritregistratiesysteem of een eigen systeem."
- "Een ondernemer of resultaatgenieter kan geen 'Verklaring geen privégebruik
  auto' aanvragen."
- Keurmerk: "Gebruikt u een rittenregistratiesysteem met het Keurmerk
  RitRegistratieSystemen, dan gaan wij er vanuit dat uw rittenregistratie
  sluitend is. Wij kunnen nog wel een controle instellen en onderzoeken of een
  rit zakelijk of privé is." Huismus heeft dat keurmerk niet; zeg dan ook niet
  dat het daaraan voldoet.
- Btw bij een auto van de zaak (los van de bijtelling): "U betaalt btw over het
  werkelijke privégebruik van de auto. Dit werkelijke privégebruik kunt u
  aantonen met een sluitende kilometeradministratie." "Voor de btw geldt
  woon-werkverkeer namelijk als privégebruik." Zonder administratie: "2,7% van
  de catalogusprijs van de auto, inclusief btw en bpm" (1,5% later dan 4 jaar na
  het jaar van ingebruikname, of bij aankoop zonder btw-aftrek). Woon-werkverkeer
  voor de btw: "het heen en weer reizen van de woon- of verblijfplaats naar een
  vaste werkplaats"; reizen naar "de bouwplaats of het adres van een klant" is
  "geen woon-werkverkeer. Tenzij is afgesproken dat dit een vaste werkplaats
  is."
- Vof: "Maakt u deel uit van een samenwerkingsverband, zoals een maatschap of
  vof? En hebt u privé een auto gekocht? Dan mag de maatschap of vof de 2,7 of
  1,5%-regeling toepassen. Daarvoor gelden wel voorwaarden." Welke: zie de
  bronpagina.

Bron: [Privégebruik auto](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_auto/privegebruik_auto)
(Belastingdienst), [Rittenregistratie](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_auto/rittenregistratie)
(Belastingdienst), [Keurmerk voor rittenregistratie](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/ondernemen/administratie/keurmerk-voor-rittenregistratie)
(Belastingdienst), [Btw en privégebruik auto van de zaak](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/btw_en_de_auto/privegebruik_auto_van_de_zaak/privegebruik_auto_van_de_zaak)
(Belastingdienst), [Btw en privégebruik auto van de zaak: woon-werkverkeer](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/btw_aftrekken/btw_en_de_auto/privegebruik_auto_van_de_zaak/woon_werkverkeer)
(Belastingdienst), [Auto van de zaak](https://ondernemersplein.overheid.nl/geldzaken-en-belastingen/aftrekposten-en-fiscale-regelingen/auto-van-de-zaak/)
(Ondernemersplein, gepubliceerd door de Belastingdienst)

### Bestelauto

- "De regels voor privégebruik gelden ook voor bijna alle bestelauto's.
  Uitzondering hierop zijn bestelauto's die bijna uitsluitend geschikt zijn voor
  het vervoer van goederen. [...] In zulke gevallen verrekent u het aantal
  privékilometers maal de werkelijke kilometerprijs met de autokosten."
- Alleen zakelijk: met een 'Verklaring uitsluitend zakelijk gebruik bestelauto'
  "U hoeft bij uw winstberekening geen rekening te houden met de correctie voor
  het privégebruik van de bestelauto." en "U hoeft geen rittenregistratie bij
  te houden." Voorwaarden: je mag de bestelauto niet privé gebruiken, en je hebt
  "een meldingsplicht om veranderingen rond het zakelijk gebruik van de
  bestelauto aan ons door te geven." Indienen via Mijn Belastingdienst Zakelijk;
  "De verklaring is voor onbepaalde tijd geldig." Ondernemersplein: "Bewaar
  werkbonnen en afspraken in uw administratie. Dan kunt u makkelijker bewijzen
  dat u de bestelauto alleen zakelijk gebruikt."
- Vereenvoudigde rittenregistratie: "Bent u ondernemer of resultaatgenieter en
  rijdt u met uw bestelauto vaak veel ritten op een dag voor uw werk, dan kunt
  u het bewijs dat u niet meer dan 500 privékilometers rijdt, leveren met een
  combinatie van: een vereenvoudigde rittenregistratie [en] de zakelijke
  adressen in uw administratie". "Privégebruik tijdens werk- en lunchtijd is
  niet toegestaan."
- Wat erin moet, volgens de voorbeeldafspraak (geschreven voor werkgever en
  werknemer; de pagina "Rittenregistratie" verwijst ondernemers ernaar):
  van de bestelauto "het merk", "het type", "het kenteken"; per dag "de datum",
  "de werktijd", "de begin- en eindkilometerstand (begin en einde werktijd)",
  en "een verwijzing naar de zakelijke adressen in de (project)administratie
  [...] als de volgorde waarin de werknemer deze adressen heeft bezocht, in de
  (project)administratie ontbreekt". Bij privéritten: "de datum", "de begin- en
  eindkilometerstand van de privérit", "het vertrek- en aankomstadres". "De
  werknemer hoeft in de vereenvoudigde ritten­registratie de zakelijke ritten
  niet te vermelden". Ook daar: "Kilometers voor woon‑werkverkeer zijn
  zakelijke kilometers."
- Ondernemersplein vat het anders samen ("Hier moet in elk geval in staan: de
  zakelijke adressen van klanten (die moet u in uw administratie bewaren); het
  aantal bezoeken aan klanten op een dag; de volgorde van de bezoeken"). Volg
  bij twijfel de voorbeeldafspraak van de Belastingdienst.
- Rijinstructeurs: "Dan hoeft u per werkdag alleen de begin- en eindstand van
  de kilometerteller te vermelden."

Bron: [Privégebruik auto](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_auto/privegebruik_auto)
(Belastingdienst), [Rittenregistratie](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_auto/rittenregistratie)
(Belastingdienst), [Uitsluitend zakelijk gebruik bestelauto](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_auto/uitsluitend_zakelijk_gebruik_bestelauto/uitsluitend_zakelijk_gebruik_bestelauto)
(Belastingdienst), [Voorbeeldafspraak vereenvoudigde rittenregistratie voor bestelauto's](https://download.belastingdienst.nl/belastingdienst/docs/voorbeeldafspraak_over_vereenvoudigde%20rittenregistratie_bestelauto_lh581z4pl.pdf)
(Belastingdienst, pdf, LH 058-1Z*4PL), [Bestelauto](https://ondernemersplein.overheid.nl/geldzaken-en-belastingen/aftrekposten-en-fiscale-regelingen/bestelauto/)
(Ondernemersplein, gepubliceerd door de Belastingdienst)

### Fiets, ov, taxi en andere vervoermiddelen

- Een privéfiets of -motor valt onder het privévervoermiddel hierboven
  ("bijvoorbeeld een auto, motor of een fiets"): ook € 0,25 per zakelijke
  kilometer in 2026, € 0,23 in 2025.
- Een elektrische fiets apart: **Bron ontbreekt**. De nagekeken pagina's
  noemen hem niet.
- Fiets van de zaak: "Rijdt u privé met een fiets die tot uw
  ondernemingsvermogen behoort? Dan moet u een bedrag bij de winst tellen voor
  het privégebruik. De bijtelling is 7% van de adviesprijs van de fiets."
- Ander vervoermiddel van de zaak, "bijvoorbeeld een scooter of motor": "De
  kosten van dit vervoermiddel zijn aftrekbaar. Als u ook privé rijdt, moet u
  een bedrag verrekenen voor de privéritten. Deze verrekening is het aantal
  privékilometers maal de werkelijke kilometerprijs."
- Ov, taxi, vliegtuig: "Zakelijke reiskosten openbaar vervoer, taxi en
  vliegtuig": "100% van de werkelijk gemaakte kosten". "U moet kunnen aantonen
  dat u deze kosten werkelijk gemaakt hebt. Bewaar bijvoorbeeld uw
  treinkaartje. Reist u met een OV-chipkaart? Maak dan een uitdraai van uw
  reizen." Voor de btw: het vervoersbewijs geldt als factuur (sectie 3).
- Een kilometerbedrag voor ov of taxi: geen; het zijn werkelijke kosten, dus
  gewone uitgaven.

Bron: [Zakelijk gebruik privévervoermiddel](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/zakelijk-gebruik-privevervoermiddel)
(Belastingdienst), [Privégebruik van andere vervoermiddelen dan auto's](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_andere_vervoermiddelen/privegebruik_van_andere_vervoermiddelen_dan_autos)
(Belastingdienst), [Overzicht mogelijk aftrekbare zakelijke kosten](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/zakelijke_kosten/overzicht-mogelijk-aftrekbare-zakelijke-kosten)
(Belastingdienst)

### Bewaren

- De rittenregistratie hoort bij de administratie ("Met een rittenregistratie
  in uw administratie kunt u aantonen [...]"). Een eigen bewaartermijn of vorm
  voor een rittenregistratie: **Bron ontbreekt**. Geen nagekeken pagina voor
  ondernemers noemt er een.
- Dan gelden de algemene regels (sectie 5): "Basisgegevens: 7 jaar"; "Andere
  gegevens: 7 jaar, of korter als u hierover met ons afspraken maakt." Of een
  rittenregistratie een basisgegeven is: de lijst met basisgegevens noemt hem
  niet ("het grootboek, de debiteuren- en crediteurenadministratie, de
  voorraadadministratie, de in- en verkoopadministratie, de loonadministratie,
  gegevens die van belang zijn voor de belastingheffing van derden").
- Start: "Zolang gegevens actueel blijven, horen zij bij de administratie.
  Vervalt de actualiteitswaarde? Dan begint de bewaartermijn."
- Digitaal mag: "U bewaart de gegevens uit uw administratie in de originele
  vorm: digitaal of op papier." En "Het is niet voldoende als u uw bestanden
  uitsluitend in afgedrukte vorm bewaart." (sectie 5)
- Uit de brochure over de geautomatiseerde administratie: "Volgens de fiscale
  bewaarplicht moet u alles wat van belang is voor de bedrijfsvoering bewaren.
  En wel in de vorm waarin het deel is gaan uitmaken van uw administratie." En
  over vroegere standen: "Wij controleren achteraf. En voor ons is ook de
  vroegere stand van zaken van belang. Deze moet u dus ook bewaren."

Bron: [Hoelang moet u gegevens bewaren?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/ondernemen/administratie/hoelang-moet-u-gegevens-bewaren)
(Belastingdienst), [Rittenregistratie](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/privegebruik_auto/rittenregistratie)
(Belastingdienst), [Hoe bewaart u uw administratie?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/btw/administratie_bijhouden/administratie_bewaren/hoe_bewaart_u_uw_administratie)
(Belastingdienst), [Uw geautomatiseerde administratie en de fiscale bewaarplicht](https://download.belastingdienst.nl/belastingdienst/docs/geautomatiseerde_administratie_en_fiscale_bewaarplicht_al0401z14fd.pdf)
(Belastingdienst, pdf, juli 2026)

## 9. Investeringen en afschrijving

Voor issue #124. Nagekeken op 19 december 2026. Wat hieronder tussen
aanhalingstekens staat, is letterlijk; de rest is in eigen woorden
samengevat van dezelfde pagina's.

### Wat een bedrijfsmiddel is

- "Bedrijfsmiddelen zijn zaken die u gebruikt in uw onderneming en die u
  niet wilt verkopen." Voorbeelden op de pagina: machines, transportmiddelen,
  gereedschappen, inventaris. "Maar ook goodwill of vergunningen kunt u
  beschouwen als bedrijfsmiddelen."
- Wat bij elkaar hoort, telt samen: computer € 350, beeldscherm € 150, muis
  € 15 en toetsenbord € 25 "vormt dit samen 1 bedrijfsmiddel van € 540."
- Huismus beslist niet wat een investering is: de gebruiker markeert het zelf.

### De grens van € 450

- "Koopt u een bedrijfsmiddel voor minder dan € 450? Dan mag u het bedrag in
  1 keer aftrekken als kosten." Met en zonder recht op btw-aftrek: sectie 7,
  "Kleine kosten en bedragen".
- "Omdat bedrijfsmiddelen een aantal jaren meegaan, mag u niet alle kosten
  aftrekken in het jaar van aanschaf." Je verdeelt de kosten over de jaren
  dat je het gebruikt.

### Aanschafkosten en btw

- Aanschafkosten zijn de aanschafprijs plus aankoop-, installatiekosten en
  de kosten van het bedrijfsklaar maken. "Ontvangen kortingen en subsidies
  verminderen de aanschafprijs, ook als u de korting of subsidie achteraf
  krijgt."
- "Hebt u recht op aftrek van btw bij de aanschaf van het bedrijfsmiddel? Dan
  schrijft u voor uw winstberekening af over de aanschafkosten exclusief
  btw." "Hebt u geen recht op btw-aftrek? Dan schrijft u af over de
  aanschafkosten inclusief btw."
- "Als u de btw niet kunt verrekenen, moet u de investering nemen inclusief
  btw." Met de KOR kun je geen btw terugvragen "over uw kosten en
  investeringen" (sectie 7). Zo telt Huismus het al (harde regel 7).

### Het bedrag per jaar

- "afschrijving per jaar = (aanschafkosten - restwaarde) : vermoedelijke
  gebruiksduur." Voorbeeld op de pagina: "(€ 30.000 - € 5.000) : 10 =
  € 2.500 per jaar."
- Restwaarde: "Dat is de waarde die het bedrijfsmiddel vermoedelijk nog zal
  hebben" aan het eind van de gebruiksduur. Een standaard restwaarde:
  **Bron ontbreekt**.
- Gebruiksduur: "In principe is dat de technische levensduur van het
  bedrijfsmiddel"; een kortere economische levensduur mag. De gebruiksduur
  is in hele jaren. Een standaard gebruiksduur per soort (zoals 5 jaar):
  **Bron ontbreekt**.
- "De afschrijving is per jaar maximaal 20% van de aanschafkosten van het
  bedrijfsmiddel." "Voor goodwill geldt een percentage van maximaal 10%."
- Deel van het jaar: "Als u een bedrijfsmiddel maar een deel van het jaar
  hebt gebruikt, dan mag u alleen over dat deel afschrijven." Voorbeeld op
  de pagina: "3/12 x € 2.500 = € 625." De pagina rekent in maanden; rekenen
  in dagen: **Bron ontbreekt**.
- "De afschrijving op bedrijfspanden wijkt af van de afschrijving op andere
  bedrijfsmiddelen." Hoe: niet nagekeken, **Bron ontbreekt**. Grond: **Bron
  ontbreekt**.
- Degressief of willekeurig afschrijven: **Bron ontbreekt**.

### Verkopen

- Verkoop je een bedrijfsmiddel voor een ander bedrag dan de boekwaarde,
  dan "geeft u het verschil tussen de verkoopprijs en de boekwaarde op als
  winst of verlies."
- Buiten gebruik (kapot, gestolen) zonder verkoop: **Bron ontbreekt**.

### Kleinschaligheidsinvesteringsaftrek (KIA) 2026

Alleen ter naslag; Huismus rekent de KIA niet uit (issue #124, "Later").

- Je komt ervoor in aanmerking als je "een bedrag tussen € 2.901 en
  € 398.236 investeren in bedrijfsmiddelen voor uw onderneming."
- Tabel 2026: tot en met € 2.900: 0%; € 2.901 t/m € 71.683: 28% van het
  investeringsbedrag; € 71.684 t/m € 132.746: € 20.072; € 132.747 t/m
  € 398.236: € 20.072 verminderd met 7,56% van het deel boven € 132.746;
  meer dan € 398.236: 0%.
- Bedrijfsmiddelen onder € 450 tellen niet mee voor de KIA (pagina
  "Investeren in bedrijfsmiddelen").
- "Soms moet u investeringsaftrek terugbetalen, via de
  desinvesteringsbijtelling." De berekening: **Bron ontbreekt** (niet
  nagekeken).

Bron: [Hoe berekent u het bedrag van de afschrijving?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/afschrijving/hoe_berekent_u_het_bedrag_van_de_afschrijving)
(Belastingdienst), [Wat is afschrijven?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/afschrijving/wat_is_afschrijven)
(Belastingdienst), [Investeren in bedrijfsmiddelen](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/investeren_in_bedrijfsmiddelen)
(Belastingdienst), [Kleinschaligheidsinvesteringsaftrek 2026](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/veranderingen-inkomstenbelasting-2026/investeringsaftrek-2026/kleinschaligheidsinvesteringsaftrek-2026)
(Belastingdienst), [Investeringsaftrek en desinvesteringsbijtelling](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/investeringsaftrek_en_desinvesteringsbijtelling/investeringsaftrek_en_desinvesteringsbijtelling)
(Belastingdienst)
