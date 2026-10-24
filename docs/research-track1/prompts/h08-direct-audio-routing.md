# H8 — Directe spraak-naar-keuze zonder volledige transcriptie

Je bent de zelfstandige research-/implementatieagent voor **h08_audio**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h08_audio/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h08_audio/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Kan multimodale audioretrieval korte spraakverzoeken direct naar een begrensde capability/enum routeren, met voordeel boven ASR plus tekstselectie?

## Uitvoering

Beperk de eerste taak tot een expliciete set commando's en enumkeuzes. Controleer de echte audio-ondersteuning van EmbeddingGemma 2 en de decision-backend; label ontbrekende ondersteuning als dependencyprobleem.
Vergelijk directe audio-embedding/ranking, een bestaande decision-route indien compatibel en ASR gevolgd door dezelfde tekstselectie. Houd commando-/capabilitybeschrijvingen gelijk. Maak aparte strata voor talen, sprekers, ruis en ontkenningen.
Gebruik gelicenseerde publieke audio of expliciet als zodanig gelabelde lokale synthetische audio; maak geen stemopnames van de gebruiker. Train geen audioencoder voordat frozen retrieval is gemeten.
Exacte vrije getallen, artikelnummers en namen zijn een aparte extractietaak. Toon dat de router daarvoor niet stiekem onbetrouwbare enumkeuzes als exact argument produceert; gebruik expliciete ask/ASR/abstain.

## Sterke baselines en ablations

Audio direct; ASR plus lexicaal; ASR plus embeddings; audio plus decision-route. Inclusief latency van alle benodigde encoders/decoders.

## Specifieke valkuilen

Een algemene audiovector bewaart niet vanzelf alle getallen, namen of ontkenningen. TTS-variatie telt niet als onafhankelijke speaker-generalization. Audioencoder alleen is niet noodzakelijk het volledige benodigde inferencepad.

## Minimale oplevering

Een kleine echte audio-opdrachtbenchmark met direct versus ASR-tekst, heldere splits en foutcategorieën. Model-/ASR-onbeschikbaarheid mag leiden tot een goed onderbouwde PARTIAL-uitkomst.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/developer_platform/embeddings.py`
- `src/acre/developer_platform/decision_maker.py`
- `src/acre/reference_app/edge/backends.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

