# GenUI: live audit en voorstel voor inhoudelijk betrouwbare generatie

Datum: 20 oktober 2026. Doel: aantonen of de interface de gevraagde componenten **en de gevraagde inhoud** produceert, met bijzondere aandacht voor de groeiende catalogus en vaste demodata.

## Advies

Maak eerst de grens tussen componentselectie, inhoudsextractie en demodata expliciet. De huidige keten kan een passend component tonen met inhoud die niet uit de opdracht komt. Een goede renderer of extra componenten lossen dat niet op. Behoud de bestaande getypeerde diagrammodellen en deterministische Mermaid-compiler; verbeter de stappen ervoor en de verificatie erna.

De belangrijkste regressie is bevestigd: bij wijziging van **bezorgd** naar **vermist** blijven de diagramnodes en edges gelijk. Alleen de titel verandert. Bovendien verschijnen ongevraagde componenten. De validatie accepteert dit omdat zij structuur controleert, terwijl de betekenis van de opdracht niet wordt afgedwongen.

Een tweede harde oorzaak is catalogusdrift: de live registry bevat 106 componenten, maar het lokale embeddingbestand indexeert slechts 60 daarvan, plus 5 externe schema's. **46 geregistreerde componenten ontbreken in de index.** Nieuwe renderers zijn daardoor niet vanzelf bereikbaar via semantische retrieval.

## Meetresultaten

| Controle | Aantal | Bedoelde componenten aanwezig | Exacte componentset | Alle getoetste voorwaarden goed |
|---|---:|---:|---:|---:|
| Nieuwe acceptatieprompts | 30 | 30 | 6 | 3 |
| Eigen voorbeeldprompt per cataloguscomponent | 106 | 65 | 49 | Alleen selectie getoetst |
| Bestaande scenariogalerij | 34 | 34 | 27 | Alleen selectie getoetst |
| Vervolgopdrachten op dezelfde beginscene | 2 | 2 | 2 | 0 |

Totaal: **172 live API-scenario's**. Van de 29 acceptatieprompts met een inhoudscontrole halen er 6 de opgegeven inhoudschecks; 1 prompt controleert alleen expliciete meervoudige componentselectie. De volledige acceptatie slaagt voor de KPI-waarde, twee timers met de juiste duurwaarden en een expliciete grafiek-plus-takenlijst. Dit is een gerichte foutzoekset en geen schatting van algemene nauwkeurigheid.

De Engelse rename wijzigt het label correct en bewaart de overige zichtbare props. Beide patchresponses verliezen echter bestaande semantische verwijzingen en herkomstmetadata. Daardoor halen ook deze patches niet alle controles.

De 16 bestaande tests voor het diagrammodel, de validator en de compiler slagen: [JUnit-resultaat](../results/genui_audit/2026-10-20/compiler-tests.xml). Een bredere pytest-run en een aanvullende integratierun zijn wegens de lange looptijd gestopt; daarvoor is geen volledig testresultaat beschikbaar. De afgeronde live audit staat daar los van. Er is geen volledige groene regressiesuite geclaimd.

De definitieve herhaling was warm: mediane API-wachttijd 11,5 ms, maximum 185 ms. Een eerdere uitgebreide run had een maximum van circa 42 seconden en browsergeneratie liet ook wachttijden van meerdere seconden zien. Tijdens het onderzoek waren lokale tests en de autoreload-server actief. Dit zijn observaties, geen gecontroleerde prestatiebenchmark; de warme uitkomst mag niet als algemene latency worden gepresenteerd.

Voor de catalogus betekent exact het bedoelde component-ID uit de registry. Sommige voorbeeldprompts zijn ambigu of beschrijven een generiek alternatief, bijvoorbeeld een workflowdiagram bij `diagram_viewer`; dit vraagt ook onderhoud van de voorbeelden. Ontbrekende indexdekking is onafhankelijk hiervan rechtstreeks vastgesteld in [catalog_coverage.json](../results/genui_audit/2026-10-20/catalog_coverage.json).

## Uitgevoerde controle en bewijs

De replay is uitgevoerd tegen `http://127.0.0.1:8000`, via de daadwerkelijke `/api/genui/generate`- en `/patch`-routes. Alle prompts, verwachtingen en volledige antwoorden staan in:

