# Verplicht protocol voor alle research-track1-agents

Dit protocol geldt samen met de eigen H1–H12-prompt en toepasselijke AGENTS.md-instructies. Menselijke instructies blijven leidend.

## Doel en begrenzing

Onderzoek het Gemini-rapport in `research-track1.md` kritisch en voer een onafhankelijk, reproduceerbaar experiment uit. Het rapport bevat hypotheses, aannames en niet-gemeten cijfers. Bouw geen twaalf nieuwe productfeatures en presenteer simulaties niet als gevalideerde modelkwaliteit.

ACRE-beslisruntime, EmbeddingGemma-ranking, Python-keuzeroute en MediaPipe Decision Maker zijn aparte mechanismen. De graph is getypeerde toestand/provenance met optionele embeddingrelaties; hij is niet automatisch een getrainde GNN of betrouwbare waarheidsbron.

## Schrijfeigendom en versiebeheer

Elke agent mag uitsluitend schrijven in:
1. `research/track1/<eigen-track-id>/`;
2. `.cache/research-track1/<eigen-track-id>/`.

Het coördinatiehulpmiddel mag daarnaast zelf zijn lock/ownerbestand in de gedeelde coördinatiemap bijwerken. Agents bewerken die bestanden niet handmatig.

Alle bestaande `src/`, `tests/`, SDKs, frontends, lockfiles, gedeelde documenten en andere trackmappen zijn tijdens parallel onderzoek read-only. Maak geen root-`__init__.py`, gezamenlijke requirements of gedeelde conftest. Eigen tests staan onder je trackmap; zet de pytest-cache onder je eigen cachepad. Geen automatische commits, git reset/clean, stash, checkout, merges of worktrees. Geen serverherstart en geen proceskill om VRAM vrij te maken.

De huidige checkout bevat relevant niet-gecommit werk. Een nieuwe worktree vanaf HEAD of origin/main bevat dat niet vanzelf. De standaard voor deze set prompts is daarom één gedeelde checkout met exclusieve schrijfmappen. Eigen worktrees zijn pas passend nadat de gebruiker een volledige, gemeenschappelijke snapshot inclusief prompts, reference en relevante untracked code heeft voorbereid. Ook dan moet de compute-coördinatiemap voor alle worktrees dezelfde absolute locatie hebben.

`BASELINE.json` legt hashes van geselecteerde bestaande implementatiebestanden vast; dit is geen volledige of onveranderlijke repositorysnapshot. Controleer die hashes vóór een vergelijkbare meetreeks. Bij externe productwijzigingen: leg oude/nieuwe hashes vast, markeer de reeks als afwijkende baseline en meng resultaten niet stilzwijgend. Vraag niet aan andere agents om hun wijzigingen terug te draaien.

## Zelfstandig vooruitgang maken

Je hoeft niet op een andere H-track te wachten. Maak binnen je map een kleine adapter, fixture of simulator met expliciete herkomst. Een wens om later H1 en H2 te koppelen is geen dependency voor je eigen eerste experiment. Gebruik geen voorlopige outputs van een andere track als gouden labels of verborgen testdata.

Als de gebruiker de referentietekst nog niet heeft geplaatst, kun je broncode-audit, externe literatuurcontrole, contracts, tests en smoke-harness opzetten. Noteer `reference_present: false`. De volledige referentie-audit blijft dan onvoltooid.

## Omgevingen, modellen en data

