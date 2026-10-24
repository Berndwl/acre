# H2 v2 — correctiegeheugen boven een sterke extractor

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h02_sgc_v2`. Schrijfmappen: `research/track1_v2/h02_sgc_v2/` en `.cache/research-track1/h02_sgc_v2/`.

## Vraag

Verbeteren 1–5 eerdere onafhankelijke correcties extractie op een nieuw brontemplate, en levert getypeerd graphgeheugen extra kwaliteit of robuustheid boven gewone correctieretrieval? Behandel “correcties helpen” en “graph is nodig” als twee aparte claims.

## Ontwerp

Gebruik onafhankelijke documenten met exacte karaktergrenzen, bedrag/waarde, valuta, eenheid en semantisch veld. Scheid document-/vendor-/templatefamilies en varianten. Supportdocumenten liggen aantoonbaar vóór queries; toekomstige correcties en querylabels zijn onzichtbaar. Beoordeel nieuwe templates, nieuwe vendors en drift afzonderlijk. Randomiseer kandidaatvolgorde en prijspositie. Voeg gevallen toe waarin “per stuk” of de laatste prijs niet het doelfeld is.

Gebruik de werkelijk beschikbare sterke extractor, bijvoorbeeld een lokaal GLiNER-model, plus een sterke deterministische veld-/eenheidbaseline. Een regelbaseline die alle kandidaten dezelfde confidence geeft en de eerste kiest is slechts een zwakke referentie. Identificeer echte modelbackend/revision en faal expliciet bij ontbrekende assets. Als grenslogits niet toegankelijk zijn, toets een reranker en claim geen interne logitsturing.

Vergelijk bij dezelfde kandidaatsets en K=0/1/3/5: sterke extractor zonder geheugen; field-aware kNN-retrieval; positieve/negatieve prototypes; prototypes plus symbolische metadata; volledige graphvariant. Geef retrieval dezelfde namespace-, field-, tenant- en provenancefilters. Schakel outliergating onafhankelijk aan/uit bij elke geheugenmethode om gating van graphopslag te onderscheiden.

De oude data gaven voor retrieval en SGC beide 100%. Maak de toets moeilijk genoeg voor een zinvolle vergelijking, maar verander de test niet totdat SGC wint. Gebruik vooraf bepaalde strata met foutieve menselijke correcties, een fout eerste supportvoorbeeld, conflicterende conventies, 0/1/2/meer corrupte labels en legitieme outliers. Een stressproef krijgt eigen n en foutmodel.

## Meting en criteria

Meet candidate recall, exact span-F1, volledige veldcorrectheid inclusief basis, correcte abstention, negatieve transfer en namespacelekkage. IoU is een aparte metric. Meet extractor-, embedding-, geheugentoegangs- en reranklatency per methode; pool geen latenties.

Claim A: minimaal +5 procentpunt exact span-F1 na vijf correcties tegenover de sterke extractor, met gepaard 95%-interval boven 0. Claim B: minimaal +3 procentpunt volledige veldcorrectheid boven de beste geheugenbaseline óf minimaal 25% relatieve foutreductie in een vooraf gekozen corruptiestratum, zonder meer dan 1 procentpunt schoon kwaliteitsverlies. Voor beide zijn onafhankelijke echte brondata nodig. Een gelijkspel of alleen fixturewinst ondersteunt graphmeerwaarde niet.

Lees `research/track1/h02_sgc/` en review-store/enginecontracten read-only. Geef aan of gewone retrieval, prototypes of graphgeheugen de eenvoudigste verdedigbare keuze is.
