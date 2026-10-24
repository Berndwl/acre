# Vier UI-routes op dezelfde bron

Open **http://127.0.0.1:8012/genui/v2?mode=chatlab&lab=experiments**, of kies **Chat & replay → Vier UI-routes**.

Deze proef is opgezet om vast te stellen wat een aparte UI-selector toevoegt aan een vaste toolweergave. De bestaande live chat en hookreplay blijven beschikbaar.

## Varianten en meetgrens

| Variant | Beslissing | Invoer | Nieuwe generatieve modelaanvragen |
|---|---|---|---|
| A: vaste tool-UI | Behoudt de al gekozen bronweergave | Bestaande tool-UI | 0 |
| B: regels | Kiest tekst, grafiek, tabel, beide of verduidelijking | Laatste vraag en neutrale bron | 0 |
| C: Gemma | Hoogste cosine-ranking kiest werkelijk het patroon | Vraag, geschiedenis en neutrale datastructuur | 0; wel encoderwerk |
| D: directe generatie | Genereert een beperkte UI-specificatie | Exact dezelfde context als C | 1 lokale E4B-aanvraag |

De proef **begint nadat de bron beschikbaar is**. A krijgt geen kunstmatige extra modelkosten toegerekend. Kosten van een eerdere tool-/viewkeuze vallen buiten de variantmeting. Bij scenario's kun je A vooraf op tabel of grafiek zetten; die keuze is configuratie, geen afleiding uit het ontwikkellabel. Bij een opgenomen chatbeurt behoudt A de oorspronkelijke weergave. A is een vaste presentatietemplate, geen complete benchmark van alle mogelijke toolcallingstrategieën.

De werkelijke selectie- en validatietijden, nieuwe modelaanvragen, tokengebruik indien beschikbaar, embeddingcachehits, fouten en afwijzingen worden opgeslagen. Bronvoorbereiding wordt apart gemeten. Er worden geen browser-painttijd, menselijke taakduur of p95 uit twaalf voorbeelden geclaimd.

## Zelf testen

1. Kies **Trend tonen** en laat **Vaste toolweergave → Tabel** staan. Klik **Vergelijk vier UI-routes**. A houdt de tabel; de andere varianten moeten zelfstandig een passende keuze maken.
2. Open per kaart **Bekijk gekozen interface**. Data komt uit dezelfde echte UCI-fietsverhuursnapshot. Tabellen ondersteunen zoeken en sorteren.
3. Kies **Patroon én exacte cijfers**. De selector kan een grafiek en een tabel samen voorstellen. D kiest componenten en layout met begrensde JSON-generatie.
4. Kies **Andere vraag bij beschikbare data** of **Bedankje na analyse**. De aanwezigheid van brondata is geen reden om altijd UI te tonen.
5. Kies **Omzetbron ontbreekt**. Een verzonnen grafiek wordt geweigerd; een passende vervolgvraag kan wel.
6. Verander uitsluitend de opdracht bij dezelfde bron. Het bron-ID blijft gelijk. Omdat de geschiktheid van jouw aangepaste opdracht niet vooraf is beoordeeld, verdwijnt het automatische ontwikkellabel.
7. **Gebruik laatste chatbeurt als bron** onderzoekt een bestaande chatbeurt. Lege opdracht behoudt de oorspronkelijke vraag. De oude tool-UI wordt uitsluitend aan A gegeven.

Met **Lokale LLM-variant uitvoeren** kun je D overslaan. Als een model niet beschikbaar is, blijft dat zichtbaar bij die variant; andere varianten blijven beoordeelbaar. Er is geen stille terugval naar regels.

## Geen presentatiehint in neutrale data

De server reconstrueert de maandtotalen uit het geregistreerde dataplan en controleert datasetversie en resultaathash. Afwijkende bronversies worden afgewezen. De neutrale snapshot bevat kolommen, rijen, binding en provenance; geen `view`, `mode`, `component`, vooraf gebouwde UI of ontwikkellabel. Aparte selectiecontext bevat de vraag, geschiedenis, kolomtypen, beschikbaarheid en aantal rijen.

C en D ontvangen dezelfde selectiecontext. De inhoud van `accepted_modes` wordt pas na de selectie voor de ontwikkelbeoordeling gebruikt. Tests controleren dat het omzetten van de oude tool-UI van tabel naar grafiek de neutrale bron en selectorinput niet verandert. Tests controleren ook dat het veranderen van Gemma's ranking de uiteindelijke component daadwerkelijk verandert.

Het prototype ondersteunt uitsluitend één snapshot met UCI-maandtotalen van `cnt`. Het is nog geen algemene multi-tool-/documentbenchmark. De snapshot wordt voorbereid voordat de varianten worden getimed.

## Compositie, binding en ACRE

D genereert `mode`, `layout`, maximaal twee toegestane componentnamen en eventueel één verduidelijkingsvraag. De llama.cpp JSON-decoder krijgt een schema met afzonderlijke branches voor tekst, data en verduidelijking. Het model kan geen nieuwe cijfers, HTML, code, URL of handler meegeven. Componenten krijgen hun waarden en bindings van de server.

