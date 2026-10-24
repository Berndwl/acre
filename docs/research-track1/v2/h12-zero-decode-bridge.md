# H12 v2 — prefill-logits, één-tokenkeuze en generatie onderscheiden

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h12_logits_v2`. Schrijfmappen: `research/track1_v2/h12_logits_v2/` en `.cache/research-track1/h12_logits_v2/`.

## Vraag

Hoeveel kwaliteits-/latencywinst levert directe logitkeuze of één-tokenkeuze bij begrensde beleidsbeslissingen? Welke prefixcache-/explanationfunctionaliteit ondersteunt de daadwerkelijk beschikbare runtime? Behandel echte zero-decode en één-token constrained generatie als verschillende routes.

## Preflight en routes

Controleer modelassets, tokenisatie van kandidaataliassen, runtimeversie, endpointbereikbaarheid en officiële logit-/cache-API's. Een niet-actieve bestaande server is een dependency; herstart die niet. Een gevonden modelbestand bewijst geen werkende endpoint. Implementeer geen test die ten onrechte modelkwaliteit afkeurt bij een ontbrekende server; houd readiness en modeltests apart.

Definieer routes: sterke regels waar beleid exact beslisbaar is; echte bi-encoder met correct gemanifesteerd model; bestaande decisionprovider; echte prefill-logits indien bereikbaar; één-token constrained generatie; korte constrained JSON-generatie; voldoende ruime reasoning+antwoordgeneratie. Gebruik alleen lokaal aanwezige, geautoriseerde modellen. Geen willekeurige MiniLM-/hashfallback onder een Gemma-modelnaam.

Bij `n_predict=1` heet de route één-tokenkeuze. Claim zero-decode alleen met runtimebewijs dat geen vervolgtoken wordt gegenereerd. Gebruik voor keuze, confidence en voorspelset dezelfde beslisscores. Priorcorrectie/temperature/aliases worden uitsluitend op train/dev/calibration gekozen. Ontbrekende kandidaatlogits zijn ontbrekende data, niet stil ingevulde floors zonder diagnose.

## Data en eerlijke baselines

Maak een vooraf bevroren begrensde beleidsbenchmark met onafhankelijke intent-, toestand-, negatie-, conjunctie- en OOD-families. Splits per beleids-/templatefamilie. Randomiseer opties/aliassen en test kandidaatpositie-invariantie. Geen labels uit promptvolgorde afleiden. Geef alle modellen dezelfde beleidsregels, toestand en kandidaatinformatie.

Zorg dat de generatieve baselines genoeg budget hebben om hun gevraagde antwoord af te maken; meet truncatie, parsefouten, redeneertokens en antwoordtokens apart. Kies budget op dev, niet op test. Een onparseerbaar antwoord wordt expliciet failure/abstention, geen eerste kandidaat. Voeg een korte antwoordroute toe zodat de winst niet uitsluitend “één letter versus lange CoT” meet.

## Kalibratie, cache en criteria

Gebruik voor conforme sets een expliciete held-out kalibratieset, score/quantiel en gerapporteerde aannames. 90% modelmassa is alleen een credible/mass set. Meet top-1 accuracy, complete beslisjuistheid, ECE/Brier, werkelijke setcoverage en setgrootte. Ongekalibreerde confidence rechtvaardigt geen uitvoeringsrecht.

Kwaliteits-/latencyclaim: binnen 3 procentpunt van de beste korte generatieve route met een gepaard 95%-interval dat non-inferioriteit ondersteunt, én minimaal 2x lagere volledige p95. Toets afzonderlijk de oorspronkelijke CoT-vergelijking. Voor een 90%-setclaim moet de vooraf gekozen kalibratiemethode geldig zijn en de testcoverage met onzekerheid worden beoordeeld; overschrijdingen worden niet weggepoetst.

Meet model laden, prewarm, prefill, werkelijk decodewerk, priorberekening, transport en eindtotaal. Bewijs cachehergebruik met runtimecounters en prefix-/modelidentiteit binnen dezelfde runtime. Geen veronderstelde cross-runtime-KV-overdracht. Lazy explanation vereist dezelfde beslissing en bewijscontext; meet cachehits en semantische consistentie apart.

Lees `research/track1/h12_logits/` en de actuele decision-/runtimeadapters. Een beperkte ondersteunde één-tokenroute mag als deelresultaat slagen terwijl de oorspronkelijke zero-decodebrug INCONCLUSIVE blijft.
