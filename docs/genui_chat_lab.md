# Chat & replay

Nieuw: [Live routeproef met echte E4B-gesprekken](genui_live_route_trials.md), met expliciete toolcalling, een observer op de antwoordstream en hybride fallback.

Nieuw: [Vier UI-routes op dezelfde bron](genui_presentation_experiments.md), via het tabblad **Vier UI-routes**. Dit vergelijkt vaste tool-UI, regels, werkelijke Gemma-selectie en directe modelcompositie zonder vooraf gekozen UI in de neutrale selectorinput.

Open **http://127.0.0.1:8012/genui/v2?mode=chatlab**, of kies **Chat & replay** in de zijbalk. Dit is een extra werkruimte naast de bestaande GenUI-chat en extractiewerkbank.

## Lokaal model starten

```powershell
./scripts/start_genui_chat.ps1
```

Het script zoekt de bestaande `llama-server` en het gecachete `unsloth/gemma-4-E4B-it-qat-GGUF`-bestand `gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf`. Op de ontwikkelmachine staan die onder `C:/llamacpp/bin` en de Hugging Face-cache `C:/llamacpp/unsloth`. Het model wordt offline geladen; er is geen automatische download. Het venster blijft verborgen. Een passende server die al draait wordt hergebruikt.

Standaard: loopbackpoort **1237**, alias **genui-gemma-e4b**, context 4096, één slot, thinking uit en q8 KV-cache. Er wordt geen bestaande embeddingserver gestopt. Pas indien nodig `-Binary`, `-ModelPath`, `-Port`, `-ContextSize` of `-GpuLayers` aan. Een modelpad met spaties wordt ondersteund.

De ACRE-server leest `ACRE_GENUI_CHAT_URL` (standaard `http://127.0.0.1:1237/v1`) en `ACRE_GENUI_CHAT_MODEL` (standaard `genui-gemma-e4b`). Stel deze vóór het starten van ACRE in bij een ander lokaal endpoint. Het lab accepteert geen endpoint, tools of systeeminstructies uit een clientrequest.

Logs: `.cache/genui-chat-llama.log` en `.cache/genui-chat-llama-error.log`.

## Vier proeven

1. **Kennisvraag · geen UI**: het model geeft uitleg. Er horen geen fictieve grafieken te verschijnen.
2. **Grafiek uit echte data**: het model vraagt UCI-fietsverhuur voor 2011 op. De server berekent de twaalf maandtotalen. Zodra het toolresultaat compleet is, kan de grafiek verschijnen, vóór de afsluitende modeltekst.
3. **Doorzoekbare tabel**: dezelfde bron, maar een tabel voor 2012. Zoek en sorteer in de tabel.
4. **Omzet zonder brondata**: er zijn geen eigen omzetgegevens. Het model kan de vraag-tool gebruiken of een gewone vervolgvraag schrijven. De hybride/outputroute kan een complete, expliciete vervolgvraag omzetten naar een antwoordveld. Dit laatste gebruikt een begrensde vraagregel, geen getrainde classifier. Het bronfragment blijft gelabeld als modelvoorstel.

Voorbeeldknoppen starten met lege gesprekscontext. **Nieuw testgesprek** wist alleen de lokale gespreksweergave. Vrije vervolgvragen via de composer gebruiken recente beurten. Een antwoord in een gegenereerd vraagveld gaat als getypeerde, revisionele actie naar de server; de server levert de gesprekscontext voor de volgende modelbeurt terug.

## Wat de hooks vergelijken

| Hook | Gedrag |
|---|---|
| Alleen input | Bereidt de UI-richting uit de vraag/context voor. Waarden wachten op echte data. |
| Tekstblokken | Observeert maximaal vier begrensde uitvoerblokken en complete vervolgvragen. |
| Tool-events | Reageert op complete resultaten van geregistreerde tools. |
| Input + output + tools | Combineert de drie signalen. |
| Na volledig antwoord | Wacht op `model.end` en projecteert dan de beschikbare toestand. |

Getallen in vrije modeltekst worden geen databron. Een halve toolcall wordt niet uitgevoerd. Een expliciet verzoek om alleen tekst onderdrukt UI. Een geldig toolresultaat hoeft niet automatisch de semantisch beste presentatie te zijn: dat is juist een te evalueren beleidskeuze.

## Gemma, graph en ACRE

**Gedeelde Gemma-embeddings** gebruikt `ENGINE.embeddings()` en dezelfde rolbewuste cache als de bestaande werkbank. Vier patroonbeschrijvingen worden gerangschikt: tekst, grafiek, tabel en verduidelijking. De graph bevat de patroonvoorstellen met cosine-relaties, het verzoek, de bron/toolevidence en de gekozen surface. Semantische nabijheid is geen waarheidsbewijs. De huidige bounds en vraagherkenning zijn expliciete baselines.

De centrale ACRE-beslisengine kiest uit de op dat moment toegestane interacties. Dataweergaven worden uitsluitend opgebouwd uit het bestaande, gevalideerde dataset-executorresultaat met datasetversie en resultaathash. Dit is dezelfde UCI-snapshot en berekening als in de bestaande GenUI-playground.