- Gebruik een bestaande Pythonomgeving alleen read-only. Installeer niets in de gedeelde `.venv`.
- Maak benodigde eigen omgevingen onder `.cache/research-track1/<id>/venv/` met een reeds beschikbare interpreter.
- Gebruik bestaande modelbestanden/caches read-only; houd adapters, nieuwe assets en outputs track-lokaal. Noteer echte model-ID, revision/checksum, device en dtype. Geen gedeelde cachewijzigingen of modelvervanging.
- Verifieer officiële APIs en ondersteuning vóór je finetuning, logits, audio of export belooft.
- Publieke datasets mogen lokaal worden voorbereid na bron- en licentiecontrole. Leg versie/hash, labelaanvullingen en splits vast. Datasetlicentie is niet automatisch de code-licentie.
- Geen cloudtraining, betaalde endpoints, credentials of data-upload zonder bestaande expliciete gebruikersautorisatie. Een aanwezige sleutel is geen toestemming.
- Start niet eigenhandig multi-GB modeldownloads. Gebruik reeds aanwezige assets; ontbrekende assets komen als concrete dependency in je rapport.
- Grote data, JSONL/CSV, checkpoints en databases blijven in de eigen cache. Kleine manifests en resultaten gebruiken JSON/Markdown in de trackmap; de repo negeert o.a. JSONL, CSV en veel modelbestanden.
- Geef elke SQLite-store expliciet een eigen databasepad. Importeer geen webapp om impliciet globale productservices/databases te gebruiken.

## Compute en eerlijke metingen

Research, implementatie, datavoorbereiding en korte CPU-tests mogen parallel. **Modelinference, training, zware CPU-jobs en latency-/geheugenbenchmarks gebruiken één gezamenlijke exclusieve compute-lease.**

Vanuit de repo, voorbeeld voor H1:

```powershell
.venv/Scripts/python.exe scripts/research_track1/run_isolated.py --track h01_cns --resource compute --timeout 45 -- .venv/Scripts/python.exe research/track1/h01_cns/run.py --help
```

Voor kleine niet-gemeten taken kan `--resource none`; dit is geen route om inference of zware jobs buiten de lease te draaien. Vervang zo nodig de tweede Python door je eigen interpreter.

De runner:
- registreert runmetadata onder je eigen cache;
- houdt een cross-process OS-lock vast tot het childproces klaar is;
- stelt begrensde threadcounts en een eigen bytecode-/temppad in;
- geeft exitcode **75** als compute bezet blijft. Doe dan onafhankelijk werk en probeer later; noem het niet een model- of hypothesefout.

Dit is samenwerking tussen deelnemende jobs, **geen OS-sandbox en geen GPU-geheugenlimiet**. Een al draaiende modelserver of niet-deelnemend proces valt buiten de lock. Controleer werkelijk GPU-/CPU-gebruik vóór een benchmark, noteer achtergrondbelasting en rapporteer warm/cold apart. Stop bestaande services niet. Bij onvoldoende VRAM: verklein de eigen taak, gebruik een eerlijke CPU-route of rapporteer de resourcebeperking.

Voor verschillende worktrees: stel `ACRE_RESEARCH_COORDINATION_ROOT` bij elke agent in op hetzelfde absolute lockdirectory, bijvoorbeeld de oorspronkelijke repo-`.cache/research-track1/coordination`. De default is alleen gedeeld wanneer de agents dezelfde checkout gebruiken.

Start geen benchmark-harnas dat na het verkrijgen van een lease opnieuw de runner met dezelfde compute-lease aanroept.

Gebruik voor tests bijvoorbeeld:

```powershell
.venv/Scripts/python.exe -m pytest research/track1/h01_cns/tests -q -o cache_dir=.cache/research-track1/h01_cns/pytest
```

## Onderzoekshygiëne