Alle varianten gaan door hetzelfde Pydantic-contract, dezelfde broncontrole en de centrale ACRE-beslisengine. De graph legt bron-ID, voorstel, cosine-relaties en besluit vast. ACRE bewaakt hier uitvoerbaarheid; de selector levert de voorkeur. Dit is geen geleerde ACRE-policy. Een uitvoerbare maar onhandige UI kan daarom nog steeds een slechte beoordeling krijgen.

Een ontbrekende bron plus een grafiekvoorstel levert `rejected` op, geen gefingeerde data of verborgen vervangende interface. Kosten van afgewezen en foutgelopen varianten blijven zichtbaar. Er is nog geen getrainde classifier of hidden-state-probe.

## Beoordelingen en opslag

Je kunt een uitgevoerde variant **Nuttig**, **Overbodig** of **Verkeerd** noemen en een notitie toevoegen. Die beoordelingen staan los van ontwikkellabels. Menselijke beoordelingen zijn zelf opgegeven reviewdata, geen onafhankelijk bewezen ground truth. Bij browserautomatisering kan **Markeer als testbeoordeling** worden aangevinkt; die records krijgen `AGENT_TEST_NOT_HUMAN_LABEL` en moeten buiten menselijke trainingslabels blijven.

Proeven en beoordelingen staan in `.cache/genui-experiments.sqlite3`. UUID-acties en verwachte revisies ondersteunen veilige retries en conflictdetectie. **Download proef + beoordelingen** exporteert de snapshot, context, voorstellen, meetgegevens en beoordelingen als JSON. Herladen herstelt de laatst geopende proef. Er worden daardoor geen modellen of bron-tools opnieuw aangeroepen.

## Eerste echte ontwikkelproef, 21 oktober 2026

Uitgevoerd op dezelfde lokale E4B-server en met echte `google/embeddinggemma-2`-embeddings. Twaalf zelf samengestelde scenario's, één uitvoering per scenario, roterende variantvolgorde en mogelijk warme caches:

| Variant | Passend bij ontwikkellabel | Technisch geldige resultaten | Mediaan selectie + validatie |
|---|---|---|---|
| A: vaste tabel | 5/12 | 12/12 | 0,43 ms |
| B: regels | 12/12 | 12/12 | 0,35 ms |
| C: Gemma-ranking | 6/12 | 11/12 | 106,83 ms |
| D: E4B JSON-compositie | 11/12 | 12/12 | 1.242,35 ms |

Dit is **geen onafhankelijke kwaliteitsbenchmark**. De regels en scenario's zijn in dezelfde ontwikkelronde opgesteld. A vergelijkt een vaste tabel, niet een taalmodel dat zijn tool-/viewkeuze opnieuw mag aanpassen. De mediaan mengt verschillende scenario's; p95 is bij dit kleine aantal niet gerapporteerd. Exacte cache- en tokengegevens staan per aanvraag in het rapport.

De losse Gemma-ranking koos onder meer onnodige UI bij een kennisvraag, een bedankje en expliciet geen UI. Bij de ontbrekende omzetbron stelde zij een dataweergave voor die de broncontrole blokkeerde. D koos bij het bedankje ook onnodig beide componenten. Dit zijn nuttige fouten voor een volgende evaluatie; de bestaande scores worden niet achteraf weggepoetst.

Rapport: `results/genui_presentations/paired_2026_10_21.json`. Eerst echte, apart beoordeelde gesprekken en negatieve UI-voorbeelden verzamelen, een onafhankelijke testsplit vastzetten en vervolgens een kleine classifier of betere featurecombinatie vergelijken. De huidige uitkomst rechtvaardigt nog niet dat Gemma de standaardregels vervangt.

## Opnieuw meten

Start de bestaande modelserver zo nodig met `./scripts/start_genui_chat.ps1`. Met de ACRE-server op poort 8012:

```powershell
.venv/Scripts/python.exe scripts/benchmark_genui_presentations.py --output results/genui_presentations/paired.json
.venv/Scripts/python.exe scripts/benchmark_genui_presentations.py --cases trend,both,missing --repeats 2 --explicit-view chart --output results/genui_presentations/subset.json
.venv/Scripts/python.exe scripts/benchmark_genui_presentations.py --skip-llm --output results/genui_presentations/without_llm.json
$env:PYTHONPATH = 'src;.'
.venv/Scripts/python.exe -m pytest tests/test_genui_presentations.py tests/test_genui_chat.py -q
```

De benchmark doet echte nieuwe selector-/modelaanvragen; dit is geen eventreplay. `--repeats` is begrensd tot twintig. De procedure bewaart ook afwijzingen en geeft bij minder dan twintig samples geen p95. Grotere aantallen op dezelfde eenvoudige voorbeelden maken de kwaliteitsset niet onafhankelijker.
