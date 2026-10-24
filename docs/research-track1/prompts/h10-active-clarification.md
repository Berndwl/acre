# H10 — De nuttigste verduidelijkingsvraag selecteren

Je bent de zelfstandige research-/implementatieagent voor **h10_eger**. Voer deze opdracht uit; lever niet alleen een voorstel op. Andere agents werken tegelijk aan andere tracks. Deze prompt autoriseert uitsluitend jouw afgebakende researchwerk, geen wijzigingen aan de productie-runtime.

## Eerst lezen

1. `docs/research-track1/COMMON.md` — verplichte scope, evaluatie en resourceafspraken.
2. `research-track1.md` in de repositoryroot — het volledige door de gebruiker aangeleverde Gemini-rapport.
3. `docs/research-track1/BASELINE.json` en de relevante bestaande bronbestanden hieronder.
4. Verifieer relevante externe claims zelfstandig met primaire bronnen.

Als `research-track1.md` ontbreekt, ga door met code-inspectie, prior-art, harness en smoke-tests op basis van deze prompt. Markeer de rapportaudit als ontbrekend; verzin de tekst niet en verklaar de volledige opdracht niet afgerond.

## Exclusieve schrijfruimte

- Code, tests, kleine rapporten en je uiteindelijke `result.json`: `research/track1/h10_eger/`.
- Omgevingen, datasets, modelartefacten, logs en tijdelijke databases: `.cache/research-track1/h10_eger/`.
- Lees gedeelde code en modellen; wijzig of reset ze niet. Geen commits of stashes namens de gebruiker.

## Onderzoeksvraag

Welke gerichte vraag reduceert resterende taakambiguïteit met de minste gebruikersinspanning, beter dan een vaste veldvolgorde?

## Uitvoering

Maak cases waarin één veld meerdere afhankelijke keuzes beïnvloedt, zoals leverancier → geldig schema of jaar → beschikbare bron. Definieer eindige kandidaatconfiguraties, geldige vraagacties, antwoordmogelijkheden en kosten.
Vergelijk vaste veldvolgorde, meest ambigue veld, een eenvoudige constraint-/coverageheuristiek en verwachte informatiewinst wanneer een verdedigbare verdeling beschikbaar is. Een conformal set is geen posterior; verzin geen kansen om Shannon-entropie wetenschappelijk te laten lijken.
Gebruik een inspecteerbare antwoordenoracle voor simulaties en rapporteer gebruikersaannames. Houd antwoorden van support/training gescheiden van de testoracle. Maak optioneel een eigen minipreview die geen gedeelde frontend wijzigt.
Meet vragen per opgeloste taak, foutieve voortijdige uitvoering, irrelevant gevraagde velden en robuustheid bij onbekend/tegenstrijdig gebruikersantwoord. Behoud expliciete ask/stop bij niet oplosbare ambiguïteit.

## Sterke baselines en ablations

Zonder afhankelijkheden; met symbolische constraints; met calibrated candidateweights; met kostenweging. Zelfde casussen en antwoordbudget.

## Specifieke valkuilen

Bevestiging van één veld maakt afhankelijke velden niet vanzelf waar. ACRE-constraints bewaken toelaatbaarheid; het model mag geen ontbrekende zakelijke informatie invullen.

## Minimale oplevering

Een vraagselectiesimulator met minstens drie sterke eenvoudige baselines en taakgewijze analyse. Een geleerd vraagmodel is pas zinvol na aantoonbare ruimte boven heuristieken.

Lever in je eigen map ten minste:
- `PLAN.md`: geverifieerde aannames, referenties, data, splits en vooraf vastgelegde criteria;
- een reproduceerbare `run.py` of gelijkwaardige CLI, eigen noodzakelijke dependencies en betekenisvolle tests;
- `SUMMARY.md`: resultaten, fouten, beperkingen, afhankelijkheden en concrete vervolgkeuze;
- `result.json` volgens het contract in COMMON.md. Toon ook een negatieve of onbesliste uitkomst eerlijk.

Voer echte training/inference uit waar resources en data dit ondersteunen. Ontbrekende modellen of onafhankelijke labels zijn een gerapporteerde beperking, geen reden om scores te fabriceren. Geen zelfstandige ongeteste SOTA-/veiligheidsclaims.

## Bestaande code om gericht te inspecteren

- `src/acre/reference_app/edge/review_graph.py`
- `src/acre/reference_app/edge/review_pipeline.py`
- `src/acre/public_api/engine.py`

Deze paden zijn verwijzingen, geen garantie dat elke API ongewijzigd bestaat. De broncode en actieve repositoryinstructies zijn leidend.

## Parallel werken

Start CPU-only inspectie, datavoorbereiding en kleine tests direct. Voor modelinference, training en latencybenchmarks gebruik je de gedeelde compute-lease uit COMMON.md. Wacht niet op implementaties van H1–H12: maak eigen minimale adapters/fixtures en label ze als zodanig. Wijzig geen andere track om jezelf te deblokkeren. Noteer gewenste koppelingen in `SUMMARY.md` voor de latere integratieagent.

Sluit af met de exacte bestanden, uitgevoerde commando’s, werkelijke resultaten en `execution_status` / `verdict`. Meld welke hypothese door jouw meting wordt ondersteund of juist niet.