- [Verwacht versus werkelijk: volledige matrix](../results/genui_audit/2026-10-20/matrix.md).
- [Machineleesbare resultaten](../results/genui_audit/2026-10-20/summary.json).
- [Volledige API-antwoorden per prompt](../results/genui_audit/2026-10-20/evidence.json).
- [Herhaalbare runner](../scripts/audit_genui_live.py).

Er zijn drie verschillende meetlatten. De acceptatieprompts toetsen precieze componentselectie en, waar gespecificeerd, expliciete labels of waarden. De bestaande scenariogalerij wordt op componentselectie gecontroleerd. Daarnaast krijgt ieder cataloguscomponent zijn eerste eigen voorbeeldprompt. Voor galerij en catalogus worden zowel het voorkomen van de bedoelde componenten als de afwezigheid van extra componenten apart geteld. Die voorbeelden bewijzen geen vrije taalbegrip of correcte databinding.

Bij patches is de verwachting dat de bestaande componentset en instance-ID's behouden blijven. De foutieve extras uit de beginscene worden daarom niet opnieuw als patchfout aangerekend. De Nederlandse en Engelse vervangingsopdracht worden elk op een verse kopie van dezelfde beginscene uitgevoerd.

In de browser zijn daarnaast het orderdiagram, DSL-weergave, een Engelse rename, de grafiek met eigen waarden en het afvinken van een eigen taak gecontroleerd. Browserbewijs:

- [Order met vermist, maar Delivered in de output](../results/genui_audit/2026-10-20/state-lost-browser.jpg).
- [Alle statussen zichtbaar na uitzoomen](../results/genui_audit/2026-10-20/state-lost-compact-browser.jpg).
- [Noord/Zuid/West gevraagd, standaard cloudkosten getoond](../results/genui_audit/2026-10-20/bar-custom-browser.jpg).
- [Eigen taak afgevinkt; andere taken behouden hun status](../results/genui_audit/2026-10-20/tasks-toggle-browser.jpg).

De audit verandert geen applicatiebroncode. Er waren al lokale wijzigingen aan componenten en styling aanwezig. Dit is een functionele momentopname van de draaiende server, geen benchmark van een schoon, vastgezet release-artifact.

## Representatieve uitkomsten

| Prompt / scenario | Verwacht | Werkelijk |
|---|---|---|
| Toestandsdiagram: geplaatst → betaald → verzonden → bezorgd | Eén diagram, de vier genoemde statussen | Sprintindicator, voorraadkaart, notificaties en diagram; statussen `Placed, Processing, Dispatched, Delivered` |
| Dezelfde opdracht met vermist | Laatste status vermist | Nog steeds Delivered; identieke nodes/edges |
| `State diagram: placed, paid, shipped, lost` | Vier statussen | De eerste status verdwijnt; `Paid, Shipped, Lost` |
| `State diagram: placed -> paid -> shipped -> lost` | De opgegeven keten | Standaard orderketen |
| `State diagram: open, closed` | Twee statussen | Standaard orderketen |
| Sequence tussen Webshop, Payment Gateway en Warehouse | Drie genoemde deelnemers | Client, Auth Server, Database |
| ER voor Library, Book, Borrower | Eigen entiteiten en relaties | Customer, Order, Product |
| Staafdiagram Noord 10, Zuid 20, West 30 | Eén grafiek met deze waarden | Vier componenten; staafdiagram gebruikt Compute/Storage/Database/Networking/AI Inference |
| Tabel Ada 7, Bob 9 | Twee rijen met naam en score | SaaS-klantentabel met Acme Global enzovoort |
| Takenlijst bel klant, stuur factuur, controleer voorraad | Eén lijst met eigen taken | Eigen taken kloppen; ook een factuur en voorraadkaart |
| KPI omzet 12345 euro | Eigen KPI-bedrag | Bedrag klopt, maar `+8.2%` en trend komen uit defaults |
| `Vervang bezorgd door vermist` | Gevraagde wijziging of duidelijke uitleg dat de bronstatus ontbreekt | Geen inhoudelijke wijziging, wel geldige respons |
| `Rename Delivered to Lost` | Alleen het bedoelde label aanpassen | Label verandert; overige componenten en instance-ID's blijven behouden |

De takenlijstactie werkt: `Bel klant` wordt afgevinkt zonder dat de andere twee taken worden afgevinkt. Dit positieve resultaat maakt duidelijk dat de problemen sterk per gegevensvorm verschillen.

