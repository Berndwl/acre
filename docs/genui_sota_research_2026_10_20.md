# Naar een sterke GenUI-runtime op edge: onderzoek en experimenten

Dit onderzoeksverslag is gevolgd door [de implementatie en echte GLiNER/Gemma-metingen](genui_edge_implementation_2026_10_20.md). Uitspraken hieronder over ongewijzigde productiecode en niet-gedownloade gewichten beschrijven de eerdere onderzoeksfase.

Onderzocht op 20 oktober 2026. Dit document onderscheidt gepubliceerde resultaten, lokaal gemeten gedrag en voorgestelde experimenten. De productiepipeline is tijdens dit onderzoek niet aangepast.

## 1. Aanbevolen richting

Maak van GenUI een **geleerde vertaler van gebruikersdoelen naar een getypeerd interactie- en dataplan**. Embeddings blijven nuttig voor het ophalen van geschikte bouwstenen. Een kleine encoder kan intenties, velden en relaties voorspellen. Een begrensde planner maakt daar een geldige UI-boom en uitvoerbare datakoppelingen van. shadcn verzorgt de uiteindelijke presentatie.

De beoogde uitvoer is dus rijker dan een componentnaam:

```text
Vraag + vorige UI + dataschema + viewport
    -> intenties, entiteiten, verwijzingen en voorwaarden
    -> componentinstanties + relaties + databindings + acties
    -> gevalideerde query-/transformatieplannen
    -> geldige UI-boom of minimale wijziging
    -> shadcn-rendering
```

Mijn voorkeursroute is Gemma als referentie-encoder behouden, eerst de representatie en datasets verbeteren en daarna kleine gespecialiseerde modellen trainen. Een extra groot taalmodel lost de huidige structurele beperkingen niet op. Voor open tekst blijft een losse chat-LLM bruikbaar; de UI hoeft niet op die tekstgeneratie te wachten.

“SOTA” moet hier een meetbaar doel zijn: betere taakvoltooiing, datacorrectheid en compositie bij dezelfde of lagere latency en geheugenruimte. Een algemene embeddingranglijst of een mooie screenshot bewijst dat niet.

## 2. Wat lokaal is vastgesteld

### 2.1 Onze huidige beperkingen zijn grotendeels structureel

De bestaande `edge/engine.py` selecteert een patroon per eenvoudige tekstclausule. Er geldt een limiet van acht clausules en er is hoogstens één instantie per patroontype. De vorige UI wordt behouden bij enkele herkende wijzigingswoorden; properties en data komen voornamelijk uit kleine extractieregels of demonstratiefixtures.

Daardoor zijn vragen als deze fundamenteel lastig:

- Twee grafieken van hetzelfde type met verschillende datasets.
- “Pas alleen de tweede grafiek aan.”
- “Laat de omzet zien, maar sluit geannuleerde orders uit.”
- “Vergelijk deze maand met dezelfde maand vorig jaar.”
- Een formulier waarvan de velden afgeleid moeten worden uit een werkelijk dataschema.

Meer synoniemen in de catalogus veranderen deze beperkingen niet. De UI-representatie moet instanties, relaties, bronverwijzingen, filters en acties kunnen uitdrukken.

### 2.2 Externe vragen maken de kloof zichtbaar

