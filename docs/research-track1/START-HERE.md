# Research-track1 parallel uitvoeren

Dit pakket bevat **12 zelfstandige prompts voor H1–H12**, een gedeeld protocol, een optionele coöperatieve compute-runner en een integratieprompt voor achteraf. Er worden nu geen onderzoekstracks gestart en er zijn geen modellen getraind.

## Zo start je

1. Plaats het volledige Gemini-rapport als `research-track1.md` in de repositoryroot. Dat bestand is bewust niet door deze setup aangemaakt of overschreven.
2. Start aparte agents/chats in **dezelfde huidige repo-checkout**. Geef elke agent precies één onderstaande starttekst. Iedere track heeft exclusieve schrijfmappen; de bestaande runtime/UI blijft read-only.
3. Start zo veel research-/codeagents als jouw app/abonnement ondersteunt. Begin eventueel met 3–4 en voeg daarna de rest toe. Er is geen inhoudelijke verplichte wachtrij tussen H1–H12.
4. Zware inference, training en metingen worden door deelnemende jobs via één compute-lease geserialiseerd. Dat is geen serialisatie van alle agents: lezen, bouwen, data voorbereiden en lichte tests kunnen doorgaan.
5. Geef pas na de gewenste outputs de integratieprompt aan een aparte agent.

De projectreferentie hoeft niet in de prompt te worden geplakt; de agent leest het lokale bestand. De promptset gebruikt de huidige working tree als bron, niet alleen HEAD. Een nieuwe worktree van de default branch kan hier essentiële niet-gecommitte code missen.

## Kopieerbare startteksten

### H1: Capability- en argumentselectie zonder vrije generatie

```text
Lees docs/research-track1/prompts/h01-cns-compiler.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h01_cns/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H2: Extractie die eerdere correcties benut

```text
Lees docs/research-track1/prompts/h02-correction-memory.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h02_sgc/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H3: Technische fouten en semantische fouten apart routeren

```text
Lees docs/research-track1/prompts/h03-dual-risk-routing.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h03_cev/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H4: Distributie- en structuurbewuste schema-matching

```text
Lees docs/research-track1/prompts/h04-schema-matching.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h04_dbsa/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H5: DOM en lokale beeldregio’s voor robuuste webextractie

```text
Lees docs/research-track1/prompts/h05-dom-vision-grounding.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h05_dom/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H6: Gerichte UI-patches uit taaktoestand

```text
Lees docs/research-track1/prompts/h06-incremental-ui-patches.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h06_patch/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H7: Latente transitievoorspelling boven ACRE-toestanden

```text
Lees docs/research-track1/prompts/h07-latent-effect-model.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h07_latent/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H8: Directe spraak-naar-keuze zonder volledige transcriptie

```text
Lees docs/research-track1/prompts/h08-direct-audio-routing.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h08_audio/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H9: Bronconflicten en temporele verschillen onderscheiden

```text
Lees docs/research-track1/prompts/h09-graph-conflict-nli.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h09_nli/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H10: De nuttigste verduidelijkingsvraag selecteren

```text
Lees docs/research-track1/prompts/h10-active-clarification.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h10_eger/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H11: Geselecteerde escalaties benutten voor lokale distillatie

```text
Lees docs/research-track1/prompts/h11-verification-gated-distillation.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h11_distill/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

### H12: Beslissen uit prefill/logits zonder vrije decode

```text
Lees docs/research-track1/prompts/h12-zero-decode-bridge.md en voer die opdracht volledig uit. Lees eerst het daarin genoemde COMMON.md en research-track1.md. Je exclusieve outputmap is research/track1/h12_logits/. Andere agents werken tegelijk; volg de scope- en compute-afspraken. Bouw, test en evalueer zelfstandig, en rapporteer ook een negatieve of onbesliste uitkomst eerlijk.
```

## Integratie na afloop

```text
Lees docs/research-track1/INTEGRATE.md en voer de kritische integratie uit op basis van de aanwezige resultaten. Houd ontbrekende of onvergelijkbare tracks zichtbaar. Gebruik uitsluitend research/track1/integration/ voor je wijzigingen; doe nog geen productwijzigingen.
```

## Wat is vooraf afgesproken?

- Schrijfeigendom en JSON-contract: [COMMON.md](COMMON.md).
- Machinaal overzicht: [manifest.json](manifest.json).
- Hashes van geselecteerde bestaande bronbestanden: [BASELINE.json](BASELINE.json).
- Runner: `scripts/research_track1/run_isolated.py`.
- Geen afhankelijkheid van een andere track om een eerste MVP te kunnen bouwen.
- Geen gedeelde package-installaties, runtimewijzigingen, serverherstarts of git resets.
- Geen beloofde milliseconden, modelkwaliteit of formele garanties uit het Gemini-rapport overnemen.

## Compute-runner

```powershell
.venv/Scripts/python.exe scripts/research_track1/run_isolated.py --track h01_cns --resource compute --timeout 45 -- .venv/Scripts/python.exe research/track1/h01_cns/run.py --help
```

Pas het childcommando aan aan de CLI die de trackagent daadwerkelijk bouwt. De setup maakt die twaalf research-implementaties niet alvast fictief aan. De runner retourneert 75 bij een bezette lease; de agent kan dan aan andere onderdelen verder werken.

De lock geldt voor **alle deelnemende zware jobs**, ook CPU-latencymetingen, om onderlinge benchmarkverstoring te beperken. Bestaande externe modelservers vallen er niet onder en moeten door de meetagent als achtergrondbelasting worden geregistreerd. De runner is geen beveiligingssandbox of automatische VRAM-planner.

## Voortgang bekijken

```powershell
.venv/Scripts/python.exe scripts/research_track1/status.py
```

Dit leest alleen de twaalf eigen resultaatbestanden. `NOT_STARTED` betekent dat nog geen outputmap bestaat; `OUTPUT_PRESENT` betekent dat er bestanden zijn maar nog geen compleet resultaatcontract. Het is geen realtime agentscheduler. De referentiestatus wordt apart getoond.

De runner is gecontroleerd met vijf gerichte tests: exitcodes/omgeving/metadata, exclusieve compute naast vrij licht werk, lockherstel na een beëindigd holderproces, afwijzen van ongeldige trackpaden en twaalf verschillende bestaande prompt-/outputpaden.

Bij worktrees is expliciet dezelfde `ACRE_RESEARCH_COORDINATION_ROOT` vereist én een door de gebruiker voorbereide gelijke snapshot van relevant niet-gecommit werk. Gebruik de standaard gedeelde checkout als die voorbereiding er niet is.

