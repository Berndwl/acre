# H5 — DOM en lokale beeldregio’s voor robuuste webextractie

Je bent de zelfstandige research-/implementatieagent voor **h05_dom**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h05_dom/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h05_dom/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Helpen geometrie en lokale visuele regio’s bij label-waarde-grounding wanneer DOM/CSS of leesvolgorde verandert?

## Uitvoering

Bouw een gecontroleerde offline benchmark op vastgelegde paginafixtures of een geschikte openbare dataset. Bewaar tekst, DOM, bounding boxes en screenshots als verschillende bronnen met herleidbare identifiers. Geen login, credentials of scraping van willekeurige klantomgevingen.
Vergelijk tekstextractie/DOM-heuristieken, een geometrische scorer, embeddings van lokale tekst en eventueel echte multimodale EmbeddingGemma 2-regio’s. Verifieer modality- en runtimeondersteuning voordat je op geclaimde modelassets vertrouwt.
Maak semantiekbehoudende DOM/CSS-perturbaties met dezelfde ground truth. Scheid die van veranderingen die de inhoud of taak werkelijk wijzigen. Renderpagina's uitsluitend met reeds beschikbare browser/testtools en een eigen profiel/serverpoort; raak de actieve showcase niet aan.
Beperk kandidaatregio's vóór dure encoding, meet aantallen crops en end-to-end kosten. Exacte waarden komen uit DOM/OCR/spans, niet uit het terugdecoderen van een globale embedding.

## Sterke baselines en ablations

DOM-only; tekstembeddings; tekst plus geometrie; tekst plus beeldregio; volledige combinatie. Zelfde kandidaatregio's en bronlabels.

## Specifieke valkuilen

Screenshotretrieval bewijst geen exacte waarde-extractie. DOM-tekst en pixels kunnen uiteenlopen. Vermeld wanneer een succes op zelfgemaakte fixtures berust en wanneer op onafhankelijke pagina’s.

## Minimale oplevering

Een kleine perturbatiesuite, echte anker-waarde-gronding en een vergelijking tekst/geometrie versus multimodale hulp. Lever ontbrekende visiemodellen als expliciete dependencybeperking op.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/reference_app/edge/review_sources.py`
- `src/acre/reference_app/edge/review_engine.py`
- `src/acre/developer_platform/embeddings.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

