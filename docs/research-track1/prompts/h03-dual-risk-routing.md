# H3 — Technische fouten en semantische fouten apart routeren

Je bent de zelfstandige research-/implementatieagent voor **h03_cev**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h03_cev/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h03_cev/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Verbetert gescheiden technische en semantische risicoschatting de keuze tussen opnieuw observeren, review, LLM-fallback en stoppen ten opzichte van deterministische checks plus één score?

## Uitvoering

Definieer afzonderlijke labels: geobserveerde technische uitkomst, inhoudelijke onafhankelijke juistheid en ontbrekende/onbekende uitkomst. Behandel time-outs en niet-betrouwbare readbacks niet automatisch als ruisvrije negatieve semantische labels.
Bouw eerst een deterministische baseline: versie/preconditie controleren, zo nodig opnieuw lezen, en semantische onzekerheid apart beoordelen. Train daarna alleen als echte of duidelijk benoemde geïnjecteerde data beschikbaar zijn twee kleine heads. Gebruik uitsluitend features die vóór de beslissing bekend waren.
Voer experimenten uit op geïsoleerde SQLite-records met idempotency, stale writes, gecontroleerde valse succesmeldingen en bekende semantische doelen. Laat nooit een model de writeguards of autorisatie overrulen. Scheid natuurlijke fouten van synthetisch geïnjecteerde fouten.
Een IPS/DR-variant is alleen toegestaan als logging policy, auditselectie, overlap/positivity en evaluatiedoel expliciet kloppen. Deterministische logs geven geen uitkomst voor nooit gekozen acties. Willekeurige post-hoc audits zijn geen action exploration. Start bij ontbrekende gegevens met een gecontroleerde simulator en rapporteer de transportbeperking.

## Sterke baselines en ablations

Deterministische checks; één head; twee heads; met/zonder auditinformatie. Vergelijk gelijke technische guards en gelijk acceptatierisico.

## Specifieke valkuilen

Een succesvol geschreven fout antwoord blijft inhoudelijk fout. Readbacks kunnen UNKNOWN zijn. Conformal setcoverage, verwachte loss en selectieve foutkans op AUTO_EXEC zijn niet gelijk. Geen ongecontroleerde exploration van echte side effects.

## Minimale oplevering

Een deterministische referentie, een dual-head prototype indien data volstaan en een causale/labelaudit die aangeeft welke routevergelijkingen identificeerbaar zijn. Geen verplichte claim van counterfactual garanties.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/developer_platform/runtime.py`
- `src/acre/reference_app/showcase_playground.py`
- `src/acre/reference_app/showcase_workflows.py`
- `tests/test_showcase_playground.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