Ik heb de huidige hybride pipeline bevraagd met alle 46 openbare vragen van [Generative UI Bench](https://github.com/thesysdev/generative-ui-bench), vastgezet op commit `fcca05af68dc3acc5b04660531509b4aed861c7e`. In onze diagnostische proef bereikten bij **27 van 46 vragen** niet alle genummerde eisen afzonderlijk de retriever. Dat volgt uit clausulesplitsing en de limiet van acht; het is geen eigenschap van Gemma.

| Complexiteitsband | Eisen in de bronvragen | Eisen waarvan een genummerde clausule retrieval bereikte |
|---|---:|---:|
| B1 | 26 | 26 |
| B2 | 51 | 49 |
| B3 | 81 | 64 |
| B4 | 96 | 49 |
| B5 | 135 | 48 |

Bij 28 vragen bestonden de geproduceerde blokken uitsluitend uit voorbeelddata; bij acht vragen vroeg de pipeline om verduidelijking. Dit zijn observaties over onze uitvoer. Ze meten geen semantische volledigheid of bruikbaarheid.

**Dit is geen officiële benchmarkscore.** Onze runtime heeft een andere catalogus en representatie, en de officiële SDK-scorers zijn niet uitgevoerd. Een eerlijke vergelijking vereist dezelfde toegestane functionaliteit, dezelfde beschikbare data en beoordeling van werkelijk uitgevoerde taken. De 46 vragen zijn externe ontwikkelreferenties geworden; gebruik ze na analyse niet meer als geheime eindtest.

### 2.3 Directe kans voor edge: tekstprofiel van Gemma

De [Gemma 2-modelkaart](https://huggingface.co/google/embeddinggemma-2) beschrijft afzonderlijk laadbare tekst-, beeld- en audiomodules. Onze adapter specificeert nog geen tekstprofiel. Ik heb de standaardloader vergeleken met `config_kwargs={"vision_config": None, "audio_config": None}`.

De meting staat in `results/genui_research_2026_10_20/encoder_profiles.json`: een kleine proef op de aanwezige RTX 2000 Ada laptop-GPU, BF16, acht tekstvragen per profiel. Ongebruikte modalities uitschakelen laadt circa **271M in plaats van 744M parameters** en reduceert door PyTorch toegewezen GPU-geheugen van circa **1.440 naar 525 MiB**. De genormaliseerde embeddings van deze acht vragen waren identiek.

Dit onderbouwt een geheugenoptimalisatie. Het is geen algemene kwaliteitsgarantie en geen robuuste snelheidsbenchmark. Model-laadtijden sluiten de eerste Python/importstart uit; GPU-allocatie is niet hetzelfde als totale proces-VRAM. De tekst-forwardpass verandert niet fundamenteel door ongebruikte encoders weg te laten. Meet cold start, CPU en browser daarom afzonderlijk.

## 3. Welke algoritmes het meeste kunnen opleveren

### A. Kleine multilabelmodellen als sterke baseline

Train eerst een lineaire multilabelkop en een kleine MLP op bevroren Gemma-embeddings. Voorspel gelijktijdig gewenste UI-functies, wijzigingsintentie en noodzaak tot verduidelijking. Vergelijk dit met karakter-n-grammen plus een lineair model; eenvoudige baselines maken zichtbaar hoeveel voordeel de encoder werkelijk geeft.

[SetFit](https://arxiv.org/abs/2209.11055) biedt een relevante trainingsaanpak: contrastieve aanpassing van een sentence encoder, gevolgd door classificatie. Voor ons blijft dit een baseline voor begrensde intenties; een multilabelclassifier voorspelt nog geen boom of relaties.

Praktisch: begin met bevroren embeddings, voeg pas contrastieve finetuning toe wanneer een onafhankelijke testset een tekort laat zien. Bewaar voor nieuwe, geregistreerde componenten ook een retrievalpad; een vaste classificatiekop heeft zonder hertraining geen outputklasse voor die component.

### B. Schema-gestuurde extractie in plaats van regexgroei

De [GLiNER2-paper](https://arxiv.org/abs/2507.18546) behandelt classificatie en gestructureerde extractie met een encoder. De huidige [GLiNER2.5-documentatie](https://github.com/fastino-ai/GLiNER2) biedt ook boundary-extractie, relaties en decodeerconstraints. Er zijn een klein Engels profiel en een meertalig profiel; voor onze Nederlandse vragen moet de keuze op een Nederlandse evaluatieset worden gemaakt.

Een bruikbaar labelschema voor GenUI:

```text
operation: create | add | update | remove | compare | filter
target: componentinstantie of dataveld
measure: omzet, aantal, temperatuur
aggregation: sum, mean, count, distinct_count
dimension: land, categorie
time_range / time_grain / comparison_period
condition: status != cancelled
relation: measure-grouped_by-dimension, operation-targets-instance
```

Mijn voorstel is een GLiNER-achtige extractor te vergelijken met een eigen tokenclassifier. Een gepoolde Gemma-vector bevat geen spanposities: daar kan niet zonder meer een correcte spanextractor op worden gezet. Daarvoor zijn tokenrepresentaties of een afzonderlijk extractiemodel nodig. Twee encoders na elkaar kunnen het latencybudget opeten; meet een gedeeld multitaskmodel of activeer de extractor alleen voor vragen die hem nodig hebben.

### C. Leer relevantie van complete bouwplannen

Indexeer naast losse primitives ook getypeerde fragmenten: “tijdreeks + vergelijking + datumbereik”, “doorzoekbare transacties + statusfilter”, “formulier + validatie + submitactie”. Elk fragment bevat ondersteunde intents, benodigde datatypes, slots, responsief gedrag en een geldig contract.

Train een dual encoder met contrastieve loss op vraag–fragmentparen. Gebruik vooral moeilijke negatieve voorbeelden: hetzelfde onderwerp met een andere bewerking, dezelfde UI met de verkeerde tijdkolom, of dezelfde woorden met ontkenning. Een financial dashboard en een financiële transactietabel zijn inhoudelijk vergelijkbaar maar niet uitwisselbaar.

[ColBERTv2](https://arxiv.org/abs/2112.01488) laat zien hoe tokenniveau-interactie rijker kan zijn dan één vector per document. Dat maakt late interaction een relevant experiment voor compositietaal en ontkenning. Het is hier niet automatisch de beste keuze: meer vectoren kosten opslag en vergelijkingswerk. Bij enkele honderden fragmenten is een eenvoudige matrixvergelijking met een beperkte reranker vaak een logischer start dan een ANN-infrastructuur.

### D. Voorspel een set componentinstanties, daarna relaties

Dit is de belangrijkste architectuurstap voor het vervangen van de vaste patronen.

Laat een kleine decoder met bijvoorbeeld maximaal 16 of 32 geleerde slots in één forwardpass kandidaatinstanties voorspellen. Een slot bevat type, rol, relevante datareferentie, prioriteit en een eventuele wijzigingstarget. Voeg heads toe voor relaties zoals `contains`, `controls_filter_for` en `shows_measure_from`.

[Set Transformer](https://arxiv.org/abs/1810.00825) biedt bouwstenen voor interacties tussen elementen; [DETR](https://arxiv.org/abs/2005.12872) is een voorbeeld van setvoorspelling met matching tijdens training. **De toepassing op GenUI is ons voorstel**, geen door die papers bewezen GenUI-resultaat.

Dit maakt twee grafieken van hetzelfde type mogelijk, omdat de identiteit in de instantie en databinding zit. Hungarian matching kan tijdens training voorspelde en gelabelde instanties uitlijnen. Die matching hoort niet vanzelfsprekend bij het productiepad. Voor grote pagina's is een hiërarchische opdeling in secties beter dan één steeds grotere vaste set slots.

### E. Combineer geleerde scores met harde constraints

Laat ML geldige kandidaten rangschikken; gebruik een planner om een consistente combinatie te kiezen. Mogelijke constraints zijn geldige parent/child-relaties, verplichte labels, databroncompatibiliteit, geen cycli en voldoende ruimte voor bediening op de gekozen viewport.

Een voorgestelde score is:

```text
kwaliteit = dekking van gebruikersdoelen
          + geschiktheid van componenten en databindings
          + geleerde ontwerpvoorkeur
          - redundantie
          - onnodige wijziging van bestaande UI
```

Harde contractvoorwaarden blijven buiten deze afweging: een hoge modelscore mag een ongeldige property niet compenseren. [Draco 2](https://github.com/cmudig/draco2) is een relevant voorbeeld van constraints voor visualisatierecommendatie. [OR-Tools CP-SAT](https://developers.google.com/optimization/cp/cp_solver) is een mogelijke implementatie voor een begrensd zoekprobleem. Een kleine enumeratie of beam search kan eenvoudiger en sneller blijken; vergelijk ze met dezelfde kandidaten en een tijdslimiet. Geen solver mag onbeperkt op de kritieke route staan.

### F. Datavelden koppelen is een apart leerprobleem

Een model moet onderscheid maken tussen `order_created_at`, `paid_at` en `shipped_at`, niet alleen het woord “datum” herkennen. Gebruik voor veldselectie de naam, omschrijving, datatype, een kleine steekproef, nullpercentage, cardinaliteit, eenheid en relaties met andere velden.

[Sato](https://arxiv.org/abs/1911.06311) onderbouwt het gebruik van kolomwaarden én tabelcontext voor semantische typering. Voor ons voorstel combineren we die kenmerken met vraag–veldovereenkomst en harde typechecks. Een tijdas moet op een datumveld eindigen; een geldbedrag mag niet stilzwijgend een telling worden.

De binding kan als scoringsmatrix met capaciteitsconstraints worden opgelost. Een eenvoudige één-op-één-matching is niet algemeen geldig: meerdere grafieken mogen dezelfde meetwaarde gebruiken. Gebruik daarvoor gedeelde verwijzingen of een matchingmodel met expliciete capaciteit.

### G. Gekalibreerd afzien van automatische generatie

Vervang de huidige losse cosinusdrempel door een gekalibreerde acceptatieregel. Meet foutpercentage bij verschillende dekkingsgraden: welk percentage vragen wordt automatisch afgehandeld en hoe vaak is dat resultaat aantoonbaar verkeerd?

[Conformal Risk Control](https://arxiv.org/abs/2208.02814) en recenter [selectieve conformal risk control](https://arxiv.org/abs/2512.12844) bieden relevante kaders. Een garantie geldt alleen onder de aannames en kalibratieopzet van de methode; een verschoven domein, ander schema of andere taal kan die ondermijnen. Gebruik een aparte kalibratieset en rapporteer risk–coverage-curves per taak en taal. Een hoge cosine similarity is geen waarschijnlijkheid.

## 4. Echte data: twee verschillende behoeften

### 4.1 Echte UI's om structuur en gedrag van te leren

| Bron | Wat bruikbaar is | Wat nog ontbreekt voor onze taak |
|---|---|---|
| Eigen shadcn-composities | Exacte componentboom, props, events, toestanden, screenshots | Echte gebruikersvragen en onafhankelijke voorkeuren |
| [WebUI](https://uimodeling.github.io/) | 400K gerenderde webpagina's met accessibility-/layoutmetadata | Geen kant-en-klare vraag → shadcn-boomlabels; metadata is deels ruis |
| [RICO](https://www.interactionmining.org/archive/rico) en [Screen2Words](https://arxiv.org/abs/2108.03353) | Mobiele schermstructuren en taalbeschrijvingen | Domeinverschil met responsieve web-UI en shadcn |
| [WebLINX](https://arxiv.org/abs/2402.05930) | Conversaties en echte webinteracties; bruikbaar voor verwijzingen en wijzigingen | Het navigeren van bestaande sites is een andere taak dan UI-compositie |
| [Design2Code](https://github.com/WebPAI/EfficientUICoder/tree/main/Design2Code) | Echte screenshot/codeparen als visuele testreferentie | Geen databinding-/actiecorrectheid; bron vermeldt onderzoeksgebruik |
| OpenUI-benchmark | Externe functionele eisen zonder componentnamen | Kleine, publieke evaluatieset; geen vervanging voor productiegesprekken |

De grootste ontbrekende dataset is een verzameling **echte vragen + huidige UI + echt dataschema + correcte wijziging + uitkomst van gebruik**. Geen van de genoemde bronnen levert dat direct voor onze shadcn-runtime. Alleen screenshots verzamelen is daarom onvoldoende.

Maak een eigen canoniek trainingsrecord met:

```text
request, language, previous_ui, viewport,
dataset_schema, dataset_version,
intent_graph, data_plan, ui_graph, expected_patch,
interaction_checks, provenance, annotation_quality, split_group
```

Begin als voorgestelde omvang met 200–500 gecontroleerde bouwplannen en 1.000–2.000 menselijk beoordeelde vragen/wijzigingen. Breid uit met gerenderde varianten en offline teacherlabels. Dit zijn planningsaantallen, geen bewezen minimum voor goede modellen.

Synthetische varianten helpen met dekking, maar mogen de testset niet domineren. Laat mensen vooral scope, ontkenning, ontbrekende velden, meerdere instanties en onduidelijke verwijzingen beoordelen. Splits op blueprintfamilie, bronwebsite en dataschema, vóór je parafrases maakt; anders lekt dezelfde compositie via een andere formulering naar de testset.

Houd training, modelkeuze, kalibratie en eindtest gescheiden. Gebruik voor de eindtest nieuwe taken en schema's die de ontwikkelaars niet steeds bekijken. Nieuwe geregistreerde componenten vormen een aparte generalisatietest; een onbekende primitive die de renderer niet ondersteunt kan geen enkel selectiealgoritme alsnog renderen.

### 4.2 Echte inhoud om de UI nuttig te maken

Ik heb de kleine openbare [UCI Bike Sharing-dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset) opgehaald en `day.csv` geprofileerd: **731 dagen, 2011–2012, totaal 3.292.679 verhuurbewegingen**. Per rij is gecontroleerd dat `cnt = casual + registered`. Bron-URL, SHA-256 en aggregaties zijn opgeslagen.

Die dataset maakt nuttige fouten zichtbaar: `season` is een gecodeerde categorie, `cnt` is geen omzet en `casual + registered + cnt` zou dubbel tellen. Dat zijn zaken die een generiek componentembedding niet kan oplossen.

Een reële taak is: “Laat verhuur per maand zien en vergelijk geregistreerde met incidentele gebruikers.” Daarvoor is nodig:

1. `dteday` koppelen aan een kalendermaand met jaar.
2. `casual` en `registered` als afzonderlijke reeksen optellen.
3. Een geschikte vergelijking selecteren en de eenheid behouden.
4. Een gegenereerde filter of selectie op dezelfde query laten werken.
5. Elke waarde aan datasetversie en transformatie kunnen herleiden.

Voor commerce is [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) een volgende kandidaat. Daar moeten onder andere annuleringen, ontbrekende identifiers en het verschil tussen aantallen en orderbedragen expliciet in de taakdefinitie komen. Die dataset is in dit onderzoek niet opgehaald.

De runtime moet een **getypeerd dataplan** uitvoeren, bijvoorbeeld `group_by(month(dteday)) -> sum(cnt)`. Gebruik whitelisttransformaties of een gecontroleerde query-AST en normale database-/dataframe-executie voor rekenen. Het ML-model selecteert kolommen en bewerkingen, maar verzint geen resultaten. Ontbreekt kostprijs voor “marge”, dan volgt een gerichte verduidelijking. Toon historische data als historisch; de UCI-fixture is geen live bron.

## 5. Welke modellen zijn het testen waard?

| Kandidaat | Rol in onze experimenten | Belangrijkste toets |
|---|---|---|
| Gemma 2, uitsluitend tekst | Bestaande retrievalreferentie; eventueel bevroren features | Kwaliteit van compositievragen, geheugen, CPU/cold start |
| Gemma + lineaire kop / MLP | Eerste geleerde intent-/componentbaseline | Winst boven lexicale retrieval op echt ongeziene vragen |
| GLiNER2.5 meertalig | Schemaextractie, records, relaties | Nederlands, scope, span-/relatiecorrectheid en totaallatency |
| [LFM2.5-Encoder-230M](https://huggingface.co/LiquidAI/LFM2.5-Encoder-230M) | Recente encoder voor gedeelde taakheads | Eigen finetuning nodig; publisherbenchmarks zijn geen GenUI-resultaten |
| [mmBERT](https://arxiv.org/abs/2509.06888) of multilingual E5 | Meertalige encoderreferentie | Tokenheads versus retrievalkwaliteit; juiste rolprefixes |
| [Model2Vec/Potion](https://huggingface.co/minishlab/potion-multilingual-128M) | Zeer goedkope voorselectie of distillatiestudent | Kwaliteitsverlies bij woordvolgorde, scope en negatie |

Een static embedding is computationeel aantrekkelijk, maar een model dat betekenis over tokencontext beperkt modelleert kan de moeilijkste GenUI-vragen missen. Gebruik het daarom eerst als snelle laag vóór een sterkere encoder. Pooling, outputdimensies en naamgeving maken vectorruimtes van verschillende modellen niet uitwisselbaar.

Ook de taakprefix verdient een gecontroleerde vergelijking. De huidige adapter gebruikt Gemma's `SearchQuery`/`Document` voor retrieval. De modelkaart onderscheidt daarnaast `Classification` voor classificatiefeatures. Een nieuwe head moet met de gekozen representatie worden getraind en gekalibreerd; verander niet tijdens inferentie de prefix van een al getrainde head. Leg modelversie, prefix, pooler en dimensie samen vast in de feature-/indexversie.

[ONNX Runtime-quantisatie](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html) is een implementatie-experiment, geen gratis kwaliteitswinst. Meet de geëxporteerde en gekwantiseerde variant opnieuw, inclusief ondersteunde operators, tokenisatie, kalibratie en cold start. Voor Gemma vereist de modelkaart BF16 of FP32; gewone FP16 is geen veilige optimalisatie. Een geslaagde Python-run bewijst evenmin dat een model direct in WebGPU werkt.

## 6. Diffusion, JEPA en visuele modellen: gericht inzetten

### OpenUI's OUI-1 is relevant, maar geen bewijs voor ons edgepad

De [OUI-1-modelkaart](https://huggingface.co/thesysdev/OUI-1/raw/main/README.md) publiceert een UI-specifieke diffusion-finetune met 26B totale en 4B actieve parameters. De gerapporteerde 71,7% betreft hun benchmarkconditie. De gepubliceerde snelheidsmetingen gebruiken een A100 80GB; de kaart noemt ongeveer 25,8 GiB gewichten bij FP8. Dat maakt het een interessante offline teacher of vergelijkingsarm, geen kandidaat die nu aan ons laptop-/browserbudget voldoet. Een parallel tokenblok heeft nog steeds meerdere denoisingstappen.

[LayoutDM](https://arxiv.org/abs/2303.08137) is relevant voor conditionele wireframes en constraints. Bounding boxes zijn echter nog geen responsieve componentboom met goede leesvolgorde, labels en acties. Gebruik layoutdiffusion eerst offline om voorstellen te maken of een compacte planner te distilleren. Vergelijk daarna met simpele gekozen layouts; meerdere diffusionstappen zijn alleen zinvol als hun kwaliteitswinst het latencyverschil rechtvaardigt.

[UI-JEPA](https://machinelearning.apple.com/research/ui-intent) leert representaties uit UI-activiteit voor intentbegrip en gebruikt ook een LLM-decoder. Het is interessant als we later werkelijk gebruikersgedrag en schermcontext inzetten; het is geen direct bewezen vervanger voor tekst → UI-compositie.

[UIClip](https://uimodeling.github.io/uiclip/) kan inspireren tot een visuele kwaliteitskritiek. Zo'n critic kan bijvoorbeeld kandidaatlayouts vergelijken na renderen of trainingsvoorbeelden helpen filteren. Taakvoltooiing, toetsenbordbediening en datacorrectheid moeten daarnaast zelfstandig gemeten worden. Een esthetische voorkeursscore is geen universele rewardfunctie.

## 7. Training en evaluatie die een verbetering geloofwaardig maken

### Eerst een benchmark met echte taken

Gebruik vier complementaire armen:

- De huidige retrievalpipeline als vastgezette baseline.
- Een eenvoudige geleerde intent-/bindingbaseline.
- De voorgestelde encoder + planner.
- Een generatieve OpenUI/LLM-referentie met dezelfde beschikbare data en componentmogelijkheden.

Meet bij elk afzonderlijk:

| Aspect | Geschikte meting |
|---|---|
| Selectie | Recall@k, multilabel-F1, relevantie op fragmentniveau |
| Instantie-/relatiestructuur | Matching van instanties en typed edges; meerdere gelijke types toegestaan |
| Gegevens | Correcte kolom, aggregatie, filter, tijdvenster, eenheid en exacte uitkomst |
| Interacties | End-to-endtests: filter, sortering, submit, keuze en wijziging hebben het bedoelde effect |
| Vervolgvragen | Juiste target, minimale patch, behoud van niet-aangeraakte data en toestand |
| Bruikbaarheid | Taakvoltooiing en menselijke paarsgewijze beoordeling bij gelijke inhoud |
| Betrouwbaarheid | Risk–coverage, onterechte generatie, gerichte verduidelijking |
| Edge | Koud/warm, unieke vragen/cache, p50/p95, RAM/VRAM, download, rendering |

Een geldig schema is een noodzakelijke ondergrens. Een UI met drie geldige maar inhoudelijk verkeerde kaarten moet mislukken. De [OpenUI benchmarkmethodiek](https://github.com/thesysdev/generative-ui-bench/blob/main/briefs/DESIGN.md) is nuttig voor externe complexiteitstests; taak- en datacorrectheid voegen we expliciet toe.

Definieer vooraf een beperkte productscope en een latencybudget per apparaat. Als voorlopig onderzoeksdoel is p95 onder 200 ms voor warme lokale UI-planning en onder 500 ms tot een interactieve eerste bruikbare weergave een mogelijke lat. Dit zijn doelstellingen, geen gemeten resultaten of toezeggingen. Rapporteer CPU en browser apart van de laptop-GPU. Cachehits tellen niet als bewijs van snelle nieuwe inferentie.

### Training in oplopende complexiteit

1. Bouw eerst de juiste gelabelde records en schema-/actiechecks. Analyseer fouten per taaktype.
2. Train lineaire/MLP-heads met multilabelverlies en een aparte edit-head. Houd de renderer gelijk.
3. Train vraag–fragmentretrieval met contrastieve voorbeelden en moeilijke negatives.
4. Voeg span-/relatielabels en veldbinding toe. Meet of die stap echte datataken verbetert.
5. Train pas daarna de compacte set-/graphdecoder. Gebruik matching voor instantie-supervisie en een relatieverlies voor bindings.
6. Distilleer een duurder model alleen op gecontroleerde trainingsvoorbeelden. Combineer harde labels, zachte targets en contract-/taakvalidatie; teacheroutput is geen waarheid.
7. Gebruik menselijke voorkeuren voor ranking van geldige alternatieven. Begin met een eenvoudige pairwise ranker voordat je volledige RL introduceert.

Active learning kan de annotatie richten op onzekere voorbeelden en onenigheid tussen modellen. Neem ook willekeurige voorbeelden mee, zodat de dataset niet alleen uit moeilijke randgevallen bestaat. Leer niet blind uit klikken: wat bovenaan staat wordt vaker gekozen. Houd veranderende gebruikersvoorkeuren en heldere taakcorrectheid als afzonderlijke signalen bij.

## 8. Concreet experimenteerplan

| Volgorde | Experiment | Beslissing die het moet opleveren |
|---|---|---|
| 1 | Gemma tekstprofiel; CPU/GPU en cold start herhalen | Kan dezelfde tekstkwaliteit met minder geheugen? |
| 2 | Nieuwe graph-/data-/actiecontracten met meerdere instanties | Kan de runtime de gewenste taken überhaupt uitdrukken? |
| 3 | Goldset met echte schema's, inclusief Bike Sharing | Welke fouten zijn selectie, binding, compositie of taal? |
| 4 | Frozen Gemma + lineair/MLP; GLiNER-achtige extractie | Hoeveel winst geeft klein supervised ML? |
| 5 | Getrainde fragmentretriever + begrensde planner | Meer compositie zonder een generatieve decoder? |
| 6 | Compacte set-/graphdecoder tegen die planner | Is de extra modelcomplexiteit aantoonbaar de moeite waard? |
| 7 | Distillatie/quantisatie/browserprofiel | Blijft de verbetering overeind op het doelapparaat? |

Mijn eerste implementatiekeuze zou **Gemma uitsluitend voor tekst + expliciete intent-/datagraaf + kleine geleerde heads + gecontroleerde compositie** zijn. GLiNER2.5 en LFM2.5-Encoder zijn concrete vergelijkingskandidaten. Diffusion en grote generatieve modellen zijn voorlopig vooral bruikbaar voor offline voorstellen, annotatie en een onafhankelijke referentiearm.

## 9. Onderzoeksartefacten en reproduceerbaarheid

- `scripts/research_genui_data.py`: kleine UCI-download, integriteitschecks, maandaggregatie en vastzetten van benchmarkversie.
- `scripts/research_genui_public_probe.py`: diagnostiek van de ongewijzigde pipeline op openbare vragen; geen officiële benchmarkscorer.
- `scripts/research_genui_encoder.py`: lokaal standaardprofiel tegenover tekstprofiel, uitsluitend met gecachete gewichten.
- `results/genui_research_2026_10_20/data_manifest.json`: URLs, commit en checksums.
- `results/genui_research_2026_10_20/bike_sharing_profile.json`: echte data, aggregaties en een voorgesteld databindingscontract.
- `results/genui_research_2026_10_20/public_probe.json`: waarnemingen per vraag en complexiteitsband, zonder overgenomen vraagteksten.
- `results/genui_research_2026_10_20/encoder_profiles.json`: metingen en embeddingvergelijking.

De volledige externe benchmarktekst blijft in de lokale genegeerde cache. Controleer bronrechten voordat publieke code, schermen of vragen onderdeel worden van een trainingsrelease; een codelicentie dekt niet automatisch alle externe screenshot-/inhoudsrechten. De UCI-profieldata bevat de bronvermelding. Er zijn geen nieuwe modelgewichten gedownload, geen modellen gefinetuned en geen productiealgoritmes gewijzigd.