Een native ACRE-run volgt de presentatieflow. Een open vraag geeft `WAITING_FOR_USER`; antwoorden beëindigt die presentatiebeurt en start via de chatadapter een nieuwe beurt. Native annuleren en de knop **Stop chat** sluiten de workflow. `VERIFIED_SUCCESS` betekent voltooiing van deze flow, geen onafhankelijke verificatie van de bronwaarheid. Gemma Choice/LiteRT en GLiNER worden in dit chatlab niet automatisch aangeroepen; hun bestaande routes blijven in de andere werkruimten beschikbaar.

Er is nog geen getrainde interactieclassifier of hidden-state-probe. De standaard llama.cpp `/chat/completions`-API exposeert geen interne modelrepresentaties. `/catalog` meldt deze beperking expliciet; er wordt geen hidden-state-resultaat gesimuleerd.

## Replay

Kies **Replay & vergelijking** en **Vergelijk vijf hooks**, of klik bij een live resultaat **Vergelijk deze beurt**. De negen meegeleverde gevallen zijn gecontroleerde fixtures, waaronder negatie, een onvolledige toolcall, bedragen zonder databron en een vraag uit gewone modeltekst. Hun klok is illustratief.

Een live replay gebruikt de opgeslagen input-, tekstblok-, toolresultaat- en einde-events. Er wordt geen nieuw LLM-antwoord gegenereerd en de tools worden niet opnieuw uitgevoerd. Bij Gemma-replay worden wel embeddings berekend of uit de gedeelde cache gelezen.

`first_ui_at_ms` bij replay is het eerste geschikte tijdstip op de bron-eventklok, naast werkelijk gemeten `projection_compute_ms`. Het is een counterfactual op dezelfde gebeurtenissen, geen voorspelling van vijf nieuwe end-to-end generaties. Bij live chat is `first_ui_at_ms` het werkelijke server-emissietijdstip; `trigger_at_ms` blijft apart in de UI-update staan. Ook het eerste modelevent, de eerste prozetekst en de totale doorlooptijd worden opgeslagen. Dit zijn servermetingen, geen browser-paintmetingen.

Volledige beurten, source-events, graph en native snapshots staan lokaal in `.cache/genui-chat.sqlite3`. Herladen opent de laatst bekeken beurt. Bij serverstart worden native snapshots hersteld; een door de serverherstart afgebroken generatie wordt geannuleerd. Er wordt geen oud modelantwoord opnieuw gegenereerd. Actie-ID plus verwachte revisie maken antwoorden idempotent en voorkomen verouderde inzendingen.

## Evaluatie uitvoeren

```powershell
$env:PYTHONPATH = 'src;.'
.venv/Scripts/python.exe scripts/benchmark_genui_chat.py --routing rules --output results/genui_chat/replay_rules.json
.venv/Scripts/python.exe scripts/benchmark_genui_chat.py --routing gemma --output results/genui_chat/replay_gemma.json
.venv/Scripts/python.exe scripts/audit_genui_chat.py --output results/genui_chat/live_smoke.json
.venv/Scripts/python.exe -m pytest tests/test_genui_chat.py -q
```

De fixturelabels zijn door de implementatie samengestelde ontwikkelgevallen. Ze zijn geen onafhankelijke SOTA-benchmark. Live beurten hebben nog geen menselijke geschiktheidsannotatie en tonen daarom **Geen label** in de vergelijking.

Op 21 oktober 2026 zijn live browserproeven uitgevoerd met het lokaal gecachete E4B-model en echte Gemma-embeddings: grafiek, tekst zonder UI, vervolgvraag uit modeltekst, een revisioneel UI-antwoord, hervatten naar een echte tabel en zoeken in die tabel. Replay is getest op een opgenomen modelbeurt en met de Gemma-route. Een afzonderlijke warme API-rookproef mat voor de grafiek circa 1,08 s tot server-UI-emissie en 2,67 s tot het volledige antwoord. Zie `results/genui_chat/live_smoke_2026_10_21.json`; deze losse cachegevoelige observaties zijn geen prestatiegarantie.

De gerichte chat-, review-, planner-, runtime- en publieke API-regressies omvatten 136 geslaagde tests. De frontend-typecheck en productiebuild slagen.

## Grenzen en volgende experimenten

Eén tool per beurt, maximaal twee modelaanvragen, maximaal 768 antwoordtokens per aanvraag en een begrensd tekst-/gespreksvenster. Beschikbaar: maandtotalen fietsverhuur in 2011/2012 en een gerichte vraag. Algemene documentextractie blijft in de extractiewerkbank. Tabellen zijn doorzoekbaar/sorteerbaar; de chatgrafiek toont de vastgelegde data. Brede datasetkeuze, chatgrafiekfilters, externe acties en PDF/OCR zijn nog uitbreidingen.

Eerst beoordeelde echte gesprekken en negatieve UI-gevallen verzamelen; daarna een kleine classifier op Gemma-features vergelijken met de huidige regels. Een probe op interne LLM-lagen vraagt afzonderlijke instrumentatie van de lokale inference-engine en een eigen train-/kalibratie-/testsplit.

Technische basis: lokale [llama.cpp-server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server), het genoemde [Unsloth GGUF-model](https://huggingface.co/unsloth/gemma-4-E4B-it-qat-GGUF), de bestaande ACRE-componentcontracten en shadcn-renderer. `acre.chat/1` is ons interne eventcontract; het claimt geen AG-UI- of A2UI-compatibiliteit.
