# GenUI: compositie, brondata en echte modelvergelijking

De implementatie staat op `/genui/v2`. Dit is de uitvoerbare basis voor het [eerdere onderzoeksvoorstel](genui_sota_research_2026_10_20.md). Er zijn geen nieuwe modellen getraind. De compositor en databindings zijn deterministisch; de modelroutes doen componentselectie. Er is nog geen geleerde graphdecoder of algemene natuurlijke-taalquery-engine. De uitvoering blijft een lokale Python-service op het edge-apparaat, met een React/shadcn-renderer in de browser.

## Wat werkt nu

- `acre.ui/2` ondersteunt meerdere instanties van hetzelfde patroon, stabiele instance-ID's, een begrensde layoutboom en relaties tussen databindings. De server verwerpt cycli, verweesde componenten en ongeldige verwijzingen.
- Toevoegen, verwijderen en gericht wijzigen behouden niet-aangeraakte componenten en hun toestand. “Wijzig alleen de tweede grafiek naar per jaar” wijzigt alleen die instantie. Bij een onduidelijk target volgt verduidelijking.
- Tot 32 onderdelen in een vraag, zonder de vroegere afkap na acht clausules. Een onbegrepen deelvraag maakt de transactie ongedaan. Meer dan 32 onderdelen of gecombineerde toevoeg-/verwijderbewerkingen vragen om kleinere stappen.
- Getypeerde data-AST: dataset, meetwaarden, aggregatie, groepering, tijdkorrel en filters. Alleen geregistreerde kolommen en bewerkingen worden uitgevoerd. Een model levert geen numerieke antwoorden of uitvoerbare querytekst.
- De officiële UCI Bike Sharing-dagdata is lokaal beschikbaar: 731 dagen in 2011–2012, inclusief bronvermelding en checksum. Een echte meting heeft `source=dataset`, queryplan, datasetversie, resultaathash en aantal bronrijen. Bron: [UCI Bike Sharing, CC BY 4.0](https://archive.ics.uci.edu/dataset/275/bike+sharing).
- Datumfilters op een gebonden component herberekenen de componenten met dezelfde dataset in dat antwoord. De browser voegt alleen de gewijzigde datablocks samen, zodat bijvoorbeeld aangevinkte taken behouden blijven.
- Vijf selecteerbare modelroutes. De inspector toont de gekozen route, ruwe beslissingen, het wijzigingsplan en bij GLiNER de experimentele spans. Die spans besturen nog geen berekeningen.

De acht patronen blijven eigen composities van de officiële shadcn-primitives. Er zijn geen oude ACRE-/Bencho-componenten aan deze renderer toegevoegd. Berichten, spec en interacties blijven gescheiden, volgens het bibliotheek-/contractprincipe van [OpenUI](https://github.com/thesysdev/openui).

## Proberen

Open de bestaande playground op `http://127.0.0.1:8012/genui/v2`. De twee nieuwe startvoorbeelden kiezen de echte databron automatisch. De standaard blijft hybride Gemma-retrieval.

```text
Toon kerncijfers en een grafiek van verhuur per maand in 2011
Voeg een tabel van verhuur per maand toe
Voeg takenlijst toe

Toon twee grafieken per maand voor geregistreerde en incidentele gebruikers
Wijzig alleen de tweede grafiek naar per jaar
Verwijder de eerste grafiek
```

De twee reeksen zijn `registered` en `casual`. Een fietsverhuurvraag over “omzet” vraagt om verduidelijking omdat deze bron geen bedragen bevat. Ook een te lange dagreeks wordt niet stilzwijgend afgekapt. Datums en één expliciete maand met jaar worden ondersteund; complexe vergelijkings-/filtertaal vraagt nog aanvullende parsing of supervisie.

API-aanvullingen:

| Route | Functie |
|---|---|
| `GET /api/genui/v2/datasets` | Dataschema, versie, bron en bereik |
| `GET /api/genui/v2/backends` | Modelroutes en aanwezigheid lokale assets |
| `POST /api/genui/v2/rebind` | Gevalideerde filters opnieuw uitvoeren op gekoppelde data |
| `POST /api/genui/v2/generate` of `/stream` | Nieuwe velden `dataset_id` en `inference` |

`inference` accepteert `retrieval`, `gemma_choice`, `mediapipe`, `gliner` en `gliner_decide`. Een niet-beschikbare optionele backend geeft expliciet `backend_unavailable`; die wordt niet heimelijk vervangen. De bestaande hybride route houdt haar zichtbare lexicale fallback bij ontbrekende Gemma-bestanden.

## GLiNER tegenover Gemma: lokaal gemeten

Er zijn **40 handmatig gelabelde ontwikkelvragen**: 32 UI-vragen en acht vragen waarvoor geen UI nodig is, in Nederlands en Engels. Alle beslisroutes krijgen dezelfde acht componentbeschrijvingen plus `none`. Retrieval gebruikt de bestaande acht kandidaten en een abstentieregel. De compositor en expliciete UI-noun-overrides zijn bij deze vergelijking uitgeschakeld: dit meet de selectieroutes zelf.

De taken zijn door ons opgesteld voor deze applicatie. Dit is een kleine ontwikkelprobe met mogelijke ontwerpersbias, geen onafhankelijke testset of bewijs voor SOTA. Er is één sequentiële run per backend in een vers proces uitgevoerd, batchgrootte één. Het eerste verzoek bevat lazy initialization; daarna volgen unieke vragen zonder exacte querycachehits. Modelkeuze, kandidaatbeschrijvingen, thresholds en apparaatprofiel beïnvloeden de uitslag.

| Route | Ruwe top-1 juist | Juist na afkapregels | UI juist | Niet-UI juist | Volgende calls p50 / p95 | Eerste call |
|---|---:|---:|---:|---:|---:|---:|
| Gemma hybride retrieval | 29/40* | **33/40** | 25/32 | 8/8 | 71,9 / 113,3 ms | 10,3 s |
| Gemma keuze, Python | 32/40 | 18/40 | 10/32 | 8/8 | 68,6 / 102,0 ms | 14,8 s |
| Gemma Decision Maker, LiteRT | **36/40** | 28/40 | 20/32 | 8/8 | 64,6 / 88,1 ms | 4,2 s |
| GLiNER2.5 multi, extractiemodel | 21/40 | 22/40 | 19/32 | 3/8 | 30,4 / 295,0 ms | 46,8 s |
| GLiNER2.5 multi-Decide | 26/40 | 17/40 | 9/32 | 8/8 | 33,0 / 134,5 ms | 25,0 s |

*Retrieval heeft geen `none`-kandidaat en kan vóór abstentie dus geen niet-UI-vraag correct kiezen. Ruwe top-1 is daarom vooral binnen de vier beslisroutes vergelijkbaar. Bij “juist na afkapregels” telt een geweigerde UI-vraag als fout en een geweigerde niet-UI-vraag als goed. Er zijn ook onjuiste geaccepteerde keuzes: hybride 3/28, GLiNER-extractiemodel 10/29; de overige routes accepteren op deze kleine probe alleen juiste keuzes, maar weigeren veel geldige vragen.

Alle CUDA-metingen zijn uitgevoerd op de **hier aangetroffen NVIDIA RTX 2000 Ada Generation Laptop GPU**. MediaPipe draaide op **CPU/XNNPACK**, niet op CUDA. Dit zijn dus geen metingen voor jouw RTX 5070 Ti en geen vergelijking van identieke executiehardware. De p95 bevat ook vroege runtime-initialisatie-effecten na het eerste verzoek. Herhaalde runs op het doelapparaat zijn nodig voor stabiele conclusies over latency.

GLiNER-extractie is aanvullend op zes vragen getest. `verhuur`, `2011` en `per maand` werden in de eenvoudige Nederlandse vraag correct gevonden. Bij de langere editvraag werd “geregistreerde gebruikers” ten onrechte als target gezien, ontbrak de meetwaarde en werd `jaar` gevonden waar `per jaar` het label was. De Engelse `first table` werd gemist. Daarom blijven de spans zichtbaar als onderzoeksoutput en krijgen zij nog geen gezag over het dataplan.

**Keuze voor nu:** hybride retrieval als standaard; Gemma via de echte Decision Maker als eerste kandidaat voor kalibratie; GLiNER als aparte extractie-/classificatiearm. De huidige GLiNER-resultaten bewijzen niet dat de modelfamilie ongeschikt is: de gespecialiseerde classifier en extractievariant verschillen, en beide zijn afhankelijk van schemaformulering en domeinsupervisie.

De native Python-adapter normaliseert similarities; dit zijn geen gekalibreerde kansen. De MediaPipe-route gebruikt daadwerkelijk de [officiële Python Decision Maker](https://developers.google.cn/edge/mediapipe/solutions/decision/decision_maker/python) met een lokaal LiteRT-asset en prior normalization. De [documentatie](https://developers.google.cn/edge/mediapipe/solutions/decision/decision_maker/best-practices) adviseert zelfbeschrijvende opties, schema-prewarm en modelafhankelijke temperatuur. We hebben nog geen domeinkalibratie uitgevoerd. De geïnstalleerde MediaPipe-code maakt `prediction_set` door 90% cumulatieve modelmassa te verzamelen; dat is op zichzelf geen aangetoonde 90%-dekkingsgarantie op onze taken.

GLiNER-modellen zijn afzonderlijk geladen via de officiële `AutoExtractor`: [multilingual extraction](https://huggingface.co/fastino/gliner2.5-multi-v1) en [multilingual Decide](https://huggingface.co/fastino/GLiNER2.5-multi-Decide). Dit is geen MediaPipe-versie van GLiNER-Decide; de docs noemen een andere crossencoderbackend. De resultaten mogen niet aan alle GLiNER-implementaties worden toegeschreven.

## Reproduceren

De bestaande Gemma/PyTorch-omgeving moet aanwezig zijn. De optionele packages staan in geïsoleerde `.cache/genui-*-deps`-mappen; de standaard venv is hiervoor niet bijgewerkt. De setup gebruikt `--no-deps` en leunt dus bewust op die bestaande omgeving. Exacte modelrevisies, bestandchecksums en packageversies staan in `configs/genui_edge_experiments.json`.

```powershell
# Alleen nodig op een nieuwe installatie; deze drie modellen staan hier al lokaal.
.venv/Scripts/python.exe scripts/prepare_genui_experiments.py --backend mediapipe --install-deps
.venv/Scripts/python.exe scripts/prepare_genui_experiments.py --backend gliner --install-deps
.venv/Scripts/python.exe scripts/prepare_genui_experiments.py --backend gliner_decide --install-deps

# Elke opdracht achtereenvolgens in een apart proces uitvoeren.
$env:HF_HUB_OFFLINE = "1"
.venv/Scripts/python.exe scripts/benchmark_genui_decisions.py --backend retrieval
.venv/Scripts/python.exe scripts/benchmark_genui_decisions.py --backend gemma_choice
.venv/Scripts/python.exe scripts/benchmark_genui_decisions.py --backend mediapipe
.venv/Scripts/python.exe scripts/benchmark_genui_decisions.py --backend gliner
.venv/Scripts/python.exe scripts/benchmark_genui_decisions.py --backend gliner_decide
```

De volledige uitkomsten per vraag, versies, hardware, scores en timings staan in `results/genui_decisions_2026_10_20/`. De prompts en handlabels staan in `data/genui/decision_dev.json`. De dataset-snapshot kan met `scripts/prepare_genui_bike_data.py` opnieuw worden gemaakt; het script controleert de SHA-256 van het officiële bronarchief.

## Volgende training op 32 GB RAM / RTX 5070 Ti

Mijn eerste stap is **supervised heads op bevroren Gemma-features**, plus een aparte kalibratieset. De meting suggereert dat terughoudende acceptatie al een groot deel van de gemiste UI-vragen veroorzaakt. Eerst die foutsoort scheiden van verkeerde representaties voorkomt onnodige encodertraining.

1. Verzamel echte workflows met `vraag + vorige spec + dataschema + gewenste minimale patch + data-AST + spans/targets + verduidelijking`. De 731 datarijen zijn echte rekeninput, geen 731 gelabelde taal-/UI-workflows. De 40 ontwikkelvragen zijn ook onvoldoende om kwaliteit van training aan te tonen.
2. Splits op workflow-/templatefamilie in train, development, calibration en test. Houd parafrases, gebruikerssessies en voorbeelden van dezelfde template samen. Zet de huidige probe niet opnieuw neer als onaangeraakte testset na daarop te hebben getuned.
3. Vergelijk een lineaire head en kleine MLP voor multilabel-componentkeuze en create/add/update/remove. Kalibreer per backend op de calibration-set; rapporteer risk–coverage, foutieve acceptatie en taakvoltooiing op de testset.
4. Bij representatiefouten: contrastieve retrievaltraining met moeilijke negatives en Gemma-LoRA. Voor GLiNER: span-/relatielabels en edit-targets superviseren; meet exact én genormaliseerd span-/bindingresultaat.
5. Daarna eventueel een compacte setdecoder met instance-slots, Hungarian matching en typed relatieheads. Vergelijk hem met de huidige compositor bij gelijke renderer en echte datataken. Dat is een zinvollere nieuwe architectuurproef dan meteen een grote generatieve UI-decoder trainen.

Dit is een uitvoeringsvoorstel, geen reeds werkend trainingsprogramma: er is nog geen trainer, automatisch gelogde feedback of getrainde head toegevoegd. De runtimecontracten en controleerbare taakuitvoer staan er nu wel voor klaar.

De [desktop RTX 5070 Ti heeft 16 GB VRAM](https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5070-family/); de [laptopvariant heeft 12 GB](https://www.nvidia.com/en-us/geforce/laptops/50-series/). Bevroren features en kleine heads zijn de eerste praktische kandidaat voor beide. Voor encoder-LoRA begin ik met BF16, korte sequenties, kleine microbatches en gradient accumulation, waarna we werkelijk VRAM meten. Gewone FP16 vermijden we voor Gemma. QLoRA is pas een volgende optie bij een gemeten geheugenprobleem; bij deze kleine tekstencoder hoeft dat niet de eerste stap te zijn. Volledig trainen vanaf nul vraagt vooral veel meer representatieve data en compute dan één thuismachine kan onderbouwen.

## Controle

Gerichte Python-tests controleren selectie, afwijzing, schema's, instance-targeting, atomaire rollback en exacte datasetuitkomsten. Chromium-tests controleren chat, taken, formulieren, switches, mobiele breedte, gekoppelde filters en meerdere grafiekinstanties. De belangrijkste onafhankelijke rekenchecks zijn totaal 2011 = **1.243.103**, totaal 2012 = **2.049.576**, en som van de twaalf maandwaarden gelijk aan het kerncijfer. TypeScript-check en de aparte shadcn-bundel worden eveneens gebouwd.

Uitgevoerd: **74 tests geslaagd**, waaronder drie Chromium-tests; `npm run typecheck:edge`, `npm run build:edge` en `git diff --check` geslaagd. Alle vijf routes zijn daarnaast succesvol via de lokale API aangeroepen. Het setupscript heeft de drie optionele modelbestanden onafhankelijk op SHA-256 gecontroleerd.
