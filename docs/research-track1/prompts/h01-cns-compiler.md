# H1 — Capability- en argumentselectie zonder vrije generatie

Je bent de zelfstandige research-/implementatieagent voor **h01_cns**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h01_cns/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h01_cns/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Kan een kleine selector op bevroren EmbeddingGemma 2-features capabilities, AST-templates en argumentbindingen verbeteren ten opzichte van regels, retrieval en bestaande decision-routes?

## Uitvoering

Bouw een begrensde kandidaat-/slotselectieproef. Gebruik alleen aantoonbaar bestaande capabilities/AST-operatoren of een expliciet als onderzoek gedefinieerde registry; de aantallen 15/25 uit het rapport zijn geen bestaande repo-feiten. Definieer EXECUTE, CLARIFY en ESCALATE als onderzoeksoutput en houd NO_MODEL/LOCAL_ONLY als uitvoeringspolicies gescheiden.
Implementeer een lineaire/logistische baseline en pas daarna een kleine bilineaire of MLP-head op frozen features. Train geen encoder. Een pointer mag alleen naar bestaande, type-compatibele kandidaten wijzen; bij nul geldige kandidaten volgt abstention. Meet templatekeuze én exacte volledige slotbinding, inclusief ontbrekende informatie en meerdere type-identieke velden.
Vergelijk regels/lexicaal, kale embeddingranking, de bestaande Python-keuzeroute en echte MediaPipe Decision Maker wanneer de assets beschikbaar zijn. Een extra sterke lokale LLM-baseline mag alleen onder het resourceprotocol. Gebruik gelijke context en kandidaatsets. Reserveer voor elk geëvalueerd verzoek eerst de inputtoestand; gebruik geen resultaatfeatures uit latere uitvoering.

## Sterke baselines en ablations

Zonder embeddings; zonder geleerde head; zonder graphfeatures/typeconstraints; met/zonder decision-route. Houd bevoegdheden en uitvoering identiek.

## Specifieke valkuilen

Typeveiligheid is geen semantische juistheid. Claim geen formele veilige-writegarantie uit een conformal voorspelset. Maak onbekende capability-families een aparte generalisatietest; een head met vaste klasselabels kan niet vanzelf ongeziene opties kiezen.

## Minimale oplevering

Een reproduceerbare kandidaat-/slotbenchmark met gecontroleerde ontbrekende argumenten, een kleine werkelijk getrainde head, een untouched split en risk–coverage. Een synthetische smoke-suite is toegestaan, maar rapporteer haar apart van echte data.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/developer_platform/decision_maker.py`
- `src/acre/developer_platform/embeddings.py`
- `src/acre/reference_app/edge/contracts.py`
- `src/acre/reference_app/edge/planner.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

