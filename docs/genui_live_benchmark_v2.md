# Uitgebreide GenUI-werkbank: componenten en benchmarks

**Nieuw:** [native ACRE-route en herhaalbare vergelijking](genui_native_acre.md). De werkbank heeft nu een vierde route waarin ACRE de bronstappen uitvoert; de oorspronkelijke drie routes en onderstaande historische metingen blijven beschikbaar.

Open [Live routeproef](http://127.0.0.1:8012/genui/v2?mode=chatlab&lab=live-trial). De uitbreiding biedt **24 scenario’s, vijf componenttypen, zeven datacomposities en vijf bronprofielen**. De bestaande expliciete, observer- en hybride route blijven naast elkaar staan.

## Componenten en echte waarden

| Compositie | Componenten |
|---|---|
| Staafgrafiek | BarChart, één meetwaarde |
| Lijngrafiek | LineChart, één of meerdere uitgelijnde tijdreeksen |
| Tabel | DataTable, zoeken en sorteren |
| Grafiek + tabel | Een passende grafiek plus DataTable |
| Kerncijfers | Metrics, totalen of gewogen jaarberekening |
| Samenvattingskaart | Summary, serverberekende laagste en hoogste groep |
| Dashboard | Metrics, een passende grafiek en DataTable |

De nieuwe lijngrafiek gebruikt een begrensd datacontract en SVG binnen de bestaande shadcn-renderer. Er komt geen gegenereerde code aan te pas. Meerdere reeksen vereisen dezelfde unieke, geordende labels. Categorieën mogen geen lijngrafiek worden; meerdere meetwaarden worden niet in de enkelvoudige staafgrafiek gepropt.

Alle profielen komen uit **dezelfde echte, lokaal vastgelegde UCI Bike Sharing-dataset**, voor 2011 of 2012. Het zijn verschillende datavormen en meetwaarden, geen vijf onafhankelijke externe datasets:

- `monthly`: totale fietsverhuur per maand.
- `users`: casual en registered per maand, twee reeksen.
- `seasons`: verhuur per seizoencode, vier categorische groepen. Codes worden niet stilzwijgend als maanden of zelfbedachte seizoensnamen weergegeven.
- `temperature`: gemiddelde genormaliseerde temperatuur per maand; dit zijn geen graden Celsius.
- `workdays`: gemiddelde verhuur per werkdagtype, twee categorieën.

Kerncijfers worden opnieuw uit de onderliggende dagrecords berekend. Een jaargemiddelde is dus geen ongewogen gemiddelde van twaalf maandgemiddelden. Veranderen van profiel of jaar vereist een bijpassende bron. Bronwaarden, plan, versie en hash worden bij projectie gecontroleerd. De E4B mag alleen de presentatie voorstellen, niet de componentwaarden genereren.

## Drie manieren om te testen

**Componenten los testen · zonder E4B** opent een handmatige bronpreview. Kies profiel, jaar en compositie en klik **Toon bronpreview**. Deze test is nuttig om de renderer en de berekeningen te bekijken zonder afhankelijk te zijn van toolcalling. Hij claimt geen AI-selectie of gebruikskwaliteit.

Voor echte gesprekken kies je een scenario en klik je **Voer volledig scenario uit**. Dit begint een nieuw routegesprek, voert alle stappen uit en toetst daarna de ontwikkelverwachtingen. De losse stapknoppen blijven beschikbaar voor handmatige vervolgvragen. **Controleer scenario** kan een opgeslagen gesprek opnieuw toetsen. Vrij aangepaste gesprekken krijgen geen verzonnen automatisch label.

Voor batchmetingen zijn er vier suites:

- `smoke`: verschillende componenten, bronvormen en geen-UI-gevallen.
- `shapes`: meerdere reeksen, categorieën, temperatuur en profielwissels.
- `robustness`: ander jaar, verkeerde bron, Engelse tekst, gerichte ontkenning, beleefd bedankje met nieuwe opdracht, ontbrekend jaar en verzoeken om verzonnen cijfers.
- `full`: alle 24 ontwikkelscenario’s.

## Wat de benchmark wel en niet bewijst

Per route worden UI-keuze, passende bron, ontbrekende of onnodige UI, onthouding, afgewezen voorstellen, modelcalls, tokens en tijdmetingen bewaard. De gekozen routevolgorde roteert per beurt en de CLI varieert ook de startpositie per scenario/herhaling.

De **waardencontrole** hergroepeert de ruwe snapshot zonder de datasetexecutor, materializer of UI-projector aan te roepen. Zij vergelijkt daadwerkelijke componentwaarden met deze tweede berekening. Dit controleert onder meer chartpunten, tabelcellen, KPI-totalen en extrema in samenvattingskaarten. Correcte waarden zijn niet automatisch een nuttige UI.

Gewone modeltekst wordt niet automatisch op feiten gecontroleerd. Een passende `text`-keuze bewijst dus niet dat de antwoordinhoud juist is. De browser kan de scenario-toets afzonderlijk als JSON downloaden; vrije menselijke beoordelingen blijven in de gespreks-export staan.

De **ontwikkelverwachtingen** zijn door ons samengestelde labels. Ze worden uitsluitend achteraf gebruikt; modelberichten en selectorcontext krijgen deze labels niet. Ze zijn geen onafhankelijke gebruikersbenchmark. Een veilige afwijzing van een ongeldige grafiek is apart zichtbaar en telt niet automatisch als een geslaagde beantwoording. Ook `status: ok` betekent alleen een technisch afgeronde route.

Medianen bevatten ook foutgelopen routes. p95 verschijnt pas vanaf twintig beurten per route en is alleen een beschrijving van deze gemengde ontwikkelset. Herhaalde beurten zijn geen onafhankelijke proefpersonen. Model- en embeddingcaches kunnen warm of koud zijn; trek hieruit geen algemene hardwarevergelijking of gegarandeerde edge-latentie.

## Opnieuw uitvoeren

Met ACRE op poort 8012 en de bestaande E4B-modelserver op 1237:

```powershell
# Alle 24 gesprekken, echte E4B-inference
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --suite full --output results/genui_live_trials/full.json

# Gerichte component-/datavormproef met Gemma-observer
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --cases workdays,temperature --observer gemma --output results/genui_live_trials/gemma_shapes.json

# 70 handmatige bron/jaar/compositie-combinaties, nul modelcalls
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --component-matrix --output results/genui_live_trials/component_matrix.json

# Herhaalde gerichte gesprekken; de startvolgorde wisselt mee
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --cases dashboard,users,negation --repeats 3 --output results/genui_live_trials/repeated.json
```

De CLI bewaart iedere afgeronde beurt, ook als een latere transportaanvraag mislukt. Alle ruwe model-/tool-events, bronbindingen, ontwikkeltoetsingen en foutstatussen blijven in JSON staan. Browserbeoordelingen blijven hiervan gescheiden en kunnen als testbeoordeling worden gemarkeerd.

De bestaande beperking blijft gelden: dit is geen getrainde classifier, geen aangepaste E4B en geen LoRA. De nieuwe scenario’s maken fouten beter zichtbaar en leveren gecontroleerde voorbeelden voor een latere, apart beoordeelde train-/testset.

## Uitgevoerd op 21 oktober 2026

Volledige echte E4B-run: `results/genui_live_trials/expanded_full_2026_10_21.json`. Alle 24 gesprekken zijn uitgevoerd: 43 beurten per route, **129 route-uitvoeringen**.

| Route | Match met ontwikkelverwachting | Waarden correct bij getoonde data-UI | Extra presentatieaanvragen |
|---|---|---|---|
| Expliciet | 25/43 | 18/18 | 0 |
| Observer met regels | 10/43 | 2/2 | 0 |
| Hybride met regels | 10/43 | 2/2 | 31 |

De lage scores zijn bewust niet weggefilterd. E4B slaat vooral bij het neutrale toolprotocol vaak het ophalen van data over; zonder bron kan de observer geen verantwoorde grafiek tonen. Een extra UI-aanvraag repareert die ontbrekende data niet. De expliciete route maakt hier meer passende interfaces, maar mist ook vervolgkeuzes. Alle vijf componenttypen zijn daadwerkelijk via de E4B-route gerenderd. De ontwikkelverwachtingen zijn geen onafhankelijk kwaliteitsonderzoek.

De snellere mediane observerroute voert vaak minder werk uit omdat er geen data zijn opgehaald. De tijden zijn daarom geen bewijs dat een route dezelfde taak sneller afrondt. Dit zijn ontwikkelmetingen met mogelijk koude model-/embeddingcaches en achtergrondchecks; gebruik ze niet als hardwarebenchmark.

Componentmatrix: `results/genui_live_trials/component_matrix_2026_10_21.json`, **70/70 correct**: 64 geldige dataweergaven met correcte waarden, zes verwachte afwijzingen van ongeschikte grafiekvormen. Nul modelcalls. Dit bewijst geen kwaliteit van AI-selectie.

Gerichte echte Gemma-run: `results/genui_live_trials/expanded_gemma_shapes_2026_10_21.json`, werkdagtypen en temperatuur, vier beurten per route. Expliciet 3/4, Gemma-observer 0/4, hybride met Gemma 1/4 ontwikkelmatches; de hybride route deed vier extra aanvragen. De eerste embeddinginitialisatie zit in de tijdmeting. Deze kleine subset laat nog geen voordeel van Gemma zien en is niet rechtstreeks als algemene snelheidsvergelijking te gebruiken.

Implementatievalidatie: **228 relevante tests geslaagd**, frontendtypecheck en productiebuild geslaagd. De tests omvatten corrupte bronwaarden, veranderde componentwaarden, gewogen gemiddelden, meerdere reeksen, profiel-/jaarwissels, geen labellekkage en veilige afwijzingen.

In de browser zijn ook het automatisch doorlopen van het tweestapsscenario dashboard → samenvatting, herladen, opnieuw toetsen, de afwijzing van een categorische lijngrafiek en een dashboardpreview met twee tijdreeksen gecontroleerd. Tabelzoeken op september toont de juiste beide meetwaarden. De sessie en toets staan apart in `results/genui_live_trials/expanded_browser_2026_10_21.json` en `expanded_browser_assessment_2026_10_21.json`; er zijn geen menselijke trainingsbeoordelingen gesimuleerd.
