# GenUI met native ACRE-uitvoering

Open [Chat & replay → Live routeproef](http://127.0.0.1:8012/genui/v2?mode=chatlab&lab=live-trial). Start **Nieuw routegesprek**, kies bij **Routes** voor **Alleen ACRE + GenUI** of **Alle vier vergelijken**, kies een testgesprek en klik **Voer volledig scenario uit**. Oude opgeslagen gesprekken behouden hun oorspronkelijke routes.

## Verantwoordelijkheden

```text
Gebruikersvraag
  → begrensde UCI-requestadapter (bronprofiel, jaar, ontbrekende informatie)
  → DeveloperPlatformRuntime.create_run, MANAGED / EXPLICIT / NO_MODEL
      → genui.uci.read
      → genui.uci.verify (argumentbinding uit de geobserveerde runstaat)
  → gecontroleerde bron
  → GenUI-presentatieselectie (regels of bestaande experimentele Gemma-ranking)
  → shadcn-renderer
  → E4B kiest een uitlegtemplate zonder tools; server vult gecontroleerde feiten in
```

Dit gebruikt de bestaande native ACRE-runtime: `_advance`, `_prepare`, de executorregistry, geobserveerde staat en evidence. Het gebruikt geen `start_workflow`-wrapper en wacht niet op een E4B-toolcall. De bestaande drie modelgestuurde routes zijn ongewijzigde vergelijkingsroutes.

`live_acre.py` registreert twee lokale read-only capabilities. De eerste leest de echte, bevroren UCI-snapshot. De tweede herberekent de bron en controleert waarden, bindingsplan, metadata, datasetversie en inhoudshash. Alleen `genui.verified_source` uit een geslaagde run mag naar de renderer. Een executor- of verificatiefout levert geen data-interface op. Dit is verificatie tegen de lokale snapshot; geen onafhankelijke externe waarheidstoets. De bestaande runtime behandelt een read-resultaat als observatie. De extra expliciete verificatiecapability voorkomt dat alleen geslaagde uitvoering als inhoudscontrole wordt gepresenteerd.

Bij gelijk jaar/profiel wordt de bron opnieuw gecontroleerd zonder een nieuwe lees-capability. Een jaar- of profielwisseling vereist opnieuw ophalen. Een afgekapt chatantwoord maakt eerder gecontroleerde brondata niet onbruikbaar. Het gesprek bewaart per beurt de volledige native runsnapshot, acties en trace in de bestaande SQLite-opslag. Na een herstart is die snapshot beschikbaar in de proefexport; de algemene runtime-runregistry zelf blijft geheugenopslag. Een vervolg maakt een nieuwe native run met de gecontroleerde context, geen doorlopend Goal-object.

## Begrenzingen

De requestadapter is een transparante domeinregelset, geen nieuw model of universele intentparser. Hij leest geen scenariolabels of modelproza. Ondersteund zijn de vijf UCI-profielen en één jaar (2011 of 2012) per bron. Een ontbrekend of ongeldig jaar, onbekende bron, meerdere expliciete profielen of niet-ondersteunde tijdkorrel leidt tot een native `WAITING_FOR_USER`-vraag zonder modelcall of data-uitvoering. Een kort jaarantwoord kan de oorspronkelijke vraag aanvullen. Bij een ambigue presentatie op een geldige bron is een tabel de expliciete productstandaard; bij een ongeldige grafiekvorm volgt een verduidelijkingsvraag.

ACRE gebruikt hier `EXPLICIT` capability-scope en een aangeleverd, begrensd plan. Dit is geen demonstratie van autonome capability discovery of open-domein planning. Leesfouten stoppen de run; er is geen automatische retry of nieuwe reparatiepolicy toegevoegd. De presentatie kan nog de bestaande Gemma-ranking gebruiken; de meetreeks hieronder gebruikt regels. GLiNER, transformerprobes, LoRA en nieuwe embeddings zijn niet toegevoegd.

Bij een gecontroleerde databron kiest E4B alleen `overview`, `extrema` of `metrics` via een JSON-schema. De server vult de toelichting uit dezelfde gecontroleerde berekeningen als de componenten (`live_narrative.py`). Modelproza, modelcijfers en gedeeltelijke JSON worden niet als tekst getoond. Een ongeldig maar volledig antwoord valt terug op een brongebonden overzicht; de afwijzing en ruwe modeloutput blijven zichtbaar in de trace. De toelichting heeft provenance `SOURCE_BOUND_NARRATIVE`. Vrije kennisvragen zonder databron blijven gewone, niet op feiten geverifieerde chat. Een afgekapt modelantwoord telt als fout in de end-to-end beoordeling, ook als de interface correct is. `data_status` en de native trace maken dat verschil zichtbaar. UI-latentie meet serverprojectie, niet browserpaint.

## Zelf herhalen

Gebruik bijvoorbeeld **Dashboard → samenvatting**, **Ander jaar vereist nieuwe bron**, **Eerst het jaar vragen** en **Ontbrekende omzetbron**. Bij het ontbrekende jaar kun je ook zelf `2012` antwoorden. Open **Stream, bron, observer & ACRE** voor `acre.snapshot.trace`; let op `ACTION_PREPARED`, `ACTION_EXECUTION_STARTED`, `STATE_OBSERVED` en `RUN_COMPLETED`. Een bronhergebruikbeurt heeft alleen `genui.uci.verify` als actie.

```powershell
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --suite full --routes acre --output results/genui_live_trials/native_acre_repeat.json
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --cases dashboard,year_switch,missing --routes explicit,observer,adaptive,acre --output results/genui_live_trials/native_acre_paired_repeat.json
.venv/Scripts/python.exe -m pytest tests/test_genui_native_acre.py tests/test_genui_live_trials.py tests/test_genui_live_expansion.py tests/test_genui_chat.py tests/test_genui_presentations.py tests/test_genui_edge_planner.py tests/test_developer_platform_v01.py -q
```

Bij een onderbroken bestandsexport kun je `--resume` toevoegen met dezelfde uitvoerlocatie, routes en observer. Rapportvervanging is atomair en herhaalt kort bij een Windows-bestandslock.

Zonder `--routes` draait de benchmark alle vier de routes. Routekeuze en uitvoervolgorde blijven vast binnen een gesprek. Opgeslagen actie-IDs voorkomen dat een herhaalde HTTP-aanvraag opnieuw uitvoert. Beoordeling en exports werken ook voor de native route.

## Metingen op 22 oktober 2026

De eerste native meetreeks staat in `results/genui_live_trials/native_acre_full_2026_10_22.json`. Die scoorde 40/43 ontwikkelverwachtingen en 30/30 gecontroleerde data-interfaces. Twee E4B-toelichtingen liepen tegen de tokengrens aan; één vervolg miste daardoor de al gecontroleerde broncontext. Vervolgens zijn de uitvoeringsprompt en de aparte toelichtingsprompt gescheiden en blijft een gecontroleerde bron bruikbaar na een tekstfout. Die oorspronkelijke meetreeks blijft bewaard.

De eerste verbeterde meetreeks, nog met vrije E4B-toelichting, staat in `results/genui_live_trials/native_acre_final_2026_10_22.json`. De bijbehorende gepaarde vergelijking staat in `results/genui_live_trials/native_acre_paired_2026_10_22.json`. Die tussenversie heeft 24 scenario’s en 43 beurten: **43/43** volgens de ontwikkelverwachting, **31/31** numerieke data-UI-controles correct, nul ontbrekende of overbodige UI’s en nul bronmismatches. Er waren 37 native runs, 21 lees-capabilities en 32 verificatie-capabilities (inclusief één gecontroleerde bron waarvoor de gevraagde categorische lijngrafiek terecht werd geweigerd). De besturing gebruikte nul modelcalls; 37 aparte E4B-toelichtingen en zes verduidelijkingsbeurten zonder LLM. De mediane data-UI-serverprojectie was **6,82 ms**, de mediane volledige beurt inclusief tekst **1561,16 ms**. De meetreeks is na een Windows-bestandslock hervat; volledig opgeslagen gesprekken zijn hergebruikt, het onvolledig opgeslagen scenario opnieuw uitgevoerd. Het zijn zelf samengestelde ontwikkelscenario’s, geen onafhankelijke SOTA-benchmark of menselijke kwaliteitsbeoordeling. Oudere scores uit een andere meetreeks zijn geen gecontroleerde snelheidsvergelijking.


De gepaarde vergelijking omvat drie scenario’s met zes beurten per route (dashboard → samenvatting, jaarwisseling, ontbrekende omzetbron):

| Route | Ontwikkelverwachting | Data-UI numeriek correct | LLM-calls | Mediane data-UI-serverprojectie |
|---|---:|---:|---:|---:|
| Expliciete toolcalling | 3/6 | 2/2 | 8 | 1475,86 ms |
| Observer | 1/6 | geen data-UI | 6 | n.v.t. |
| Hybride | 1/6 | geen data-UI | 12 | n.v.t. |
| Native ACRE | 6/6 | 4/4 | 5 | 8,73 ms |

Dit kleine vergelijkingssetje ondersteunt de concrete hypothese dat data-uitvoering losmaken van model-toolcalling de gemiste bronstappen voorkomt. De routes verschillen bewust in besturing, toelichtingsprompt en standaardpresentatie. De tabel bewijst geen algemene model- of algoritmische superioriteit; vooral de snelle observerbeurten deden veelal de gevraagde data-opdracht niet.

Validatie: **182 gerichte regressietests geslaagd**, plus TypeScript-controle en frontendbuild. De browsertest doorliep dashboard → samenvatting en controleerde de brongebonden rendering en de opgeslagen native trace. Gewone chattekst blijft buiten de numerieke oracle.


De browsercontrole vond daarna ondanks de correcte UI een verzonnen totaal en een verkeerde piekmaand in de vrije E4B-toelichting. Daarom is de huidige uitlegselectie gebonden aan drie templates; waarden en extremen komen uitsluitend uit de geverifieerde bronprojectie. Dit is een bewuste productbeperking, geen generieke claim dat een LLM-antwoord nu feitelijk geverifieerd kan worden. De actuele meetreeksen zijn `results/genui_live_trials/native_acre_bound_2026_10_22.json` en `results/genui_live_trials/native_acre_bound_paired_2026_10_22.json`. De eerdere bestanden blijven beschikbaar om de tussenstappen en beperkingen te kunnen controleren.


Actuele volledige reeks met brongebonden uitleg: **43/43** ontwikkelverwachtingen, **31/31** data-UI’s numeriek correct, nul bronmismatches, 37 echte E4B-aanvragen waarvan 31 begrensde uitlegselecties. Mediane data-UI-serverprojectie **6,35 ms**, mediane volledige beurt **638,12 ms**. Dit zijn lokale beschrijvende metingen met bestaande caches, geen algemeen hardware- of modelbenchmarkresultaat. Brongebonden toelichting gebruikt deterministische templates; de numerieke benchmarkoracle toetst de componentwaarden, niet vrije modelsemantiek.


Ook de actuele gepaarde reeks met brongebonden uitleg scoort 6/6 voor ACRE, 3/6 voor expliciete toolcalling en 1/6 voor zowel observer als hybride. Voor de native route waren vier data-UI’s numeriek correct, vijf modelaanvragen nodig en de mediane data-UI-projectie 9,20 ms; de mediane volledige beurt was 630,71 ms. Deze kleine vergelijking bevat geen menselijke kwaliteitsscores.

De definitieve browsertest is opgeslagen als proef `8b8299dc-b83a-4b76-8a30-7cdc1c8e212c` (2/2 scenarioverwachtingen, beide data-UI’s numeriek correct), met exports `native_acre_browser_2026_10_22.json` en `native_acre_browser_assessment_2026_10_22.json`. Bewijsbeelden: `tmp/genui-native-acre.jpg` en `tmp/genui-native-acre-card.jpg`.
