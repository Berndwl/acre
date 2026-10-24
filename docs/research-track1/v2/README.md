# Research-track1 v2: twaalf uitvoerbare onderzoeksprompts

Deze reeks verwerkt de audit van H1-H12. De oorspronkelijke prompts en resultaten blijven behouden. Er worden met het aanmaken van dit pakket geen onderzoekstracks gestart.

Gebruik per chat één starttekst hieronder. Werk vanuit de huidige checkout. Elke prompt leest hetzelfde [protocol](COMMON.md), de werkelijke [referentie](../../../research/research-track1.md) en het [auditrapport](../../../research/track1/integration/SUMMARY.md). Plak alleen een starttekst wanneer de chat toegang tot deze repository heeft; voeg buiten deze omgeving de inhoud van COMMON.md en de trackprompt samen toe.

De hoofdverbeteringen zijn: een readinesscontrole vóór het experiment, echte modelinputs zonder goldlekkage, onafhankelijke groepssplits, sterke gelijk behandelde baselines, volledige latency en routekosten, expliciete onzekerheid en programmatische verdicts. De numerieke stop/go-drempels zijn voorgestelde onderzoekskeuzes; ze voorspellen geen uitkomst. Leg gemotiveerde aanpassingen vóór tuning vast.

Nieuwe outputs staan uitsluitend onder `research/track1_v2/`; caches krijgen unieke v2-ID's. De meegeleverde launcher gebruikt dezelfde compute-lock als de oude tracks. Hij start geen servers, installeert geen modellen en is geen beveiligingssandbox.

## Kopieerbare startteksten

### H1 — Capability- en argumentselectie zonder vrije generatie

[Volledige prompt](h01-cns-compiler.md)

```text
Lees docs/research-track1/v2/h01-cns-compiler.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h01_cns_v2. Schrijf alleen in research/track1_v2/h01_cns_v2/ en .cache/research-track1/h01_cns_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H2 — Extractie die eerdere correcties benut

[Volledige prompt](h02-correction-memory.md)

```text
Lees docs/research-track1/v2/h02-correction-memory.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h02_sgc_v2. Schrijf alleen in research/track1_v2/h02_sgc_v2/ en .cache/research-track1/h02_sgc_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H3 — Technische fouten en semantische fouten apart routeren

[Volledige prompt](h03-dual-risk-routing.md)

```text
Lees docs/research-track1/v2/h03-dual-risk-routing.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h03_cev_v2. Schrijf alleen in research/track1_v2/h03_cev_v2/ en .cache/research-track1/h03_cev_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H4 — Distributie- en structuurbewuste schema-matching

[Volledige prompt](h04-schema-matching.md)

```text
Lees docs/research-track1/v2/h04-schema-matching.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h04_dbsa_v2. Schrijf alleen in research/track1_v2/h04_dbsa_v2/ en .cache/research-track1/h04_dbsa_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H5 — DOM en lokale beeldregioâ€™s voor robuuste webextractie

[Volledige prompt](h05-dom-vision-grounding.md)

```text
Lees docs/research-track1/v2/h05-dom-vision-grounding.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h05_dom_v2. Schrijf alleen in research/track1_v2/h05_dom_v2/ en .cache/research-track1/h05_dom_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H6 — Gerichte UI-patches uit taaktoestand

[Volledige prompt](h06-incremental-ui-patches.md)

```text
Lees docs/research-track1/v2/h06-incremental-ui-patches.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h06_patch_v2. Schrijf alleen in research/track1_v2/h06_patch_v2/ en .cache/research-track1/h06_patch_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H7 — Latente transitievoorspelling boven ACRE-toestanden

[Volledige prompt](h07-latent-effect-model.md)

```text
Lees docs/research-track1/v2/h07-latent-effect-model.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h07_latent_v2. Schrijf alleen in research/track1_v2/h07_latent_v2/ en .cache/research-track1/h07_latent_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H8 — Directe spraak-naar-keuze zonder volledige transcriptie

[Volledige prompt](h08-direct-audio-routing.md)

```text
Lees docs/research-track1/v2/h08-direct-audio-routing.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h08_audio_v2. Schrijf alleen in research/track1_v2/h08_audio_v2/ en .cache/research-track1/h08_audio_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H9 — Bronconflicten en temporele verschillen onderscheiden

[Volledige prompt](h09-graph-conflict-nli.md)

```text
Lees docs/research-track1/v2/h09-graph-conflict-nli.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h09_nli_v2. Schrijf alleen in research/track1_v2/h09_nli_v2/ en .cache/research-track1/h09_nli_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H10 — De nuttigste verduidelijkingsvraag selecteren

[Volledige prompt](h10-active-clarification.md)

```text
Lees docs/research-track1/v2/h10-active-clarification.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h10_eger_v2. Schrijf alleen in research/track1_v2/h10_eger_v2/ en .cache/research-track1/h10_eger_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H11 — Geselecteerde escalaties benutten voor lokale distillatie

[Volledige prompt](h11-verification-gated-distillation.md)

```text
Lees docs/research-track1/v2/h11-verification-gated-distillation.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h11_distill_v2. Schrijf alleen in research/track1_v2/h11_distill_v2/ en .cache/research-track1/h11_distill_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

### H12 — Beslissen uit prefill/logits zonder vrije decode

[Volledige prompt](h12-zero-decode-bridge.md)

```text
Lees docs/research-track1/v2/h12-zero-decode-bridge.md en voer de onderzoeksopdracht uit. Lees eerst docs/research-track1/v2/COMMON.md, research/research-track1.md en de auditbevindingen voor deze track. Je track-ID is h12_logits_v2. Schrijf alleen in research/track1_v2/h12_logits_v2/ en .cache/research-track1/h12_logits_v2/. Voer eerst de readinesscontrole uit en registreer het plan vóór tuning. Gebruik voor inference, training en benchmarks de v2-launcher met de gedeelde compute-lease. Bewijs ontbrekende setup concreet; vervang modellen niet door verborgen simulaties. Lever de afgesproken artefacten op en leid het verdict af uit de echte metingen.
```

## Voorbeeld van de gedeelde compute-lease

Nadat de trackagent een eigen run.py heeft gemaakt:

```powershell
.venv/Scripts/python.exe docs/research-track1/v2/run_isolated.py --track h01_cns_v2 --resource compute --timeout 45 -- .venv/Scripts/python.exe research/track1_v2/h01_cns_v2/run.py --help
```

Dezelfde launcher ondersteunt alle twaalf v2-ID's uit [manifest.json](manifest.json). Exit 75 betekent dat de compute-lease bezet was; werk dan aan inspectie, datavoorbereiding of lichte niet-gemeten tests. Oude en nieuwe meetreeksen mogen niet ongemerkt worden samengevoegd.

Na uitvoering: beoordeel per hoofd- en deelclaim wat werkelijk is onderzocht; combineer alleen compatibele, onafhankelijk getoetste contracten. Een winnaar van eenvoudige regels of retrieval is een valide eindresultaat.
