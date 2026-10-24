# H3 v2 — routeren bij gelijk risico en echte routekosten

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h03_cev_v2`. Schrijfmappen: `research/track1_v2/h03_cev_v2/` en `.cache/research-track1/h03_cev_v2/`.

## Vraag

Verlaagt gescheiden technische en semantische risicoschatting de totale escalatielast bij aantoonbaar gelijk semantisch risico én niet-triviale autonome dekking? Houd de waarde van deterministische versiecontrole apart van de waarde van geleerde heads en IPS/DR.

## Verplichte correcties

Begin met de gereviseerde H3-code en tests voor labelmaskering, veilige abstention en herbeoordeling na REOBSERVE. Controleer dat nul autonome acceptaties FAR=null opleveren en geen positieve veiligheidsscore. Log elke werkelijk gevolgde route, inclusief herhaalde routeraanroepen, review en LLM na refresh, retries en readbacks. Bereken kosten uit deze events; een initiële routeclassificatie is geen telling van LLM-calls.

Maak een expliciete semantische auditbron onafhankelijk van technische readback. Gebruik waar beschikbaar bevroren lokale traces met onafhankelijke labels. Een geïsoleerde SQLite-foutinjectieproef mag technische correctheid toetsen. Perfecte simulatorreview/LLM is een oracle-ceiling; meet daarnaast realistische fout- en kostenmodellen als gevoeligheidsanalyse, zonder ze als echte LLM-kwaliteit te presenteren.

## Baselines en splits

Vergelijk deterministische guards met vaste reviewregels; één gekalibreerde score; twee naïeve heads; twee heads met auditselectiecorrectie. Alle krijgen dezelfde harde guards, refreshmogelijkheid, informatie, routeopties en budgetten. Splits chronologisch op sessie-/bronfamilie; kalibreer op een aparte periode en test ook drift.

Leg auditselectiekans en actieselectiekans afzonderlijk vast. Valideer observation masking met gradiënttests. IPS/DR identificeert geen uitkomst voor nooit gekozen acties zonder overlap/positiviteit. Rapporteer welk causaal doel identificeerbaar is en beperk claims bij gebrek aan overlap.

## Meting en criteria

Primaire veiligheidsmaat: inhoudelijk foutieve geverifieerde autonome commits / alle geverifieerde autonome commits, inclusief commits na refresh. Rapporteer daarnaast pogingen, technische failures/UNKNOWN, dekking, correcte autonome dekking en totaal taaksucces. Toon reviewaantallen, volledige LLM-calltelling en een vooraf vastgelegde kostenfunctie; splits echte tijden van gesimuleerde kosten.

Kalibreer op maximaal 2% selectief semantisch risico met een passende 95%-bovengrens. Vereis minimaal 20% autonome taakdekking; nulacceptatie mag niet slagen. De hoofdclaim vereist minimaal 35% reductie in vooraf gewogen LLM-plus-reviewlast tegenover de beste eenvoudige veilige baseline, met gepaard 95%-interval boven 0 en zonder meer dan 2 procentpunt verlies in volledig taaksucces. Als de veilige baseline zelf geen bruikbare coverage haalt, verbeter data/kalibratie of rapporteer INCONCLUSIVE; verlaag de lat niet achteraf.

Lees `research/track1/h03_cev/`, runtime-, review- en decisioncontracten. Eindig met een gebeurtenisniveau-kostenvergelijking en de afzonderlijke bijdrage van guards, heads en DR.
