# Productrichting: van GenUI naar lokale werkapplicaties

Strategisch voorstel, onderzocht op 20 oktober 2026. Productideeën, prijsvoorstellen en kwaliteitsdoelen hieronder zijn hypotheses. Ze zijn niet geïmplementeerd of door betalende klanten gevalideerd. De huidige v2 is een beperkte runtime met acht patronen, typed databindings en vijf experimentele selectieroutes; de 40 ontwikkelvragen bewijzen geen productiegeschiktheid of SOTA.

## 1. De aanbevolen productbelofte

**Maak van je bestaande bestanden, formulieren en systemen een werkende app die je zelf kunt aanpassen en lokaal kunt gebruiken.**

Een gebruiker levert bijvoorbeeld een foto van een werkbon, een klantenbestand en een voorbeeld van de gewenste indeling. Het resultaat omvat formulieren, een werkvoorraad, rollen, bewaaracties, bijlagen en een controleerbare statusovergang. Visuele generatie is de ingang; dagelijks bruikbaar werk is het betaalde resultaat.

De eerste onderscheidende hypothese is de combinatie van lokale uitvoering, snelle gecontroleerde wijzigingen en een betrouwbare koppeling tussen gebruikersbedoeling, data en acties. Dat moet in pilots meetbaar beter blijken dan bestaande alternatieven. Elke losse eigenschap bestaat al in andere producten.

Concurrentiebronnen:

