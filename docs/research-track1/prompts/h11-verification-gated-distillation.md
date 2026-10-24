# H11 — Geselecteerde escalaties benutten voor lokale distillatie

Je bent de zelfstandige research-/implementatieagent voor **h11_distill**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h11_distill/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h11_distill/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Levert gecontroleerde distillatie van eerdere escalatie-uitkomsten meer lokale taakdekking zonder foutpropagatie dan voorbeeldretrieval of een statische kleine head?

## Uitvoering

Maak expliciete gates voor technische uitvoeringscontrole en afzonderlijk inhoudelijk label. Een grote LLM als docent levert voorstellen; readback of een enkele bevestiging maakt die niet automatisch tot juiste labels.
Begin met een bevroren, gelabeld lokaal teacher-log of reeds geautoriseerde lokale endpoint. Geen ongevraagde cloudcalls, tokens of data-upload. Als er geen echt teacher-log is, gebruik een transparante simulator/smoke-proef en claim geen LLM-distillatieresultaat.
Vergelijk geen adaptatie, retrieval van geaccepteerde voorbeelden, statische training en incrementele kleine-head training met gelijke supportbudgetten. Houd toekomstige correcties buiten eerdere beslissingen; gebruik chronologische evaluatie en test op vergeten vaardigheden.
Scheid tenant-/bronnamespace en voeg labelruis, drift en een foutief technisch geslaagde teacheractie toe. Nieuwe weights gaan alleen naar je eigen sandbox; geen automatische online productiedeploy of gedeelde cachevervanging.

## Sterke baselines en ablations

Technische gate alleen; semantische labels alleen; beide gates; random versus uncertainty-based supportselectie. Zelfde kandidaatlabels en evaluatieset.

## Specifieke valkuilen

Verification-gating voorkomt niet alle semantische hallucinaties. '32 voorbeelden en drie seconden' zijn geen bewezen databehoefte of prestatie. Meet die.

## Minimale oplevering

Een reproduceerbare chronologische replay met retrievalbaseline, kleine-headadaptatie, semantische labelaudit en negatieve-transferchecks.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/reference_app/edge/review_store.py`
- `src/acre/reference_app/edge/chat_store.py`
- `src/acre/developer_platform/decision_maker.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

