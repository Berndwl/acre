# H6 — Gerichte UI-patches uit taaktoestand

Je bent de zelfstandige research-/implementatieagent voor **h06_patch**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h06_patch/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h06_patch/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Kan een compacte selector alleen de relevante bestaande UI-instanties wijzigen en tegelijk taakcorrectheid en gebruikersstaat behouden?

## Uitvoering

Gebruik een begrensd componentregister en stabiele instance-ID’s. Modelleer echte wijzigingen aan spec/layout/databindingen, niet alleen het voorspellen van één componentlabel. Hergebruik de contracten voor validatie; neem niet aan dat de huidige patchtaal RFC 6902 is.
Maak een lokale benchmark met create/add/update/remove, twee gelijksoortige componenten, ambigue targets, niet-ondersteunde verzoeken en te behouden checkbox/filterstaat. Begin met een deterministische compositor/diff als verplichte baseline.
Vergelijk retrieval/decision-ranking en een kleine set-/patchselector waar training zinvol is. Voeg een lokale LLM met constrained output toe als de bestaande endpoint/modellen beschikbaar zijn. Alle methoden krijgen dezelfde registerinformatie en scope.
Een minimale eigen preview mag alleen onder je trackdirectory met een aparte poort. Wijzig geen gedeelde frontend, package-lock of showcase. Meet valide en semantisch juiste patches, onbedoelde wijzigingen en behouden UI-state; een frame sneller renderen is geen taaksucces.

## Sterke baselines en ablations

Deterministische diff/compositor; retrieval; decision-route; trainbare selector. Met/zonder taak-/graphcontext bij gelijke componentbibliotheek.

## Specifieke valkuilen

Bestaande diffing en conditionele UI kunnen het probleem al oplossen. Is er geen winst boven de compositor, lever dan een negatieve uitkomst. Volledig nieuwe schermcode genereren is een andere taak.

## Minimale oplevering

Een executable patchbenchmark met onafhankelijke verwachtte toestandsverandering en behoudschecks; eventueel één geïsoleerde interactieve preview.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/reference_app/edge/contracts.py`
- `src/acre/reference_app/edge/planner.py`
- `src/acre/reference_app/web/frontend/edge/renderer.tsx`
- `src/acre/reference_app/web/frontend/edge/types.ts`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

