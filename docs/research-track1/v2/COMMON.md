# Research-track1 v2 — gedeeld protocol

Dit protocol hoort bij elk van de twaalf v2-prompts. Het doel is de hypothese eerlijk te toetsen, inclusief de mogelijkheid dat een eenvoudige baseline volstaat. Een positieve uitkomst is geen opleververeiste.

## Bronnen, scope en zelfstandige uitvoering

1. Lees `research/research-track1.md`: dit is de echte referentie, niet het ontbrekende bestand in de repositoryroot. Bereken de actuele SHA-256. Haal de exacte hypothese, architectuuraannames en falsificatiecriteria eruit en citeer lokale secties in `REFERENCE-AUDIT.md`.
2. Lees `research/track1/integration/SUMMARY.md`, de bevindingen voor jouw track in `evidence-matrix.json`, jouw oorspronkelijke prompt in `docs/research-track1/prompts/`, en de oude trackcode/resultaten. Behandel de audit als te controleren aanwijzingen, niet als gouden labels of een verplicht eindverdict.
3. Volg toepasselijke AGENTS.md. Verifieer relevante externe model-/API-/datasetclaims met primaire bronnen en raadpleegdatum. Maak onderscheid tussen bronclaim, eigen hypothese, eigen meting en nog ontbrekende toets.
4. Schrijf alleen in `research/track1_v2/<track_id>/` en `.cache/research-track1/<track_id>/`. De v2-ID staat in je prompt, bijvoorbeeld `h01_cns_v2`. Andere tracks, oude resultaten, gedeelde caches, productcode en prompts blijven read-only. Geen commits, stash/reset/clean, worktrees, serverherstart of proceskill.
5. Voer de opdracht zelfstandig uit. Start geen andere agents of chats. Wacht niet op andere tracks: maak waar nodig een eigen expliciete adapter. Vraag geen informatie die lokaal te vinden is. Ontbrekende middelen maken alleen de afhankelijke toets onvolledig; werk aan de rest door.

## Fase A — uitvoerbaarheid vóór het experiment

Maak `READINESS.json` met interpreter, dependencies, beschikbare lokale modelbestanden, echte model-ID/revision/checksum, API-signatuur, device/dtype, toegestane datasets, vrije resources, serverstatus en benodigde schrijf-/cachepaden. Controleer relevante hashes uit `docs/research-track1/BASELINE.json`. Leg afwijkingen vast; meng geen oude en nieuwe baseline stilzwijgend.

Gebruik bestaande omgevingen en modelassets read-only. Een eigen environment mag onder je eigen cache; wijzig de gedeelde .venv niet. Geen multi-GB downloads, betaalde endpoints, cloudcalls of uploads zonder expliciete bestaande toestemming. Een aanwezige sleutel is geen autorisatie. Hergebruik een bestaande lokale server alleen wanneer die taak daarvoor geautoriseerd is; start of herconfigureer hem niet. Gebruik voor elke SQLite-proef een expliciet eigen databasepad. Importeer geen globale app-/ENGINE-singleton om researchmodels of stores te laden.

Laat een microtest aantonen dat de beoogde input werkelijk door het bedoelde model loopt. Een andere input moet de inference-input beïnvloeden; goldlabels moeten ontoegankelijk zijn voor predict(). Als de echte route ontbreekt: rapporteer de concrete ontbrekende dependency. Implementeer en test contracten, maar vervang het model niet stilzwijgend door hashing, een oracle of aangenomen scores. Synthetische fixtures zijn geschikt voor gedragstests, niet voor een positief verdict over echte modelkwaliteit. Een simulator weerlegt evenmin een niet-uitgevoerd echt model.

## Compute en werkende startcommando's

Gebruik voor training, modelinference, zware CPU-taken en alle latency-/geheugenmetingen:

```powershell
.venv/Scripts/python.exe docs/research-track1/v2/run_isolated.py --track h01_cns_v2 --resource compute --timeout 45 -- .venv/Scripts/python.exe research/track1_v2/h01_cns_v2/run.py --help
```

Vervang de ID en zo nodig de tweede interpreter voor jouw track. Deze v2-launcher gebruikt dezelfde OS-lock en coördinatiemap als de oorspronkelijke runner, met eigen v2-cachepaden. De oorspronkelijke runner accepteert de v2-ID's niet. Exit 75 betekent bezette compute, geen model- of hypothesefout. Wacht hoogstens 60 seconden per poging; ga tussendoor door met onafhankelijk werk. Geneste compute-leases zijn verboden. Gebruik `--resource none` alleen voor lichte, niet-gemeten werkzaamheden.

De lease begrenst geen bestaande servers of niet-deelnemende jobs. Noteer achtergrondbelasting en threadcounts. Stop geen andere services. Maak modelkwaliteit en latencymetingen afhankelijk van uitvoerbaarheid; verzin bij ontbrekende resources geen vervangende modeltijden.

## Fase B — vooraf vastleggen