- Primary sources met directe links en raadpleegdatum. Scheid gevonden resultaten, eigen hypothese en eigen meting.
- Zelfgemaakte fixtures bewijzen gedrag van het prototype, niet real-world kwaliteit.
- Vooraf vastgelegde train/dev/calibration/test-splits; groepeer verwante sites, templates, toolfamilies en sessies. Maak support/query episodes temporeel en lekvrij.
- Stem de baseline af op de taak: regels, lexicaal, klassieke ML, retrieval, bestaande decision-route, geschikte kleine specialist en sterke LLM waar beschikbaar.
- Houd input, kandidaatset, constraints en datatoegang gelijk. Vergelijk een goed beschermde conventionele implementatie, niet alleen een onbeschermde LLM-loop.
- Candidate recall en volledige semantische taakcorrectheid afzonderlijk meten. Typeveiligheid of een exacte bronsubstring is geen algemene inhoudelijke juistheid.
- Readbackcontrole, menselijke review en onafhankelijke semantische ground truth blijven gescheiden. UNKNOWN-uitkomsten niet wegpoetsen.
- Conformal setcoverage, verwachte loss en foutkans onder automatisch geaccepteerde acties zijn verschillende doelen. Specificeer aannames, steekproefomvang en onzekerheidsintervallen.
- Gelogde propensity is geen uitkomst voor nooit gekozen acties. Auditselectie en action selection zijn verschillende processen.
- Meet volledige pipeline en subfasen; model laden, cachehits, corpusgrootte en achtergrondbelasting vermelden. Geen generieke milliseconde-/VRAM-/energiebeloftes uit het rapport overnemen.
- Voor harde precondities, autorisatie en exacte versievergelijking blijft deterministische controle leidend.

## Verplichte oplevering en resultaatcontract

Maak in je eigen trackmap:
- `PLAN.md` vóór modelselectie/tuning: hypothese, verified assumptions, criteria, data en splits;
- eigen code/CLI en noodzakelijke tests, plus exacte reproducerende commando’s;
- `SUMMARY.md`: uitkomst, foutanalyse, prior art, beperkingen, nul-/negatieve resultaten en vervolgadvies;
- `result.json` met onderstaande structuur.

```json
{
  "format": "acre.research.track-result/1",
  "track_id": "h01_cns",
  "hypothesis_id": "H1",
  "execution_status": "COMPLETE",
  "verdict": "INCONCLUSIVE",
  "reference_present": true,
  "reference_sha256": null,
  "baseline_manifest": "docs/research-track1/BASELINE.json",
  "baseline_deviations": [],
  "question": "...",
  "implementation_paths": [],
  "commands": [],
  "sources": [
    {"url": "...", "checked_at": "YYYY-MM-DD", "supports": "..."}
  ],
  "datasets": [
    {"name": "...", "version": "...", "license": "...", "sha256": "...", "origin": "public", "split_manifest": "..."}
  ],
  "models": [
    {"id": "...", "revision": "...", "device": "...", "dtype": "...", "weights_frozen": true}
  ],
  "comparisons": [
    {
      "name": "...",
      "evaluation_scope": "synthetic_smoke",
      "split": "test",
      "n": 0,
      "metrics": {},
      "measurement_context": {},
      "artifacts": []
    }
  ],
  "limitations": [],
  "missing_dependencies": [],
  "integration_requests": [],
  "recommendation": "..."
}
```

`execution_status`: COMPLETE / PARTIAL / BLOCKED. `verdict`: SUPPORTED / NOT_SUPPORTED / INCONCLUSIVE. Een degelijk afgerond negatief experiment kan COMPLETE + NOT_SUPPORTED zijn. Een alleen synthetische smoke-proef bij een real-world hypothese krijgt geen SUPPORTED op basis van die smoke-proef.

Metrics hebben een expliciete eenheid, noemer, splitscope en waar passend interval. Gebruik `null` voor niet gemeten waarden, geen 0 of fictieve getallen. COMPLETE vereist de voor die track afgesproken empirische toets, niet alleen testcode of een ongeteste modeladapter.

Agents claimen geen onafhankelijke SOTA, zero hallucination, gegarandeerde <1%-writes of geverifieerde betekenis op basis van een lokale demo.

## Integratie

De agent met `INTEGRATE.md` komt pas na de relevante outputs. Tijdens de parallelfase past geen H-agent gedeelde productcode aan. Gewenste runtime-/UI-veranderingen worden voorstellen met motivatie en contractvoorbeeld in `integration_requests`, geen edits buiten de eigen map.

