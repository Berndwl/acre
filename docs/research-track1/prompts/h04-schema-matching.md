# H4 — Distributie- en structuurbewuste schema-matching

Je bent de zelfstandige research-/implementatieagent voor **h04_dbsa**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h04_dbsa/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h04_dbsa/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Kunnen bevroren embeddings plus kolomstatistieken en relationele context schema-matching goedkoper of robuuster maken dan bestaande matchers?

## Uitvoering

Onderzoek echte bron-/doelkolomkoppeling, ook bij onduidelijke namen. Implementeer naam-/datatype-/waarde-overlapbaselines, frozen embeddingranking en een kleine scorer met kolomstatistieken. Voeg structurele context pas als afzonderlijke variant toe.
Controleer Valentine, SOTAB-SM, SemStruct en Magneto in primaire bronnen; verifieer dat de concrete datasetvariant en labels bij je taak passen. Houd oorspronkelijke zaadtabellen en afgeleide perturbaties binnen dezelfde split.
Gebruik een globale matchingprocedure alleen als de taak werkelijk 1-op-1 is. Ondersteun expliciet unmatched/null en aparte many-to-one gevallen; Sinkhorn/Hongaarse matching lost geen arbitraire semantische transformaties op.
Meet mappingkwaliteit, ambiguïteit, rekenkosten en generalisatie naar ongeziene tabel-/schemafamilies. Werk met lokale kolomwaarden; geen externe upload van repository- of klantdata.

## Sterke baselines en ablations

Alleen namen; alleen waarden/statistieken; embeddings; embeddings plus statistieken; plus structuur. Houd kandidaatvorming en matchingregels gelijk.

## Specifieke valkuilen

SemStruct combineert reeds bevroren representaties met een lichte structurele encoder. Formuleer dus de exacte eigen bijdrage. Public datasetcode-licentie en datalicentie kunnen verschillen.

## Minimale oplevering

Een reproduceerbare kleine echte matchingbenchmark met lexicale en instance-based baselines, embeddings en één geleerde scorer; voeg aantoonbaar beschikbare structurele variant toe.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/structured_semantics/canonical_graph.py`
- `src/acre/semantic_retrieval/context.py`
- `src/acre/developer_platform/embeddings.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

