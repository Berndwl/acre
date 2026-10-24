# H12 — Beslissen uit prefill/logits zonder vrije decode

Je bent de zelfstandige research-/implementatieagent voor **h12_logits**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h12_logits/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h12_logits/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Kan een bestaande single-pass/logit-keuzeroute complexe begrensde beslissingen sneller afhandelen dan vrije of constrained generatie, en wanneer heeft een klein embeddingmodel al genoeg kwaliteit?

## Uitvoering

Begin met een compatibiliteitsaudit van werkelijk aanwezige Gemma E4B-bestanden, tokenizer, llama.cpp-versie en officiële MediaPipe Decision Maker backends. Controleer primaire docs en beschikbare API’s; veronderstel geen herbruikbare activaties/KV-cache tussen verschillende runtimes.
Vergelijk de aanwezige kleine embedding-/decision-route met een aantoonbaar ondersteunde prefill/logit-route en gewone constrained structured output van hetzelfde generatieve model waar dat eerlijk kan. Gebruik gelijke context en kandidaatbeschrijvingen.
Kandidaatlabels kunnen meerdere tokens bevatten. Definieer scoring/normalisatie/labelbiascorrectie en rapporteer wat wel en niet wordt gedecodeerd. Prefill blijft modelwerk; rapporteer promptlengte en volledige latency, niet alleen uitgespaarde decode-tijd.
Een latere uitleg mag alleen uit dezelfde cache voortkomen als de gebruikte engine dit werkelijk ondersteunt. Anders is een aparte uitlegcall een aparte gemeten route. Geen native librarypatches, geen gedeelde modelserverherstart en geen side effects uit gedeeltelijke output.

## Sterke baselines en ablations

Embeddingkeuze; echte Decision Maker; prefill/logits; constrained generatie. Zelfde vragen en tokens/context waar mogelijk, cold/warm apart.

## Specifieke valkuilen

Een logitverdeling is niet vanzelf empirisch gekalibreerd. 'E4B bevat vier miljard parameters' is geen volledige geheugenbeschrijving. Hidden-state probes, prefill-logitkeuze en MediaPipe-choice zijn verschillende mechanismen.

## Minimale oplevering

Een gedocumenteerde compatibiliteitsmatrix plus kleine werkende beslisbenchmark voor de ondersteunde routes. Onbeschikbare probe-/cache-API’s worden expliciet gemeld in plaats van gesimuleerd.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/developer_platform/decision_maker.py`
- `src/acre/reference_app/edge/chat_provider.py`
- `src/acre/reference_app/edge/backends.py`
- `scripts/start_genui_chat.ps1`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