## Oorzaken in de code

### 0. De retrievalindex groeit niet mee met de registry

`catalog_embeddings.npz` heeft 65 rijen: 60 registrycomponenten en 5 externe schema's. Onder de 46 ontbrekende registrycomponenten zitten alle 6 diagramcomponenten, maar ook stopwatch, pomodoro, radar, treemap, pivot table en vele andere uitbreidingen. De diagramcode kan een deel daarvan via aparte promptregels alsnog toevoegen. Dat verklaart waarom een diagram soms wel verschijnt, maar bijvoorbeeld de eigen voorbeeldprompt `State machine for order status` als `info_card` eindigt.

De runner legt de indexdekking en SHA-256-hashes van relevante lokale bestanden vast. Het betreft een lokale artifactvergelijking met de live registry; de server kan een bestand eerder hebben geladen. De waargenomen routingfouten zijn afzonderlijk via de live API vastgelegd.

Voeg een verplichte build/startup-gate toe: alle routeerbare component-ID's en hun schemasignaturen moeten overeenkomen met een versiegebonden indexmanifest. Bereken indexinhoud uit de registry, valideer de dekking en publiceer registry plus index atomair. Alleen embeddings opnieuw maken is onvoldoende: scope en databinding moeten ook worden hersteld.

### 1. Datadelen van een opdracht worden losse UI-intents

`semantic_retriever.py::segment_clauses()` splitst op komma's en voegwoorden. `pipeline_v6.py` haalt per fragment één beste component op met een vaste drempel `0.69` en voegt de gevonden intents samen. Daardoor kunnen `betaald`, `verzonden`, `stuur factuur` of losse deelnemersnamen nieuwe componentverzoeken worden, terwijl zij inhoud van één verzoek zijn. Het diagram wordt vervolgens aanvullend geselecteerd door `universal_grounder.py::_select_components()`; eerdere selecties blijven bestaan.

Er is daarnaast een ruwe substringtest op `diagram`. Daardoor kan ook `cirkeldiagram` een `diagram_viewer` toevoegen naast een `donut_chart`. Alleen een hogere retrievaldrempel zal deze structurele ambiguïteit niet oplossen.

### 2. De state-parser verliest informatie en heeft een stille fallback

`diagram_grounding.py::_ground_state_from_query()`:

- begint met `Placed, Processing, Dispatched, Delivered`;
- splitst niet op `en`/`and` of pijlen;
- verwijdert een heel tekstdeel als het een instructiewoord zoals `diagram` bevat, waardoor de eerste echte status mee kan verdwijnen;
- accepteert pas vanaf drie kandidaatstatussen eigen data;
- begrenst de selectie met `candidate_states[:5]`;
- maakt altijd een lineaire keten met verzonnen `transition_1`-labels.

Bij het Nederlandse voorbeeld blijven te weinig kandidaten over en wordt het standaarddiagram gebruikt. De fallback is dus geen Mermaid-probleem en ook geen browsercacheprobleem.

### 3. Andere diagramtypen vullen ook templates in

De sequence-parser vangt bij `between ...` geen volledige kommagescheiden deelnemerslijst en splitst vervolgens op voegwoorden zonder woordgrenzen. Dat kan zelfs een naam of werkwoord middenin opsplitsen. Berichten zijn vaste Request/Response-teksten. De ER-parser kiest grotendeels uit vaste entiteitensets en vaste attributen/relaties. De compiler vertaalt dat model vervolgens correct; een correcte compilatie corrigeert een onjuist bronmodel niet.

### 4. Defaults zijn inhoud in plaats van expliciete demo's

`universal_grounder.py::ground()` begint reguliere componentprops met `schema.default_props`. Voor taken, geldbedragen en enkele andere velden bestaat specifieke binding vanuit semantische nodes. Voor de geteste grafiekreeksen, tabelrijen en kanbankolommen ontbreekt een gelijkwaardige extractie/binding. Niet overschreven defaults blijven zichtbaar.

Ook gedeeltelijk correcte binding kan misleiden: de eigen KPI-waarde wordt gecombineerd met een standaard groeipercentage. Dat percentage is een inhoudelijke bewering en hoort zonder bron leeg te zijn.

### 5. Geldigheid en herkomst meten de verkeerde laag

