# H9 — Bronconflicten en temporele verschillen onderscheiden

Je bent de zelfstandige research-/implementatieagent voor **h09_nli**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h09_nli/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h09_nli/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Kan attribuut-geconditioneerde vergelijking verschil, tegenspraak, ondersteuning en tijds-/eenheidsverschillen beter onderscheiden dan stringvergelijking?

## Uitvoering

Definieer labels zorgvuldig: verschillend is niet noodzakelijk tegenstrijdig, entailment is niet bronwaarheid en een andere datum/eenheid kan een geldig ander feit zijn. Ontwerp voorbeelden met negatie, valuta, BTW, verpakking, temporele geldigheid en conflicterende identiteit.
Vergelijk exact/genormaliseerd vergelijken, deterministische datum-/eenheidsregels, embeddings voor kandidaatselectie en een echte cross-encoder/NLI-classifier. Test GLiNER-Decide alleen als API/model en doelklassen aantoonbaar passen.
Gebruik de graph om bronnen/attributen/identiteit/tijd te groeperen. Laat harde veld-, bron- en tijdsgegevens intact. Een eventueel voorgestelde CONFLICTS_WITH-edge is een onderzoeksvoorstel met provenance, geen bewezen huidige relatie of waarheidslabel.
Bouw een lokale resultatenviewer of JSON-caseinspectie zonder de gedeelde UI aan te passen. Meet het gemiste-conflictpercentage en vooral vals alarm bij geldige tijd-/eenheidsverschillen.

## Sterke baselines en ablations

Strings; normalisatie/regels; embeddingpair; cross-encoder zonder context; cross-encoder met attribuut/graphcontext.

## Specifieke valkuilen

Cosinesimilarity is geen entailment. Het rapport belooft sub-milliseconde Graph-NLI zonder de cross-encoderkosten te meten; reproduceer dat niet als feit.

## Minimale oplevering

Een geharde gevalideerde conflictset en vergelijkingspipeline die laat zien of NLI meerwaarde heeft boven semantisch relevante regels.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/reference_app/showcase_playground.py`
- `src/acre/reference_app/edge/review_graph.py`
- `src/acre/reference_app/edge/review_engine.py`
- `src/acre/reference_app/edge/backends.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

