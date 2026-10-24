# H4 v2 — schema-matching zonder identieke profielvingerafdrukken

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h04_dbsa_v2`. Schrijfmappen: `research/track1_v2/h04_dbsa_v2/` en `.cache/research-track1/h04_dbsa_v2/`.

## Vraag

Wanneer voegen embeddings en relationele context iets toe boven sterke statistische schema-matching? Toets de oorspronkelijke geleerde Gated-MLP-/globale-aligneringsclaim apart van een handgewogen hybride matcher.

## Data

Gebruik bij voorkeur een lokaal beschikbare publieke matchingbenchmark of onafhankelijk gemaakte bron-/targettabellen met geauditeerde labels. Controleer licentie en datasetversie. Kopieer nooit bronstatistieken, samplewaarden of profielen als targetinput. Bereken profielen uit afzonderlijke datasteekproeven. Een aanvullende generator maakt onafhankelijke populaties met veranderde marges, ontbrekende waarden, verschillende coderingen en overlap die niet bij voorbaat de koppeling onthult.

Split alle varianten van een seedtable, database en schemafamilie samen. Test clean, ondoorzichtige namen, distribution shift, gelijkende distributies met andere betekenis, vreemde sleutels, unmatched kolommen en many-to-one. Definieer vooraf welke transformaties ondersteund zijn; behandel concat/splitsing niet alsof het 1-op-1 matching is.

## Methoden

Vergelijk sterke lexicale/typebaseline, StatsOnly, embedding-only, stats+embedding en stats+embedding+structuur. Gebruik dezelfde kandidaatsets, unmatched-optie en globale toewijzingsprocedure. Toets pas daarna geleerde gewichten/Gated MLP tegenover vaste gewichten. Meet Hungarian tegenover Sinkhorn alleen indien de onderzoeksvraag die meerwaarde nodig heeft.

Een structuurvariant mag uitsluitend relaties gebruiken die werkelijk vóór matching beschikbaar zijn. Geen targetlabels of perfecte alignering in buurtfeatures. Voeg een ablatie met verstoorde foreign keys toe. Een sterk StatsOnly-resultaat is een geldige uitkomst, geen reden om de baseline te verzwakken.

## Meting en criteria

Meet macro-F1 per onafhankelijke database/schemafamilie, volledige mappingcorrectheid, null/unmatched-precision, recall en fouten per datatype/shift. Rapporteer selectief geaccepteerde mappings en reviewlast apart. Meet featureberekening, embedding, matrixscoring en globale assignment; vergelijk koude en warme cache voor alle routes gelijk.

De hybridedeelclaim vereist minimaal +3 F1-punt boven de beste eenvoudige baseline met een 95%-interval boven 0. De structuurdeelclaim vereist daarboven minimaal +2 F1-punt in vooraf vastgelegde relationeel ambigue gevallen, zonder meer dan 1 punt verlies op het totale testcorpus. Ontbreekt de publieke referentietoets met SOTAB-SM/Magneto of equivalent, claim geen bevestiging van die bronvergelijking. Kies bij gelijkwaardige kwaliteit de eenvoudigste/sneller gemeten methode.

Lees `research/track1/h04_dbsa/` en de getypeerde schema-/graphcontracten. Lever ook een foutanalyse waarin StatsOnly wint of alle methoden terecht abstainen.
