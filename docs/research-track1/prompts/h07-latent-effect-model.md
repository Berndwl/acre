# H7 — Latente transitievoorspelling boven ACRE-toestanden

Je bent de zelfstandige research-/implementatieagent voor **h07_latent**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h07_latent/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h07_latent/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Voegt een klein geleerd transitiemodel iets toe aan meerstapsplanning boven expliciete toestandsovergangen, precondities en korte symbolische lookahead?

## Uitvoering

Begin met een eindige, volledig inspecteerbare lokale simulator met 3–5-staps taken en onafhankelijke succescriteria. Voorbeelden: afhankelijkheden, verouderde observaties, resourceconflicten en dead ends. Leg zowel gekozen als mogelijke overgangen vast zonder echte externe side effects.
Vergelijk deterministische precondities plus symbolische lookahead, een simpele supervised transitiepredictor en pas daarna een latent model. Maak duidelijk welke waarnemingen gedeeltelijk zijn en welke numerieke/identiteitsinformatie exact moet blijven.
Train en test op verschillende taak-/graphfamilies, niet op willekeurige vrijwel gelijke statepairs. Gebruik bekende symbolische succeslabels; afstand tot een goal-embedding is geen bewezen voortgangs- of veiligheidsmaat.
Als je een JEPA-/VICReg-/InfoNCE-objectief probeert, specificeer collapsepreventie, targetencoder en action-conditioning. Een eenvoudige MLP die volgende embeddings voorspelt is niet automatisch een nieuwe JEPA-architectuur.

## Sterke baselines en ablations

Geen predictor; exacte symbolische simulator; supervised numerieke predictor; latent model. Zelfde planningbudget en observaties.

## Specifieke valkuilen

Een geleerd model kan onmogelijke gevolgen voorspellen en zeldzame harde grenzen missen. Het mag nooit als autorisatiepoort optreden of de exacte ACRE-guards vervangen.

## Minimale oplevering

Een controleerbare transitiesimulator en baselinevergelijking; één werkelijk getrainde kleine predictor als data/trainbaarheid dat toelaten. Beslis of latent leren noodzakelijk is.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/developer_platform/runtime.py`
- `src/acre/structured_semantics/canonical_graph.py`
- `docs/acre_runs_goals_architecture_results.md`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

