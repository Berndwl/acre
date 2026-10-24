# H6 v2 — UI-patches met een eerlijke regeneratiebaseline

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h06_patch_v2`. Schrijfmappen: `research/track1_v2/h06_patch_v2/` en `.cache/research-track1/h06_patch_v2/`.

## Vraag

Wat is de eenvoudigste betrouwbare methode om bestaande UI-instanties gericht te wijzigen? Toets afzonderlijk de waarde van patches tegenover regeneratie en de extra waarde van een geleerde state-/graphgeconditioneerde selector tegenover deterministische diffing.

## Benchmark

Maak meerbeurtsepisodes met echte actuele UI-specs, stabiele component-ID's en gescheiden clientstate: selectie, scroll, focus, geopende panelen, dirty formulieren en bewerkingen op meerdere identieke componenten. Neem onbekende componenten en werkelijk ambigue doelen op. Splits op workflow-/prompttemplate-/componentcombinatiefamilie; geen rijniveau-shuffle van bijna identieke instructies.

Voer patchapplicatie uit in een eigen lokale stateharness; waar mogelijk valideer in een geïsoleerde browserfixture. Gebruik de bestaande runtime/renderer read-only als contractspecificatie. Een fixture zonder echte browser kan patchsemantiek toetsen maar geen volledige gebruikerservaring bewijzen.

## Methoden

Vergelijk deterministische compositor+diff, sterke statebewuste retrieval/rules, geleerde text-only selector en geleerde selector met state/graph. Gebruik een echte beschikbare decisionprovider wanneer je die als modelroute rapporteert; noem handgeschreven scoring heuristiek.

Maak twee regeneratiebaselines: naïeve volledige vervanging als diagnostische ondergrens en sterke statebewuste regeneratie met identieke oude spec, stabiele ID's, dezelfde informatie en deterministische diff/reconciliation. Geef beide dezelfde harde validatie en statepreserveringslaag waar die toepasbaar is. Geen baseline waarin stateverlies standaard wordt ingebouwd om patching te laten winnen. Een lokaal generatief model wordt alleen gebruikt als echt beschikbaar; anders blijft de generatieve vergelijking onvolledig.

## Meting en criteria

Meet semantisch correcte totale mutatie, patchvaliditeit, behoud van onaangeraakte clientstate, onbedoelde veranderingen, correcte verduidelijking/afwijzing en end-to-end p95. Zorg dat een geldige maar verkeerde patch faalt. Test ID-stabiliteit na opeenvolgende patches, stale state en rollback van ongeldige mutaties.

Patchingclaim: ten minste dezelfde complete taakkwaliteit binnen een marge van 2 procentpunt tegenover de sterke regeneratiebaseline, met aantoonbaar beter statebehoud of minimaal 2x lagere p95. Geleerde-selectorclaim: minimaal +3 procentpunt complete taakcorrectheid boven de beste deterministische baseline, 95%-interval boven 0, zonder extra onbedoelde mutaties. Vereis nul harde schema-/autorisatieovertredingen in de contracttests; presenteer dat niet als statistische productveiligheid. Als text-only en graph gelijk presteren, is graphmeerwaarde onbewezen.

Lees `research/track1/h06_patch/` en renderer-/UI-contracten. Lever bij een nulresultaat het herbruikbare patchprotocol en de regressiegevallen op, zonder neurale integratie te adviseren.