Diagramgrounding retourneert `validation_errors=[]` en `clarification_required=False`. Herkomst zoals `canonical_diagram_model` of `deterministic_mermaid_compiler` beschrijft verwerking, maar bewijst niet dat een label uit de prompt komt. `GroundedSceneResult.to_dict()` exporteert bovendien niet alle onzekerheidsvelden uit `GroundingResult`.

De bestaande Nederlandse state-test controleert alleen de aanwezigheid van `state_diagram` en `stateDiagram-v2`. Zij controleert geen statussen en sluit extra componenten niet uit. Daarmee kan precies de geobserveerde fout de test doorstaan.

### 6. Vervolgopdrachten hebben geen uniforme betekenis en status

De diagrampatcher begrijpt een specifieke rename-syntaxis, maar geen algemene Nederlandse `vervang X door Y`. De succesvolle diagrampatch retourneert het eerdere `canonical_graph`, terwijl het diagrammodel wel verandert. De twee representaties kunnen dus uiteenlopen. Een niet herkende patch kan vervolgens opnieuw gronden zonder expliciet `no_change` of `target_not_found` te melden.

Verder zet `compile_state()` de `direction` uit het model niet om in een Mermaid-richtingsinstructie. Dit is uit broninspectie vastgesteld; een horizontale state-render is geen onderdeel van de huidige live matrix.

Bij API-reconstructie van een scene in `/patch` worden `semantic_entity_ref` en de bestaande field provenance niet behouden. De audit splitst daarom zichtbare props, ID-behoud en metadata-behoud uit. De Engelse rename slaagt op de eerste twee, maar faalt op metadata.

## Voorgestelde architectuur

```mermaid
flowchart LR
  P[Prompt en bestaande scene] --> R[Verzoekstructuur en inhoudsspans]
  R --> C[Selecteer componentfamilie en schema]
  R --> D[Extraheer getypeerde inhoud]
  C --> V[Valideer schema en promptdekking]
  D --> V
  V -->|volledig onderbouwd| IR[SceneGraph en diagrammodel]
  V -->|informatie ontbreekt| Q[Gerichte vraag of expliciete lege toestand]
  IR --> M[Deterministische compiler en bestaande renderer]
```

Een expliciet gekozen component bepaalt hoe de bijbehorende inhoud wordt gelezen. Lijstitems of statusnamen zijn geen nieuwe root-intents. Bij `toon een diagram en een tabel` zijn er wel twee verzoeken, elk met een eigen bereik in de prompt.

Voorgestelde regels:

1. Expliciete inhoud uit de prompt heeft voorrang. Getallen, labels en relaties krijgen bronspans en een vaste rol.
2. Een bestaande databron mag alleen vullen als zij hoort bij het gekozen verzoek en de juiste binding bestaat.
3. Ontbrekende inhoud wordt leeg/onvolledig of leidt tot één gerichte vraag. Geen stille vervanging door plausibele domeindata.
4. Demodata is toegestaan in de componentbibliotheek en expliciete demomodus. Gebruik aparte `preview_props`; behoud veilige presentatie-defaults zoals kleur en padding in productiemodus.
5. Iedere inhoudelijke waarde krijgt herkomst: `prompt`, `source`, `derived` of `demo`. Een afgeleide waarde verwijst naar haar inputs.
6. Eén gevalideerd domeinmodel is leidend. Scene, compileroutput en inspector worden daaruit afgeleid, ook na patches.

Voor het concrete verzoek is het verwachte model:

```json
{
  "component": "state_diagram",
  "data_origin": "prompt",
  "states": ["geplaatst", "betaald", "verzonden", "vermist"],
  "transitions": [
    {"from": "geplaatst", "to": "betaald"},
    {"from": "betaald", "to": "verzonden"},
    {"from": "verzonden", "to": "vermist"}
  ]
}
```

Geen verzonnen labels voor transities. Een titel mag compact zijn; de labels behouden de taal en schrijfwijze van de invoer. Bij een expliciete vertaalopdracht geldt uiteraard de gevraagde vertaling.

## Relevante SOTA-aanpakken

Deze technieken zijn geselecteerd op de geobserveerde fouten. De bronnen beschrijven patronen; ze bewijzen niet dat integratie op zichzelf ACRE nauwkeuriger maakt. Dat moet de acceptatiematrix aantonen.

