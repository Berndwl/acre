# GenUI Edge: shadcn chat-playground

De lokale LLM-koppeling en vergelijking van input-, output- en toolhooks staan in [Chat & replay](genui_chat_lab.md), beschikbaar op `/genui/v2?mode=chatlab`.

De uitbreidingen met compositie, echte databindings, vijf modelroutes en de GLiNER/Gemma-vergelijking staan in [de implementatie en meetresultaten](genui_edge_implementation_2026_10_20.md). De onderstaande tekst beschrijft de oorspronkelijke v2-basis.

Het vervolgonderzoek met actuele ML-kandidaten, echte data en lokale experimenten staat in [Naar een sterke GenUI-runtime op edge](genui_sota_research_2026_10_20.md).

De nieuwe versie staat op `/genui/v2`. Vanuit `/genui` staat rechtsboven een link naar GenUI Edge. De oorspronkelijke componentrenderer blijft apart beschikbaar.

Deze versie bouwt de principes van [OpenUI](https://github.com/thesysdev/openui) na: een toegestane componentbibliotheek, getypeerde contracten, gestructureerde UI-uitvoer, incrementele rendering en UI in het gesprek. De selectie gebeurt lokaal met embeddings en lexicale signalen. Er is geen generatieve LLM nodig in het UI-pad.

## Proberen

Start de bestaande API. Voor gebruikers die direct een warme Gemma willen, zet de optionele startup-warmup aan:

```powershell
$env:ACRE_GENUI_EDGE_PREWARM = "1"
.venv/Scripts/python.exe -m uvicorn src.acre.developer_platform.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/genui/v2`. De warmup vindt tijdens de serverstart plaats; de eerste bezoeker hoeft het model dan niet te laden. Zonder deze instelling wordt Gemma bij de eerste hybride vraag geladen. Bij ontbrekende lokale modelbestanden blijft lexicale selectie beschikbaar, met een zichtbare melding.

Voorbeelden:

```text
Toon kerncijfers en een grafiek van de omzet per maand
Voeg een tabel met bestellingen toe
Verwijder de tabel
Zet ze naast elkaar

Maak takenlijst: Onderzoek, Ontwerp, Test
Voeg grafiek toe: Jan=12, Feb=18, Mar=24
Wijzig grafiek "Nieuwe omzet": Jan=40, Feb=60

Toon tabel:
Naam | Status
Noor | Actief
Milan | Nieuw
```

Er zijn vier startvoorbeelden met een voorgestelde vervolgvraag. Taken, switches, tabelzoeken en sorteren zijn interactief. Formulieren tonen de ingevulde waarden na lokaal bewaren. Prijskeuzes zijn demonstraties en sluiten geen abonnement af. Componentwaarden blijven behouden wanneer onderdelen worden toegevoegd, gewijzigd of verwijderd. De wireframeknop toont dezelfde UI-structuur zonder invulbare controls. De inspector toont de structuur, kandidaten, modelstatus, fallback en werkelijk gemeten backendtijd.

## Pipeline

```mermaid
flowchart LR
  A[Tekst + vorige UI] --> B[Clausules]
  B --> C[Lexicale retrieval + Gemma query-embedding]
  D[shadcn-patrooncatalogus] --> E[Voorberekende documentembeddings]
  E --> C
  C --> F[Selectie of verduidelijking]
  F --> G[Expliciete waarden + getypeerd wireframe]
  G --> H[Pydantic-validatie]
  H --> I[NDJSON: bericht, layout, blokken]
  I --> J[React + shadcn renderer]
```

`edge/catalog.py` definieert acht patroonbeschrijvingen. `edge/contracts.py` definieert de toegestane properties per patroon met een discriminated union. `edge/engine.py` combineert lexicale overlap met cosinusscores. Eén querybatch bevat alle clausules; de documentmatrix blijft in het geheugen. Een begrensde LRU-cache bewaart maximaal 256 queryresultaten. Een providerfout zet 30 seconden backoff aan, zodat opeenvolgende vragen het ontbrekende model niet steeds opnieuw proberen.

Zonder lexicale match moet een semantische match zowel de minimumscore als een minimale afstand tot de tweede kandidaat halen. Anders volgt verduidelijking en blijft de vorige UI behouden. De drempels zijn voorlopige heuristieken, geen gekalibreerde waarschijnlijkheden. In de eerste rooktest werden begroetingen en kennisvragen onterecht aan een component gekoppeld; de margeregel voorkomt die specifieke regressies.

Expliciete `label=waarde`-paren, taken na een dubbele punt en eenvoudige pipe-tabellen kunnen uit de invoer worden gehaald. Voor productintegraties ondersteunt de API ook volledig getypeerde `data`. Andere demonstratiewaarden worden zichtbaar als voorbeelddata gemarkeerd. De extractie is beperkt; dit is geen algemene natuurlijke-taalparser voor willekeurige datasets.

## Echte shadcn-componenten

De nieuwe renderer importeert uitsluitend de nieuwe componenten in `web/frontend/edge/ui/`, afkomstig uit de officiële [shadcn-registry](https://ui.shadcn.com/docs/components): Button, Card, Badge, Input, Label, Textarea, Checkbox, Switch, Separator, Table, Tabs, Alert en Progress. De MIT-licentie staat naast de bronbestanden. Alleen importpaden zijn aangepast voor deze repository.

De acht patronen zijn Metrics, DataTable, BarChart, Tasks, Form, Settings, Pricing en Summary. Het staafdiagram gebruikt shadcn Progress; er is geen aanvullende chartbibliotheek geladen. Het zijn eigen composities van shadcn-primitives, geen imports van de bestaande Bencho/ACRE-componenten. De bundel en CSS zijn apart gebouwd en in de repository opgenomen, zodat productie geen Node-runtime nodig heeft.

```powershell
cd src/acre/reference_app/web/frontend
npm ci
npm run typecheck:edge
npm run build:edge
```

De officiële broncomponenten opnieuw ophalen kan met `scripts/sync_edge_shadcn.py`. Dat vereist internet. Bouwen en de playground gebruiken vereisen geen CDN.

## Gemma en edge-uitvoering

Deze versie gebruikt de bestaande lokale `EmbeddingGemma2Embeddings`-adapter via de GenUI-provider. Het model is `google/embeddinggemma-2`, met 256 dimensies, de native `QUERY`/`DOCUMENT`-rollen en L2-normalisatie. De adapter laadt uitsluitend reeds aanwezige lokale modelbestanden. Zie ook [de bestaande Gemma-documentatie](architecture/embeddinggemma2.md).

De nieuwe catalogus krijgt eigen embeddings: oude componentvectoren beschrijven andere componenten en zijn daarvoor niet geschikt. Het indexmanifest bevat de catalogusfingerprint, providernamespace en componentvolgorde. Een gewijzigde catalogus of provider kan de oude matrix niet stilzwijgend hergebruiken.

```powershell
.venv/Scripts/python.exe scripts/precompute_edge_catalog.py
```

Dit commando berekent en bewaart de documentmatrix. Het vervangt de startup-warmup niet: een nieuw serverproces moet de modelgewichten nog steeds laden voor query-inference.

De huidige uitvoering is **een lokale Python-service op het edge-apparaat**, met rendering in de browser. Browser-only WebGPU-inference is nog niet geïmplementeerd. Er worden geen prompts naar een externe chat- of embeddingdienst verstuurd door deze route.

## API en een optionele chat-LLM

| Route | Doel |
|---|---|
| `GET /api/genui/v2/catalog` | Patroonbeschrijvingen, primitives, voorbeelden, fingerprint |
| `GET /api/genui/v2/schema` | JSON Schema, toegestane bibliotheek, instructies en `render_ui`-toolcontract |
| `POST /api/genui/v2/generate` | Volledig gevalideerd resultaat |
| `POST /api/genui/v2/stream` | NDJSON-events: start, message, layout, block, done |

```json
{
  "prompt": "Toon een tabel",
  "retrieval": "hybrid",
  "data": {
    "DataTable": {
      "component": "DataTable",
      "columns": ["Naam", "Status"],
      "rows": [["Noor", "Actief"]]
    }
  }
}
```

Een vervolgvraag stuurt de meest recente `spec` mee als `previous`. Die structuur bevat ook de lokaal gewijzigde checkbox- en switchwaarden. De server houdt geen gesprekssessie bij.

Een chat-LLM kan later onafhankelijk proza streamen en een UI-tool aanroepen. De voorkeur is dat de tool een taakomschrijving en geverifieerde data aan deze pipeline geeft. Een alternatieve integratie kan het geëxporteerde `render_ui`-schema gebruiken, maar moet de output opnieuw als `UISpec` valideren. Chattekst hoeft de componentrendering dan niet te blokkeren. In deze versie zijn de antwoordzinnen deterministisch; er is nog geen chat-LLM aangesloten.

Dit protocol heet `acre.ui/1` en is bewust een eigen datarepresentatie. Het is geen OpenUI Lang-parser en claimt geen OpenUI-wirecompatibiliteit. De NDJSON-stream levert volledige gevalideerde blokken na retrieval, geen gedeeltelijk gedecodeerde LLM-tokens. Dat onderscheid maakt de lokale route klein en voorspelbaar.

## Onderzoek en volgende technische stappen

De bronnen hieronder onderbouwen de richting; er is geen claim dat dit prototype zelf SOTA is.

1. **Getypeerde componentbibliotheek als grens.** [OpenUI component definitions](https://www.openui.com/docs/openui-lang/defining-components) koppelt componentdefinities aan schema's en rendering. Hier krijgt de retriever dezelfde begrensde rol: hij selecteert toegestane patronen; hij schrijft geen uitvoerbare JSX. Een volgende uitbreiding kan een echte geneste layoutboom met slots en constraints toevoegen.
2. **Kleine vectoren en gefaseerde retrieval.** [Matryoshka Representation Learning](https://arxiv.org/abs/2205.13147) beschrijft representaties met bruikbare prefixes van verschillende dimensies. Dat past bij de [Gemma 2-modelkaart](https://huggingface.co/google/embeddinggemma-2). De huidige 256d-matrix is ruim voldoende voor acht patronen. Dimensies verkleinen versnelt vooral vectorvergelijking en opslag; het maakt de encoder-forwardpass niet automatisch evenredig sneller. Pas bij een grote catalogus heeft een 128d-shortlist gevolgd door 256d/768d-herordening zin.
3. **Een geleerde router vóór een generatieve fallback.** [RouteLLM](https://arxiv.org/abs/2406.18665) onderzoekt leren routeren tussen modellen op basis van voorkeurdata. Voor deze toepassing is een mogelijke afgeleide een kleine multilabel-classificatiekop op Gemma-embeddings: component-ID's, add/remove/update en layoutslots. Daarvoor zijn gelabelde UI-vragen en een aparte evaluatieset nodig; dit model is hier nog niet getraind. Een extra generatieve transformer is niet vanzelfsprekend nodig voor deze begrensde taak.
4. **Alleen escaleren bij aantoonbare noodzaak.** [FrugalGPT](https://arxiv.org/abs/2305.05176) onderzoekt modelcascades met een kosten/kwaliteitsafweging. Een toepasbare afgeleide is: goedkope retrieval → eventueel kleine reranker → verduidelijking of een losse LLM-taalinterpretatie. Die LLM mag uitsluitend een begrensd intent-/datacontract leveren. Onze huidige scoremarge is een eerste heuristiek; echte activatie vereist kalibratie op meertalige, onduidelijke en negatieve voorbeelden.
5. **Browser-only als afzonderlijk modelprofiel.** De [ONNX-versie van EmbeddingGemma 300M](https://huggingface.co/onnx-community/embeddinggemma-300m-ONNX/blob/main/README.md) ondersteunt een Transformers.js-route. Dit is een ander model dan de huidige Gemma 2-provider. Voor zo'n profiel moeten alle documentvectoren opnieuw worden berekend en moeten downloadgrootte, cold start, WASM/WebGPU-ondersteuning en hardwarelatency worden gemeten. Gemma 2- en 300M-vectoren mogen niet gemengd worden.

De meest zinvolle vervolgstap is meer composities en data-/layoutslots toevoegen met een onafhankelijke kwaliteitsset. Pas daarna een classifier of reranker trainen; anders wordt een nieuw model vooral een ingewikkeldere manier om dezelfde beperkte templates te kiezen.

## Verificatie en metingen

```powershell
.venv/Scripts/python.exe -m pytest tests/test_genui_edge.py tests/test_genui_edge_browser.py tests/test_genui_catalog_index.py -q
.venv/Scripts/python.exe scripts/benchmark_genui_edge.py
```

De browsertests gebruiken echt Chromium en controleren chat, acties, eigen data, toevoegingen/verwijderingen, wireframes, inspector, formulieren en mobiele layout. De contracttests controleren onder andere onbekende componenten, extra uitvoerbare props, ongeldige tabellen, non-finite waarden, modelrollen, cache-isolatie en fallback.

De lokale rooktest van 28 handgeschreven vragen staat in `results/genui_edge/audit.json`. Na aanscherping van abstentie waren alle 28 componentsets zoals verwacht. Dit is een regressieset die tijdens ontwikkeling is gebruikt, geen onafhankelijke kwaliteitsbenchmark. In die run: koude start circa 22,3 seconden, warme backendmediaan circa 70,6 ms, p95 circa 115,3 ms en querycachemediaan circa 0,1 ms. Deze tijden zijn exclusief HTTP, browserrendering en eventuele toekomstige chat-LLM. De eerdere run met twee foutieve selecties blijft bewaard als `audit_initial.json`.

## Grenzen van deze versie

Er zijn acht patrooncontracten en twee layouts, met hoogstens één instantie per patroontype. De selectie werkt per eenvoudige clausule, zonder algemene discourse- of coreferentieparser. Samenvattingen tonen aangeleverde tekst; ze voeren geen inhoudelijke samenvatting uit. De demo is geen volledige shadcn-catalogus, geen algemene UI-codegenerator en nog geen browser-only inferentieruntime. Formulierdata en keuzes zijn sessielokaal en worden bij een paginavernieuwing niet hersteld.

## Extractiewerkbank

Nieuw: `/genui/v2?mode=review` voor brongebonden productextractie, gerichte keuzevragen, opgeslagen menselijke correcties en JSON-/trainingsrecordexport. Zie [gebruik en protocol](genui_extraction_review.md).