- [Lovable](https://docs.lovable.dev/introduction/welcome) biedt al natuurlijke-taalontwikkeling van volledige webapps, inclusief backend, database, authenticatie en integraties. [Beeld- en paginareferenties](https://docs.lovable.dev/integrations/build-with-url) zijn eveneens beschikbaar.
- [OpenUI](https://github.com/thesysdev/openui) en [json-render](https://json-render.dev/) leveren al de basis van generatieve interfaces met een geregistreerde componentbibliotheek. Een shadcn-renderer met embeddings is daarom een vertrekpunt.
- OpenUI biedt bovendien [gatewayvalidatie, correcties en fallbacks](https://www.openui.com/cloud/gateway). Lovable heeft [browsertests](https://docs.lovable.dev/features/browser-testing). Alleen “wij testen gegenereerde UI” is dus ook geen exclusief verkoopargument.
- [Budibase](https://budibase.com/pricing/) combineert apps, automations en agents met zowel cloud- als self-hosted aanbod. Lokale hosting op zichzelf vormt geen duurzaam concurrentievoordeel.

## 2. Eén kern, drie verpakkingen

| Verpakking | Gebruiker | Waarde | Volgorde |
|---|---|---|---|
| Canvas in LocalLM Hub | Bestaande Hub-gebruiker | Eigen bestanden en tools omzetten in bruikbare werkruimtes | Eerst |
| Zelfstandige Studio | Klein team of implementatiepartner | Zelf werkapps maken, delen, beheren en aanpassen | Na herhaald pilotgebruik |
| Runtime/SDK voor embedding | Softwareleverancier | Dezelfde capabilities binnen een eigen product aanbieden | Eerst intern afscheiden; later commercieel uitbouwen |

De runtime krijgt geen afhankelijkheid van Hub-navigatie, chatgeschiedenis of abonnementslogica. Hub en Studio worden hosts van dezelfde appbundels. Eén connectorimplementatie, één evaluator en één verzameling geteste componenten moeten beide producten bedienen.

Begin met één commerciële doelgroep. Mijn eerste hypothese: onderhouds-, installatie- of facilitaire teams die werkbonnen, Excel en bestaande systemen combineren. Hun taken hebben herkenbare inputs, concrete eindtoestanden en terugkerend gebruik. Controleer dit met echte gesprekken en betaald gebruik; de technische aantrekkelijkheid van dit voorbeeld bewijst de vraag niet.

## 3. De sterkste gebruikerservaringen

### A. Een screenshot plus eigen data wordt een werkende app

Laat de gebruiker drie bedoelingen kiezen: de indeling volgen, het werkproces overnemen, of een eenvoudiger alternatief bouwen. Een referentiescreenshot hoeft niet alle drie tegelijk te betekenen.

Pipeline: OCR en elementdetectie → visuele hiërarchie → kandidaatcomponenten → koppeling aan echte velden → responsive layout → render → gecontroleerde herstelronde. Wanneer een gebruiker tevens een DOM-, toegankelijkheids- of designexport kan aanleveren, krijgt die structurele bron voorrang op visuele gokjes.

Een screenshot toont geen volledige bedrijfslogica, verborgen toestand, autorisaties of foutafhandeling. Laat die onderdelen expliciet aanvullen, met gerichte vragen in de UI. Knoppen krijgen een geregistreerde actie of een duidelijke ongebonden toestand; geen verzonnen werking.

[OmniParser](https://github.com/microsoft/OmniParser) is een concrete kandidaat voor schermparse-experimenten. Het project onderscheidt licenties per detector-/captionvariant. Leg bij commerciële selectie de exacte gewichten en hun licentie vast. Een schermparser is geen complete appgenerator.

### B. Papier en spreadsheets worden een beheerd werkproces

Voorbeeld: foto van een inspectieformulier + lijst met locaties → mobiele inspectie-app met verplichte velden, foto's, openstaande inspecties en een export. De gebruiker controleert de herkende velden en één uitgewerkt voorbeeld voordat de workflow wordt gedeeld.

Een spreadsheet bevat veel impliciete regels: formules, vrije tekst, uitzonderingen en dubbele identifiers. De builder moet die zichtbaar maken. “Klant” krijgt bijvoorbeeld een relatie naar een klantrecord; een ongecontroleerd tekstveld kan bewust gekozen blijven.

### C. Een handeling voordoen wordt een herbruikbaar hulpmiddel

Een vrijwillig opgenomen workflow toont welke gegevens worden opgezocht, welke keuze wordt gemaakt en welk effect wordt verwacht. Daaruit stelt het systeem een handmatige werkapp of gedeeltelijke automatisering voor.

Eén opname levert een hypothese. Vergelijk meerdere voorbeelden en voeg variatie toe: ontbrekende gegevens, uitzonderingen, een andere gebruiker en een onderbroken verbinding. Bewaar het verwachte eindresultaat ook als regressietest. API-integraties blijven waar beschikbaar de voorkeur houden voor uitvoering; opname hoeft geen permanente pixelautomatisering te worden.

### D. Tools en apparaten krijgen automatisch een passende bediening

Een geregistreerde capability met typed invoer, uitvoer en een effectcontract kan een bruikbaar formulier, resultaatweergave en historie opleveren. Dit past direct bij ACRE's capabilities en Run-/Goal-model.

De toolbeschrijving is invoer, geen bewijs dat een actie veilig is. Gebruik gecontroleerde adapters, rechten aan serverzijde, limieten, idempotency en verificatie van het werkelijke effect. Een uitgeschakelde knop vormt geen autorisatiegrens.

### E. Een taak krijgt tijdens het werk de juiste interface

Een vertraagde levering kan een tijdelijke werkruimte opleveren met betrokken opdrachten, gevolgen, alternatieven en een besluitknop. Na de beslissing blijft een auditbaar resultaat over. De gebruiker kan een bruikbare werkruimte vastzetten als blijvende app.

Dit verbindt een doel dat ACRE over tijd bewaakt met de presentatie die op dat moment nodig is. Gebruik stabiele navigatie, expliciete context en terughoudende meldingen; automatisch verschuivende interfaces kunnen de gebruiker juist hinderen.

### F. Dezelfde app past zich aan de gebruiker aan

Een monteur krijgt een mobiele invulweergave, een planner een werkvoorraad en een leidinggevende een overzicht. Alle weergaven verwijzen naar dezelfde data- en actieregels. Ook spraak, grotere bediening en een eenvoudiger taalniveau kunnen alternatieve presentaties zijn.

Aanpassing begint met gekozen rollen en voorkeuren. Experimenteel leren uit gedrag komt later; klikken alleen zijn geen betrouwbare maat voor taakwaarde.

### G. Een werkapp kan als pakket worden doorgegeven

Deel een app met datatypes, layout, actiecontracten, vereiste connectorversies, rechten, migraties en tests. Geheime sleutels en echte klantgegevens reizen niet mee. De ontvanger verbindt eigen bronnen en kiest een expliciete datamapping.

Dit maakt een partnerkanaal en later een bibliotheek van domeinpakketten mogelijk. Gebruik eerst een kleine gecureerde collectie om de onderhoudslast te begrijpen. Een grote marktplaats vraagt kwaliteitscontrole, updates, ondersteuning en verdeling van aansprakelijkheid die nog niet is uitgewerkt.

## 4. Architectuur die deze ervaringen ondersteunt

De interne tussenrepresentatie moet een app beschrijven. Minimaal:

- **Datamodel:** entiteiten, relaties, eenheden, constraints, herkomst en queryplannen.
- **Gedragsmodel:** toestanden, gebeurtenissen, acties, autorisatie, pre-/postcondities en herstel.
- **Presentatiemodel:** componentinstanties, bindings, layouts, responsive varianten en toegankelijkheid.
- **Appmanifest:** versies, connectorvereisten, assets, migraties en ondersteunende tests.

Bewaar de gebruikersdata apart van de UI-boom. Een layoutwijziging mag geen formulierwaarden wissen. Een andere presentatie krijgt geen extra bevoegdheden. Connectorgeheimen blijven in de uitvoeringslaag. Rechten worden bij iedere data-/actieaanvraag gecontroleerd.

```mermaid
flowchart TD
  A[Tekst, beeld, bestand of demonstratie] --> B[Interpretatie en gerichte vragen]
  B --> C[Typed appmodel: data, gedrag, presentatie]
  C --> D[Validatie en capabilitybinding]
  D --> E[Render, uitvoertests en beperkte reparatie]
  E --> F[Gepubliceerde appversie]
  F --> G[Hub, Studio of ingebedde runtime]
  G --> H[ACRE: uitvoeren en effect controleren]
  H --> I[Toestand en minimale UI-update]
  I --> G
```

Maak daarbij onderscheid tussen het bouwen van een app en het gebruiken ervan. Beeldinterpretatie en een nieuwe workflow mogen een zwaarder model gebruiken. Gewone interacties, query-executie en bestaande appschermen werken deterministisch. Een semantische wijziging kan een kleine encoder en een getypeerde patch gebruiken. Hierdoor hangt dagelijkse bediening niet af van iedere keer opnieuw gegenereerde code.

Een SDK krijgt een renderer-/hostinterface en adapters voor uitwisselingsformaten. [A2UI v0.9](https://developers.googleblog.com/en/a2ui-v0-9-generative-ui/) is relevant voor declaratieve interfaces en datasynchronisatie; [MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview) voor interactieve apps binnen ondersteunende hosts. Ondersteun eerst één goed geteste adapter. Een protocoladapter betekent niet automatisch dat alle custom acties en widgets overal werken.

## 5. AI en algoritmes met werkelijk onderscheidend potentieel

### Eerst een sterke compiler en gecontroleerde zoekruimte

Een model stelt meerdere kandidaatplannen voor. De compiler verwijdert typefouten, ongeldige velden, ontbrekende bindings en ontoegestane acties. Een ranker vergelijkt de geldige alternatieven op volledigheid, taakgeschiktheid, visuele kwaliteit en uitvoeringskosten.

Begin met retrieval over geteste patronen en een beperkte zoekbreedte. Constraint solving, bijvoorbeeld CP-SAT, kan later nuttig zijn voor layout- en combinatievoorwaarden. De solver kan alleen opgegeven constraints garanderen; een verkeerd begrepen gebruikerswens blijft mogelijk.

### Eén kleine encoder met taakgerichte heads

Een passende volgende onderzoeksarchitectuur gebruikt vraag, vorige appcontext, beschikbare datavelden en capabilityopties als invoer. Heads voorspellen bijvoorbeeld:

- componenten of patronen die nodig zijn;
- create/add/update/remove;
- pointer naar de bedoelde instantie;
- pointer naar een bestaande datakolom of actie;
- aggregatie, tijdkorrel en spanlabels;
- onzekerheid of de noodzaak van een specifieke vervolgvraag.

Vergelijk frozen Gemma-features met kleine heads tegen de bestaande retrieval en echte MediaPipe Decision Maker. [MediaPipe ondersteunt begrensde keuzes zonder tekstdecoding](https://developers.google.cn/edge/mediapipe/solutions/decision/decision_maker/index); dat is een bruikbare referentie, geen garantie op goede domeinkalibratie.

### Een set-/graphdecoder als latere proef

Voorspel meerdere instanceslots en relaties in één run. Een slot kiest een componenttype en bindings via pointers naar de geregistreerde catalogus en schema's. Matching tijdens training kan equivalente instancevolgordes behandelen; de runtime bewaart bestaande IDs via expliciete patchdoelen en deterministische matching.

Dit kan interessanter zijn dan een eigen autoregressieve UI-taal leren, maar moet eerst kleine supervised baselines verslaan op complete taken. Langdurige state, meerdere gelijke componenten en verwijzingen vormen belangrijke foutcategorieën.

### Een multimodale ingang met een controleerbare uitgang

Train screenshot-/schetsinterpretatie op eigen geteste layouts die je onder verschillende breakpoints, thema's en taalvarianten rendert. De goldbron is dan bekend: tree, veldbinding en gedrag. Gebruik beelduitvoer om kandidaatplannen te rangschikken en fouten te lokaliseren.

Synthetisch renderen levert schaalbare voorbeelden, maar kan visuele domeinverschuiving verbergen. Houd echte onbekende referenties en volledige workflowtaken apart. Een grote beeld-embedding alleen is onvoldoende om individuele velden, componentgrenzen en acties betrouwbaar vast te leggen. De huidige Gemma-route is bewust text-only en kan dit niet zonder een aparte visuele stap.

### Leer uit gecontroleerde correcties

Met toestemming bewaarde records bevatten de oorspronkelijke vraag, beschikbare schema's, vorige spec, gekozen plan, menselijke correctie, minimale patch en onafhankelijk gecontroleerd resultaat. Onenigheid tussen modellen helpt annotatie prioriteren; neem ook willekeurige gevallen op.

Personalisatie begint met lokale voorkeuren en ranking van geldige alternatieven. Vermijd een stilzwijgende centrale verzameling van bedrijfsdata. Gebruik afzonderlijke training-, development-, calibration- en testsets, gesplitst op klant en workflowfamilie.

## 6. Hoe dit SOTA aantoonbaar kan worden

Definieer een concrete categorie, bijvoorbeeld: private, lokaal uitvoerbare werkapps uit documenten en schema's. Meet daar de verhouding tussen kwaliteit, menselijke reparatie, latency en kosten. Een groter model of een nieuwe architectuurnaam bewijst geen verbetering.

| Onderdeel | Bewijs |
|---|---|
| Begrijpen | Dekking van alle eisen; juiste interpretatie van negatie, scope en targets |
| Data | Exacte waarde, veld, eenheid, aggregatie en herkomst |
| Gedrag | Onafhankelijke test van de gewenste toestand na een actie |
| Wijzigen | Minimale juiste patch met behoud van overige toestand |
| Beeld | Visuele kwaliteit, structuur, responsive gedrag en menselijke voorkeur |
| Onzekerheid | Foutieve acceptatie, verduidelijking, risk–coverage |
| Product | Tijd tot eerste geslaagde taak, weekretentie, reparatietijd en supportkosten |
| Edge | CPU/GPU-profielen, koud/warm, RAM/VRAM, energie en cloudafhankelijkheid |

Gebruik dezelfde taken, bronnen en toegestane acties voor de vergelijking. Rapporteer ook taken die de beperkte catalogus niet kan uitdrukken. Vergelijk een generatieve referencearm met de gecontroleerde runtime; benoem het verschil in expressiviteit.

[DesignBench](https://arxiv.org/abs/2506.06251) behandelt generatie, wijziging en reparatie in meerdere frontendframeworks. [1D-Bench](https://arxiv.org/abs/2602.18548) onderzoekt iteratieve componentwijzigingen met uitvoerfeedback. Dat zijn geschikte externe vergelijkingsbronnen voor delen van de beeld-/editroute. Zij vervangen geen eigen tests van echte data, autorisatie en bedrijfsacties. De 1D-Bench-paper rapporteert ook beperkte en instabiele winst in zijn pilot met repairtraining/RL; er is geen reden om RL als automatische volgende stap te behandelen.

Leg latencydoelen per pad vast. Een eerste screenshotinterpretatie heeft een ander budget dan een filterklik. Gebruik de huidige warme componentselectiemetingen niet als belofte voor complete apps of CPU-only eindgebruikers. Productclaims volgen pas na herhaalde metingen op de beoogde apparaten.

## 7. Volwassenheid die de huidige demo nog nodig heeft

De eerste productversie vraagt persistente apps en data, gebruikers-/teambeheer, authenticatie, server-side rechten, versiebeheer, migraties, secretbeheer, connectorgezondheid, idempotente acties, herstel na fouten, backups en export. Offline schrijven vraagt bovendien een outbox, synchronisatieregels en zichtbare conflictafhandeling. Het is een apart ontwikkelproject, geen vinkje bij “lokaal”.

De beginner ziet gekozen taak, databron, voorbeeldresultaat, wat een actie gaat veranderen en hoe terug te gaan. Modelnamen, thresholds en ruwe JSON blijven in een expertweergave. Chat helpt de gebruiker bouwen; de app blijft rechtstreeks bedienbaar.

Maak een ontwikkelaarsuitweg voor ontbrekende componenten en connectors, met review, versiebeheer en tests. Die uitbreiding wordt vervolgens onderdeel van het gecontroleerde register. Een runtime die willekeurige gegenereerde code toelaat krijgt een veel grotere beveiligings- en onderhoudsopgave.

## 8. Vermarkten en prijsproeven

Een eerste campagne kan een herkenbare overgang laten zien: **van bestaande werkbon en klantenlijst naar een gedeelde werkapp**. De demo toont daarna een wijziging, een echte bewaaractie, de broncontrole en het heropenen van dezelfde gegevens. Dat geeft meer bewijs van dagelijks nut dan een verzameling losse mooie screenshots.

Eerste acquisitiekanaal: vijf tot tien teams of implementatiepartners die al processen met Excel, lokale software en formulieren verbinden. Laat elk één terugkerende workflow gebruiken. Kies voor betaalde begeleiding waar mogelijk; een compliment over een demo is een zwakker signaal dan herhaald gebruik en betaling.

**Prijsvoorstellen om te testen, geen gemeten betalingsbereidheid:**

| Aanbod | Prijshypothese | Wat de prijs moet dragen |
|---|---|---|
| Hub-integratie | Beperkte builder inbegrepen | Distributie en activatie |
| Teamwerkruimte | €99–299 per maand per team | Beheer, gedeelde apps, updates en beperkte ondersteuning |
| Begeleide eerste workflow | €750–2.500 eenmalig | Inrichting, connectorwerk en gebruikerstests |
| OEM / on-premise | Offerte na scope en supportafspraak | Implementatie, jaarlijkse updates, operationele eisen |

Controleer per pilot onboardinguren, support per app, infra-/modelkosten, updates en brutobijdrage. Een lokaal model verlaagt sommige inferencekosten; connectoronderhoud en menselijke ondersteuning kunnen de economische grens vormen. Neem onbeperkte maatwerkintegraties niet stilzwijgend op in een goedkoop abonnement.

Voor distributie kan een open renderer en openbaar appcontract helpen. Betaalde waarde kan liggen in beheerde samenwerking, geteste connectorpakketten, beheer, model-/evaltooling en OEM-ondersteuning. Leg de grens zo dat export en lokale uitvoering geloofwaardig blijven. Een verplichte permanente cloudcheck past slecht bij een offlinebelofte.

## 9. Gefaseerd uitvoeren met beslismomenten

| Fase | Op te leveren bewijs | Beslismoment |
|---|---|---|
| Eerst klant- en workflowvalidatie | Vijf partners, hun echte inputs, succescriteria en huidig werkproces | Is er terugkerend nut en betalingsbereidheid? |
| Daarna één volledige Hub-workflow | Import, typed model, bewaaractie, heropenen, wijzigen en herstellen | Kan een niet-technische gebruiker de taak zelfstandig afmaken? |
| Dan multimodale invoer | Papieren formulier en visuele referentie naar dezelfde runtime | Bespaart dit netto tijd inclusief correcties? |
| Dan standalone verpakking | Installatie, teambeheer, backups, export en dezelfde appbundels | Werkt het zonder ondersteuning van de maker? |
| Dan modeltraining en SDK-uitbouw | Held-out winst boven de vastgezette baseline; externe integratie | Verbetert kwaliteit/kosten voldoende om extra complexiteit te dragen? |

Een zinvol eerste bewijsstuk is één app die uit een echte werkbon wordt opgebouwd, met klantdata werkt, een actie correct bewaart, een gerichte wijziging doorstaat en later opnieuw gebruikt wordt. Daarna kan dezelfde bundel buiten Hub draaien. De grotere visie van adaptieve werkruimtes, overdraagbare domeinpakketten en automatisch bediende capabilities groeit vanuit dat bewijs.
