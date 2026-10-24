# H2 — Extractie die eerdere correcties benut

Je bent de zelfstandige research-/implementatieagent voor **h02_sgc**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h02_sgc/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h02_sgc/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Verbeteren 1–5 gecontroleerde eerdere correcties de extractie op nieuwe bronnen zonder encoder-hertraining, en voegt getypeerd graphgeheugen iets toe boven gewone voorbeeldretrieval?

## Uitvoering

Begin met een candidate-reranker boven een bestaande extractor, niet met wijzigingen aan interne GLiNER-boundarylogits. Kies een afgebakende taak met echte bronposities, bijvoorbeeld stukprijs tegenover doosprijs/korting/verzendkosten. Leg bestaande extractoroutput vast vóór reranking.
Vergelijk de kale extractor, tekst-/kNN-retrieval van correctievoorbeelden, prototypes en een lichte getrainde reranker met relevante graphfeatures. Gebruik indien beschikbaar de echte GLiNER-route; regels zijn een aparte baseline. Controleer eerst of de gebruikte model-API interne grensscores beschikbaar stelt voordat je verdere integratie voorstelt.
Evalueer supportbudgetten 0/1/3/5 op per episode vastgelegde support-documenten en volledig andere query-documenten. Dezelfde support-query episodes gelden voor alle methoden. Querylabels mogen nooit het correctiegeheugen vullen. Train eventuele adaptergewichten alleen op train-episodes. Meet candidate recall vóór reranking, exacte waarde/eenheid/offsetkwaliteit, negatieve transfer en foutieve acceptatie.
Onderzoek ook een foutieve correctie en bron-/tenantnamespace-isolatie in een lokale testsandbox; geef niet alle bevestigingen hetzelfde waarheidsgewicht.

## Sterke baselines en ablations

Geen geheugen; vlakke correctievoorbeelden; alleen prototypes; prototypes plus symbolische metadata; symbolische plus embeddingrelaties. Zelfde input, supportbudget en extractor.

## Specifieke valkuilen

Een reranker kan geen ontbrekende correcte span vinden. Menselijke correcties zijn geen onfeilbare ground truth. kNN-NER/StructShot en gewone retrieval zijn verplichte prior-art/baselines; 'CORRECTS-edge' is op zichzelf geen nieuw leermechanisme.

## Minimale oplevering

Een echte support/query evaluatie plus klein rerankingprototype met onafhankelijke kandidaat-recallmeting en 0/1/3/5 leercurves. Als kandidaatkwaliteit de bottleneck is, toon dat als uitkomst in plaats van kunstmatige winst.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/reference_app/edge/review_engine.py`
- `src/acre/reference_app/edge/review_store.py`
- `src/acre/reference_app/edge/review_graph.py`
- `src/acre/reference_app/edge/backends.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

