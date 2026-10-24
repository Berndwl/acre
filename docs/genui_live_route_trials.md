# Live E4B-routeproef

**Nieuw:** [native ACRE-uitvoering als vierde route](genui_native_acre.md), met broncontrole vóór de chattoelichting.

**Uitbreiding:** zie [24 scenario’s, vijf componenttypen en uitgebreidere benchmarks](genui_live_benchmark_v2.md). Deze versie voegt bronprofielen, dashboards, lijngrafieken, kerncijfers en brongebonden samenvattingen toe; onderstaande eerste ontwikkelruns zijn historisch.

Open **[Chat & replay → Live routeproef](http://127.0.0.1:8012/genui/v2?mode=chatlab&lab=live-trial)**. Dit is de volgende stap na de vier presentatievarianten: echte, onafhankelijke E4B-gesprekken, inclusief data ophalen, antwoordstream en vervolgvragen. Het is geen replay en geen getraind nieuw model.

## Wat de drie routes werkelijk doen

| Route | Modelprotocol | UI-keuze |
|---|---|---|
| Expliciet | E4B kiest `view` bij data ophalen, of roept `present_data` aan op de aanwezige bron | Complete, gevalideerde toolargumenten |
| Observer | E4B krijgt een datatool zonder `view`, componentnamen of bestaande UI | Laatste vraag, beschikbare bron en complete antwoordfragmenten |
| Hybride | Hetzelfde neutrale protocol en dezelfde observer | Alleen als de observer zich tot het einde onthoudt en geen UI heeft, maximaal één extra E4B-aanvraag met begrensde JSON |

De hybride route wacht dus bij twijfel op het volledige antwoord. Zij is nog geen gelijktijdige classifier of interne modelprobe. De expliciete route krijgt werkelijk een nieuwe modelkeuze; dit is niet de vaste tabelbaseline uit de vorige proef.

Elke route houdt eigen modeltekst en broncontext bij. Een verkeerde datakeuze in route A wordt niet stilzwijgend aan B of C doorgegeven. Alle routes ontvangen hetzelfde gebruikersverzoek, maar hun antwoorden, toolgebruik, histories en caches kunnen verschillen. Het zijn natuurlijke protocolvergelijkingen, geen identieke tokenstreams. De uitvoering is achtereenvolgens; de routevolgorde roteert bij vervolgbeurten. De klok start per route, zodat wachten op eerdere routes niet in die routekosten zit. Gelijktijdige andere modelaanvragen kunnen de metingen wel beïnvloeden.

## Zelf testen

1. Kies **Grafiek → tabel → bedankje** en de observer **Regels met expliciete onthouding**.
2. Klik op stap 1 en **Verstuur naar drie routes**. Kijk niet alleen naar de eindcomponent: controleer ook of E4B werkelijk een bron heeft opgehaald.
3. Verstuur stap 2 als vervolg. De server biedt elke route haar eigen reeds opgehaalde bron aan. Een route die geen bron ophaalde, krijgt geen bron cadeau van een andere route.
4. Verstuur het bedankje. De nieuwe beurt hoort geen interface nodig te hebben; oude beurten blijven apart terug te bekijken.
5. Kies een **nieuw routegesprek** voor de open vraag, ontbrekende omzetbron of een kennisvraag. De stapknoppen vullen alleen het invoerveld; ze starten of resetten geen gesprek.
6. Probeer ook een eigen opdracht, bijvoorbeeld **Haal de echte fietsverhuur per maand in 2011 op en toon een grafiek en een tabel samen.**
7. Bij **Stream, bron, observer & ACRE** zie je de echte events, voorstellen, onthoudingen, bronbinding, beslisgraph, tokengegevens en fouten.

De pilot ondersteunt alleen de geregistreerde UCI-fietsverhuur, per maand in 2011 of 2012, één bron per beurt en maximaal acht beurten per gesprek. Een omzetverzoek mag niet aan fietsdata worden gebonden. Een nieuw gevraagd jaar kan niet op een oude jaarsnapshot worden gerenderd. Het is nog geen algemene connector- of multi-tool-agent.

## Observer en embeddings

De standaardobserver is een beperkte, inspecteerbare regelbaseline met expliciete onthouding. Zij kijkt bij input, toolresultaten, complete tekstfragmenten en modeleinde. Maximaal drie tussentijdse tekstgrenzen worden onderzocht, plus ronde-eindes; geen inference per token. Vroege UI kan verschijnen zodra een geverifieerde bron en een duidelijk verzoek beschikbaar zijn. Een latere onduidelijke zin verwijdert een geldige interface niet zomaar.

**Gemma-ranking** is optioneel. Daarvoor wordt de bestaande gedeelde `embeddinggemma-2`-manager met query-/documentrollen gebruikt. Ook de actuele antwoordtekst gaat mee in de selectiecontext. De hoogste ranking kan de werkelijke component veranderen. Een top-2-cosinemarge onder 0,05 betekent onthouding. Die drempel is een onderzoeksinstelling, geen getrainde of gekalibreerde zekerheid. Expliciete tekstvoorkeuren, complete modelvragen en ontbrekende bronnen gaan eraan vooraf. Dat de Gemma-optie aanstaat, betekent daarom niet dat ieder event embeddings nodig heeft.

Gemma-inference wordt in deze eerste implementatie bij een begrensd event afgewacht. Dat kan de levering van volgende modeltokens vertragen; het werk zit in de totale routetijd. Dit is nog geen volledig asynchrone observer met een laatste-waarde-wachtrij of ANN-classifier. Er is geen GLiNER-call toegevoegd, geen classifier getraind en er zijn geen E4B-activaties of gewichten aangepast.

## Binding, ACRE en tekstbetrouwbaarheid

Alleen serverexecutors produceren componentwaarden. Neutrale bronnen bevatten rijen, kolomtypen, datasetbinding en resultaathash, geen presentatiehint. Componentvoorstellen gaan door hetzelfde schema, dezelfde broncontrole en dezelfde centrale ACRE-eligibiliteitsbeslissing als de presentatieproef. De canonical graph legt bron, voorstel en besluit vast. Dit is geen geleerde ACRE-policy en geen bewijs dat de presentatie nuttig is.

Een afgekapte of onbekende toolcall wordt niet uitgevoerd. Een model kan geen nieuwe cijfers, code of URL in de UI-specificatie stoppen. Afwijzingen, ontbrekende tools en modelfouten blijven zichtbaar; er is geen verborgen terugval naar een andere selector. Een mislukte route stopt de andere routes niet.

De gewone toelichting is **modeloutput die niet apart op feiten is gecontroleerd**. Een brongebonden grafiek bewijst dus niet dat elke zin of elk cijfer in het proza correct is. Ook ontbrekende UI kan samengaan met een overtuigende bewering dat er een tabel is getoond. Beoordeel de werkelijke componenten en events.

## Meten en beoordelen

Per beurt: tijd tot eerste model-event, eerste tekst en eerste server-UI-projectie; totale routetijd inclusief bronwerk en observer; modelaanvragen en extra presentatieaanvragen; tokens per aanvraag inclusief beschikbare cached-tokenvelden; observerchecks; UI-wijzigingen en bronhashes. Eerste UI meet geen browserpaint. Totale UI-wijzigingen tellen ook vervanging of intrekking mee, niet alleen storend flikkeren.

`status: ok` betekent uitsluitend dat de begrensde uitvoering technisch afgerond is. Het is **geen kwaliteitslabel**. De rapporten kennen geen automatische kwaliteitsscore of taaksucces toe.

Beoordeel per route en beurt **Nuttig**, **Overbodig** of **Verkeerd**. Taaksucces en taakduur zijn optionele, zelf opgegeven beoordelingen. De tijd is geen automatische taakmeting. Menselijke reviews zijn geen onafhankelijk bewezen ground truth. Browserautomatisering moet **Markeer als testbeoordeling** aanvinken: zulke records krijgen `AGENT_TEST_NOT_HUMAN_LABEL` en horen niet in menselijke trainingslabels.

SQLite: `.cache/genui-live-trials.sqlite3`. Vervolgvragen en ratings gebruiken revisies en idempotente UUID-acties. Een dubbele afgeronde vraagactie doet geen nieuwe modelaanvragen en retourneert de actuele proefsnapshot. Gelijktijdige vervolgen worden geweigerd. Herladen herstelt de laatste proef; na stoppen kan **Herlaad proef** de opgeslagen eindstatus tonen. Een serverherstart markeert achtergelaten lopende proeven als geannuleerd. De hele snapshot en beoordelingen zijn als JSON te downloaden.

## Werkelijk uitgevoerde ontwikkelruns

Op 21 oktober 2026 zijn vier voorbeeldgesprekken (acht beurten per route) met de echte lokale E4B uitgevoerd:

- `results/genui_live_trials/development_2026_10_21.json`: eerste diagnose. Het model weigerde soms impliciet een grafiek en schreef ook onjuiste cijfers in proza zonder bron. Die cijfers bereikten geen data-component.
- `results/genui_live_trials/development_protocol2_2026_10_21.json`: de renderer-capaciteit en presentatietool zijn explicieter beschreven. Toch vroeg E4B bij de grafiekvraag nog onnodig toestemming om data te lezen. De expliciete route sloeg bij het tabelvervolg een presentatietool over. Bij de open vraag werd wel brondata opgehaald; de observer kon bij het expliciete vervolg beide componenten renderen. De hybride route deed vier extra aanvragen over acht beurten.
- `results/genui_live_trials/gemma_protocol2_2026_10_21.json`: de open conversatie met echte Gemma-embeddings. De observer onthield zich in beide beurten; de hybride route gebruikte twee extra aanvragen. De eerste embeddinginitialisatie zit in de gemeten tijd. Dit is geen eerlijke warme-latentiebenchmark.
- `results/genui_live_trials/browser_2026_10_21.json`: vier echte browserbeurten. Het expliciete verzoek om data op te halen en beide componenten te tonen werkte in alle routes. Bij het tabelvervolg hadden observer en hybride al geverifieerde brondata en verscheen de UI na circa 1 ms serverprojectie, zonder extra modelaanvraag. E4B vroeg in de expliciete route onnodig bevestiging en maakte daar geen component. Het bedankje leverde in alle routes alleen tekst op. Tabelzoeken, een testbeoordeling en behoud na herladen zijn in de browser gecontroleerd; taaksucces is niet als menselijk oordeel ingevuld.

Dit zijn foutopsporingsruns, geen onafhankelijke kwaliteitsbenchmark. Modelinstructies zijn tussen de eerste twee runs aangepast. Bewaar de protocolvingerafdrukken, fouten en ruwe events; vergelijk de scores niet alsof er een model getraind of een generalisatieverbetering bewezen is. De praktische les tot nu toe: goede UI-selectie lost het overslaan van data- of presentatietools niet automatisch op.

Validatie van de implementatie: 178 relevante tests geslaagd, frontendtypecheck en productiebuild geslaagd. De tests bewaken onder meer onafhankelijke histories, geen view in de neutrale datatool, outputgestuurde componentkeuze, bronhergebruik, afgekapt toolgebruik, onthouding en extra modelcalls, annulering, revisies en testprovenance.

## Opnieuw uitvoeren en vervolgstap

Start zo nodig de bestaande lokale modelserver met `./scripts/start_genui_chat.ps1`, en ACRE op poort 8012:

```powershell
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --output results/genui_live_trials/new_run.json
.venv/Scripts/python.exe scripts/benchmark_genui_live_trials.py --cases open --observer gemma --output results/genui_live_trials/gemma_new_run.json
$env:PYTHONPATH = 'src;.'
.venv/Scripts/python.exe -m pytest tests/test_genui_live_trials.py tests/test_genui_chat.py tests/test_genui_presentations.py -q
```

Voor training: verzamel eerst afzonderlijk beoordeelde gesprekken, leg een held-out testsplit vast en vergelijk een kleine classifier met de regels. Bewaar onder andere input, bronbeschikbaarheid, tekstfragment, gekozen actie, onthouding, bronbinding en menselijk oordeel. Onderzoek daarna of een classifier op embeddings voldoende is, of een expliciet in dezelfde E4B-aanvraag geleerd signaal nodig is. Interne activatieprobes en LoRA zijn nog afzonderlijke vervolgexperimenten.
