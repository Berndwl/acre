# H1 v2 — capability- en argumentselectie

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h01_cns_v2`. Schrijf uitsluitend in `research/track1_v2/h01_cns_v2/` en `.cache/research-track1/h01_cns_v2/`.

## Vraag en deelclaims

Kan een kleine selector boven bevroren embeddings volledige capability-/AST-/argumentcorrectheid verbeteren ten opzichte van sterke deterministische en retrievalbaselines? Kan hij kwaliteit behouden tegenover een beschikbare lokale constrained generatieve route met lagere volledige latency? Toets bekende en ongeziene capabilities apart. De klassenaam “bilinear” mag alleen bij een werkelijke query-kandidaatinteractie worden gebruikt.

## Herstel de eerste proef

Reproduceer de overlap-audit: de oude proef had 36/71 testqueryteksten ook in train. Maak nieuwe groepssplits op intenttemplate, toolfamilie en sessie; scheid alle afgeleide parafrases en entiteitsvarianten per groep. Test nieuwe formuleringen én een aparte capability-holdout. Gebruik productieachtige context met afleiders; perfecte slotlabels zijn alleen toegestaan in een apart oracle-subexperiment.

Bouw een echte complete-match-evaluator: correcte capability en beslissing, exact de vereiste slotset, correcte waarden, correcte typen, enums, ontbrekende/extra velden en bronbinding. Valideer tegen het gekozen capabilityschema. Maak regressiegevallen waarin één vereist slot ontbreekt, een waarde klopt maar het type niet, of de verkeerde entiteit hetzelfde type heeft. Een hoge capabilityaccuracy is geen complete taakaccuracy.

## Vergelijking

Vergelijk regels/lexicale matching met dezelfde binder, cosine retrieval met dezelfde binder, een lineaire head, een MLP en een echte kandidaatconditionele/bilineaire selector. Geef alle routes dezelfde beschikbare schema's en context. Een fixed-class head krijgt een expliciete unseen/abstentionroute. Voeg de bestaande ACRE-keuzeroute toe wanneer de preflight die ondersteunt. Meet een lokaal beschikbaar generatief model met constrained output als referentie, zonder cloudcalls of downloads.

Pas confidence-/abstentiondrempels alleen op calibration aan. Primaire uitkomst: correcte autonome complete taakdekking bij selectief foutenrisico hoogstens 2%, inclusief onzekerheidsbovengrens. Vergelijk ook complete accuracy over alle queries en coverage-riskcurves.

## Vooraf te hanteren criteria

De kleine selector moet tegenover de beste eenvoudige baseline minstens 5 procentpunt correcte taakdekking winnen, met een gepaard 95%-interval boven 0 bij dezelfde risicogrens. De generatieve deelclaim vereist een non-inferioriteitsmarge van 3 procentpunt in complete kwaliteit én minstens 2x winst in gemeten end-to-end p95. Plan de steekproef op die marges. Ontbreekt de generatieve baseline, blijft die deelclaim INCONCLUSIVE. Rapporteer embeddingkosten en headkosten afzonderlijk; de brongrens van 75 ms is een te toetsen extra criterium, geen aangenomen eigenschap.

Lees gericht `research/track1/h01_cns/`, `src/acre/developer_platform/decision_maker.py` en de registry-/schemacode. Eindig met welke selector en binder aantoonbaar nodig zijn, inclusief fouten op ongeziene capabilities.