Schrijf vóór modelkeuze/tuning `PLAN.md`: primaire hypothese en aparte deelclaims, sterkste passende baselines, dataherkomst/licentie, informatie die elke methode krijgt, support-/compute-/zoekbudgetten, groepssplits, metriek, praktisch relevant effect, onzekerheidsinterval, risico-/coverage-eis en stop/go-regels. Leg seeds vast voor Python, NumPy, Torch, dataloaders en modeltraining; documenteer resterende nondeterminisme. Gebruik bij geleerde modellen standaard vijf trainingsseeds met dezelfde gepaarde episodes; gemotiveerde resourceafwijkingen horen in het plan.

De voorgestelde drempels in je trackprompt zijn vooraf gekozen besliscriteria, geen beloofde prestaties. Ontwerp de steekproef via power-/precisieplanning op onafhankelijke groepen. Een kleine pilot bepaalt haalbaarheid en variantie; hij wordt geen finale testset. Bevries train/dev/calibration/test vóór tuning. Groepeer verwante websites, templates, sessies, sprekers, toolfamilies en afgeleide mutaties. Audit exacte én genormaliseerde tekstoverlap, entiteits-/templateoverlap en tijdsvolgorde. Verdachte overlap vereist herstel of expliciete beperking, niet alleen een waarschuwing achteraf.

## Fase C — vergelijkbaarheid en toetsing

- Geef methoden dezelfde beslisinformatie, kandidaatsets, harde guards, supportvoorbeelden en uitvoeringsrechten. Goldlabels zijn uitsluitend beschikbaar in training/kalibratie en evaluatie, nooit als runtimefeature. Noem aanvullende informatie expliciet en ablateer die.
- Vergelijk de volledige architectuur met de beste eenvoudige baseline en met elke relevante losse component. Een gelijkspel toont geen meerwaarde. Implementeer een eerlijke beschermde generatieve baseline waar die voor de claim noodzakelijk en lokaal beschikbaar is. Ontbreekt die, beperk het verdict.
- Meet volledige semantische taakcorrectheid apart van candidate recall, syntaxis/schema, readback, selectiedekking en abstention. Exact betekent exacte grenzen/velden; IoU of partiële match krijgt een eigen naam. Bij nul noemer is de metric null met numerator/denominator, geen fictieve nul of perfecte accuracy.
- Rapporteer selectief risico én correcte autonome dekking bij dezelfde risicogrens. Kalibreer uitsluitend op calibration. Een set met 90% softmaxmassa is geen conformele garantie. Specificeer conformele methode, score, quantiel, aannames en aparte empirische testcoverage.
- Gebruik gepaarde verschillen en 95%-intervallen op het niveau van onafhankelijke bron-/sessiegroepen. Houd seedvariatie apart van datasteekproefonzekerheid. Geen significantieclaim uit alleen een gemiddelde of standaarddeviatie. Corrigeer of label exploratieve meervoudige analyses.
- Meet latency per methode: laden, preprocessing, embedding/ASR, retrieval, head, guards, executor/readback en eindtotaal. Warm/koud en cachehits afzonderlijk, volgorde gerandomiseerd of gecontroleerd. CPU/GPU correct synchroniseren. Geen gepoolde latency voor verschillende methoden of aangenomen milliseconden als eigen meting.
- Valideer eerst de evaluator met bewust foute voorspellingen, ontbrekende velden, onbekende uitkomsten en nulacceptatie. Test exports tegen ruwe tellers en herbereken alle aanbevelingscijfers uit dezelfde meetreeks.

## Resultaat en oplevering

Lever `READINESS.json`, `REFERENCE-AUDIT.md`, `PLAN.md`, `run.py`, relevante tests, `split-manifest.json`, `metrics.json`, `SUMMARY.md` en `result.json`. Grote data, modellen, voorspellingen en logs blijven in je eigen cache; kleine manifests bevatten hashes en verwijzingen. Geef exacte commando's zonder verborgen globale setup. Gebruik het veldcontract `acre.research.track-result/1` uit het oorspronkelijke COMMON.md, met jouw v2-ID; voeg `readiness`, `claim_results`, `acceptance_criteria` en `raw_artifacts` toe. Declareer werkelijk gebruikte modellen, geen geplande alternatieven.

Leid status en verdict programmatisch af; test de verdictlogica met positieve, negatieve, ontbrekende, mock- en nulnoemergevallen. COMPLETE betekent dat de vooraf afgesproken hoofdtoets echt is uitgevoerd. PARTIAL betekent dat deelwerk klaar is maar noodzakelijke data/modellen/baselines ontbreken. BLOCKED alleen als geen inhoudelijk werk verder mogelijk is. SUPPORTED vereist een echte, geldige hoofdtoets die alle vooraf gestelde relevante criteria haalt. NOT_SUPPORTED vereist een geldige hoofdtoets die de hoofdclaim voldoende precies weerlegt. Bij onvoldoende precisie, alleen synthetische smoke-data of een ontbrekende hoofdtoets: INCONCLUSIVE.

Rapporteer deelclaims afzonderlijk. Een nul- of negatief resultaat kan goed onderzoek zijn. Maak geen algemene veiligheids-, SOTA- of productiebeloftes uit een lokale proef. Eindig met één concrete vervolgkeuze: eenvoudige baseline behouden, gerichte vervolgproef, of gemotiveerde integratieaanvraag. Wijzig de productie-runtime niet.