| Aanpak | Toepassing op ACRE | Prioriteit |
|---|---|---|
| Catalogus met getypeerde componenten en afzonderlijke databinding | Behoud de 106 renderers; maak schema, data en actions expliciete contracten | Hoog |
| Hiërarchische selectie, shortlist en reranking | Kies eerst familie/verzoek, zoek daarna relevante componenten; neem datastrings niet als losse verzoeken mee | Hoog |
| Schema- of grammar-constrained extractie naar IR | Produceer gevalideerde states/edges/series/rows; laat de compiler code genereren | Middel, na eenvoudige reparaties |
| Bewijs per veld en semantische coverage-checks | Controleer welke gevraagde labels/waarden behouden zijn en welke inhoud geen bron heeft | Hoog |
| Transactionele patches met snapshot/revision | Laat vervolgopdrachten alleen bedoelde velden wijzigen; houd domeinmodel, scene en inspector gelijk | Hoog |
| Counterfactual- en metamorfische evaluatie | Eén gewijzigd woord moet precies de juiste inhoud veranderen; taal/parafrase mag de bedoelde structuur niet wijzigen | Hoog |

Concrete referenties:

- [json-render catalogus](https://json-render.dev/docs/catalog) definieert beschikbare componenten, acties en props. [Databinding](https://json-render.dev/docs/data-binding) koppelt waarden aan een apart datamodel. ACRE kan dit principe toepassen zonder van frontend te wisselen.
- [A2UI](https://a2ui.org/specification/v0.8-a2ui/) beschrijft de scheiding van UI-structuur en data-updates. Dit is een architectuurreferentie naar de legacy v0.8-specificatie, geen advies om die versie te adopteren. Voor een protocolkeuze moet een actuele stabiele versie apart worden beoordeeld.
- [AG-UI state management](https://docs.ag-ui.com/concepts/state) beschrijft snapshots en incrementele state-updates. [JSON Patch, RFC 6902](https://www.rfc-editor.org/rfc/rfc6902) biedt standaardoperaties om wijzigingen gericht en controleerbaar te maken.
- [RESDSQL](https://arxiv.org/abs/2302.05965) onderzoekt het scheiden van schema-linking en structuurparsing voor text-to-SQL. Toepassen op componentselectie versus propbinding is hier een voorgestelde analogie.
- [PICARD](https://arxiv.org/abs/2109.05093) onderzoekt parsing tijdens constrained decoding. Dit ondersteunt syntactische begrenzing; het garandeert geen inhoudelijke trouw aan een prompt.

Er zijn twee uitvoeringsroutes. De huidige niet-generatieve route kan direct beter met scopebewuste parsing, een expliciete lijsten/pijlen-grammar en sterkere validators. Een optionele modelroute kan later alleen de getypeerde IR invullen uit promptspans en een kleine schemaset. Ook dan blijft Mermaid deterministisch, is vrije JavaScript/JSX-generatie niet nodig en blijven validatie en abstention verplicht. Dit is een ontwerpkeuze; de audit voegt geen model toe.

## Uitvoering in reviewbare stappen

### Stap 1 — Stop stille inhoudsvervanging

- Herstel en versioneer de retrievalindex; voeg een automatische dekkingscontrole toe voor alle routeerbare registrycomponenten en toegestane externe schema's.
- Splits bibliotheekvoorbeelden van runtime-defaults. Toon `demo` zichtbaar wanneer demo-inhoud bewust gekozen is.
- Herstel state-extractie: instructieprefix afzonderlijk strippen; eerste item behouden; komma's, `en/and`, pijlen en twee statussen ondersteunen; verwijder de stille limiet van vijf.
- Parse expliciete edges afzonderlijk voor vertakkingen en lussen. Gebruik een configureerbare zichtbare limiet met duidelijke foutmelding bij overschrijding.
- Onderdruk fragmentretrieval binnen een reeds herkende datalijst. Behoud expliciete meerdere verzoeken.
- Voeg `status`, `warnings`, `missing_fields`, `unbound_spans`, `clarification_required` en inhoudsherkomst toe aan de respons.

Acceptatie: de bezorgd/vermist-tests, twee statussen, zeven statussen en pijlen behouden alle inhoud; er verschijnt één state-component. Ontbrekende inhoud verschijnt nooit als ongemarkeerde orderdemo.

### Stap 2 — Maak data een eersteklas input

- Voeg gedeelde extractiecontracten toe voor `categorical_series`, `time_series`, `table`, `named_list`, `state_graph`, `sequence` en `entity_relationships`.
- Definieer in componentschema's welke datavorm zij accepteren. Laat binders deze data vullen in plaats van voor ieder component nieuwe ad-hoc regexes toe te voegen.
- Bind grafiekparen en tabelrijen relationeel; een losse set teruggevonden getallen is onvoldoende.
- Vul onbekende KPI-trends en percentages niet vanuit voorbeelden.

Acceptatie: Noord/Zuid/West wordt exact 10/20/30; het omwisselen van Noord en Zuid verwisselt alleen die labels/waarden. Ada/Bob levert exact twee rijen. De eigen kanbankolommen vervangen de voorbeeldkolommen.

### Stap 3 — Maak conversatie en layout betrouwbaar

- Normaliseer `vervang`, `hernoem`, `rename` naar één getypeerde patchbewerking; resolveer het doel op instance-ID en bronlabel.
- Maak `target_not_found`, `ambiguous_target` en `no_change` expliciet. Wijzig dan geen andere componenten.
- Valideer de patch, pas hem atomair toe en werk alle afgeleide representaties bij.
- Gebruik een ruime diagramkaart, fit-to-view en vergroting. Een enkele diagramopdracht hoort geen smalle dashboardkolom te krijgen door foutieve extras.
- Geef structuurvalidatie en inhoudsdekking afzonderlijke status. `DAG Valid` mag geen indruk van een inhoudelijk correct antwoord geven.

Acceptatie: Nederlandse en Engelse vervanging wijzigen hetzelfde doel; IDs en onafhankelijke componentstate blijven gelijk. Een tweede vervolgopdracht werkt op het bijgewerkte model.

### Stap 4 — Maak uitbreiding van de catalogus meetbaar

- Iedere nieuwe component: positieve routingvoorbeelden, verwarrende nabije componenten en inhoudscontracten.
- Meet target recall en extra componenten afzonderlijk. Gebruik familieverwarring en onderlinge scoremarges voor kalibratie.
- Houd een testset buiten prompts, fixtures en retrievalvoorbeelden; splits op domein en formulering.
- Beoordeel een optionele constrained extractor op dezelfde vaste set plus een aparte nieuwe holdout. Fine-tuning pas overwegen wanneer de resterende fouten meetbaar bij extractie liggen.

## Voorgestelde kwaliteitsgates

De concrete regressies uit deze audit moeten alle slagen; een gemiddelde mag het orderdiagram niet verbergen. Voor een grotere nog samen te stellen holdout zijn dit startdoelen, geen behaalde scores:

| Meetpunt | Gate |
|---|---|
| Registry en index | Alle routeerbare schema's gedekt; versie/hash gecontroleerd |
| Inhoudelijke waarden zonder prompt-/bron-/afleidingsbewijs | 0 ongemarkeerde waarden |
| Expliciete labels en numerieke paren | Exact behouden; bekende regressies 100% |
| Enkelvoudige verzoeken | Geen ongevraagde componenten in regressies |
| Counterfactual bezorgd → vermist | Alleen bedoeld label en afgeleide compileroutput wijzigen |
| Graph correctness | Referenties, edge-semantiek, branches en cycles correct |
| Patch isolation | Geen wijziging buiten het doel; stabiele instance-ID's |
| Ontbrekende of ambigue input | Expliciete incomplete/clarification-status |
| Browser | Geen renderfouten; inhoud leesbaar op afgesproken desktop- en mobiele viewports |
| Latency | Meet cold/warm, cache-hit/miss en time-to-visible apart; stel budget vast op doelhardware |

De live runner controleert momenteel expliciete waardepresentie, exacte diagramlabels en geselecteerde componenten. Hij bewijst nog niet alle relaties, branches, numerieke koppelingen of alle 106 renderers in de browser. Deze aanvullende gates horen bij implementatie van het voorstel.

## Herhalen

Start de server en voer vanuit de repository uit:

```powershell
.\.venv\Scripts\python.exe scripts/audit_genui_live.py
```

De outputbestanden worden opnieuw geschreven. Bewaar een eerdere meetrun onder een andere `--out`-map voor voor/na-vergelijking. De runner rapporteert bestaande fouten en heeft daarom een normaal procesresultaat bij geslaagde uitvoering; de inhoudelijke pass/fail staat in `summary.json` en `matrix.md`.
