# Integratieagent — pas na de parallelle H-tracks

Voer een kritische integratie uit van research-track1. Lees eerst `docs/research-track1/COMMON.md`, `manifest.json`, `BASELINE.json` en `research-track1.md`. Dit is geen opdracht om alle voorstellen blind in ACRE te bouwen.

## Scope

Jouw exclusieve map is `research/track1/integration/`; tijdelijke data en omgevingen staan in `.cache/research-track1/integration/`. Andere agents en productiecode zijn read-only. Gebruik de runner met `--track integration` en het computeprotocol. Start dit werk nadat de gewenste H-agents klaar zijn; ontbrekende tracks blijven zichtbaar.

## Werk

1. Inventariseer voor H1–H12 de daadwerkelijk aanwezige `result.json`, code, tests, commands en artifacts. Controleer schema, referencehash en baselineafwijkingen. Ontbrekende outputs zijn niet automatisch een negatief resultaat.
2. Inspecteer de belangrijkste implementaties en reproduceer betekenisvolle gerapporteerde checks binnen je eigen sandbox. Train niet zonder reden alles opnieuw.
3. Toets claims op datalekken, onvergelijkbare kandidaatsets, selectiebias, synthetische versus echte data, gebruik van toekomstige correcties, misleidende latency en kalibratiegaranties.
4. Maak een evidence matrix: gemeten feit, bronclaim, hypothese, synthetische smoke-proef, niet onderzocht. Rangschik wat hergebruikt kan worden, wat extra data nodig heeft en wat verworpen moet worden.
5. Vergelijk alleen uitkomsten met dezelfde taak, data/splits en informatie. Pool geen F1-, risk- of latencycijfers van verschillende datasets. Een gedeelde metricnaam maakt resultaten niet vergelijkbaar.
6. Bouw maximaal één kleine samengestelde researchproef als afzonderlijke tracks daadwerkelijk compatibele contracten hebben. H1/H2/H10 is een mogelijke combinatie, geen verplichting. Houd uitvoering in eigen testrecords, behoud dezelfde deterministische autorisatie/precondities en gebruik onafhankelijke semantische labels.
7. Lever een concreet integratievoorstel voor de bestaande runtime/werkbank: welke files later zouden wijzigen, publieke contractimpact, migratie, rollback, nieuwe regressies en wat nog niet productierijp is. Wijzig productcode niet onder deze prompt.
8. Als een combinatie niet te verdedigen is, schrijf dat en lever een kleiner vervolgexperiment. Verkoop geen stapeling van hypotheses als bewezen systeem.

## Oplevering

`SUMMARY.md`, `evidence-matrix.json`, `next-experiment.md`, reproduceerbare code/tests indien gebouwd, en `result.json` volgens COMMON.md met track_id integration. Eindig met één eerste product-/onderzoekskandidaat en de feitelijke redenen. Geen gezamenlijke score tenzij een nieuwe gezamenlijke, eerlijke evaluatie die oplevert.

