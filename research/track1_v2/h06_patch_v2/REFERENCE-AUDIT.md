# Reference Audit — H6 v2: Gerichte UI-patches met een eerlijke regeneratiebaseline

**Track ID:** `h06_patch_v2`  
**Datum:** 2026-10-25  
**Referentiedocument:** `research/research-track1.md`  
**Actuele SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Vorige Resultaten & Integratie-Audit:** `research/track1/h06_patch/result.json`, `research/track1/integration/evidence-matrix.json`

---

## 1. Doel en Referentiecontext

Dit document auditeert de claims rond **Hypothese H6 (IG-Patch / Incrementele UI-Patches)** in het Gemini-rapport `research/research-track1.md`, adresseert de kritiekpunten uit de H1–H12 integratie-audit (`evidence-matrix.json`), en legt de wetenschappelijke fundering vast voor het v2-onderzoek.

---

## 2. Tekstuele Citaten en Analyse uit het Referentierapport

### 2.1 De H6 Stelling en Generatieve UI-Kritiek (Sectie 1.1 en Tabel 1)
> *"Wanneer een LLM wordt gebruikt om een JSON-toolcall, een data-AST of een UI-patch te genereren, wordt een continu hoog-dimensionaal taalmodel gedwongen om via sequentiële token-sampling—vaak ondersteund door grammar-constrained decoding—een pad te zoeken naar een discrete beslissing die wiskundig veel compacter is... Schijnbaar Generatieve Agent-Taak: UI-Patching & State Mutation $\rightarrow$ Werkelijke Wiskundige Probleemklasse: Discrete Graph Diffing & Atomic Mutation Selection."*

**Audit-oordeel:**
Deze wiskundige herformulering is conceptueel valide: een UI-mutatie over een vaste componentenbibliotheek (React/shadcn) met discrete operaties (`add`, `update`, `remove`, `rebind`) hoeft niet te worden uitgeschreven via ongeconditioneerde autoregressieve token-generatie.

### 2.2 De IG-Patch Architectuurbeschrijving (Sectie 4.2 / H6)
> *"H6 — Incrementele Graph-Conditioned UI-Patch Selector (IG-Patch): Het dynamisch bijwerken van een applicatie-interface op basis van nieuwe extracties of conflicten gebeurt in generatieve UI-frameworks zoals OpenUI door een LLM bij elke beurt een volledige OpenUI Lang component-stream te laten uitschrijven. IG-Patch herformuleert dit naar Discrete Graph Diffing: elke actieve React/shadcn-componentinstantie is in de ACRE-graph gekoppeld via een RENDERED_AS-edge. Wanneer een run de toestand van een veld wijzigt (bijvoorbeeld het ontstaan van twee tegenstrijdige HAS_VALUE-kandidaten), evalueert de MediaPipe Decision Maker (ChoiceQuestion en ScoreQuestion) uitsluitend de dirty subgraph en kiest deterministisch een gerichte JSON-patch uit een vast register van circa vijfentwintig atomaire UI-mutaties. Hierdoor verdwijnt het generatieve taalmodel volledig uit de weergavelus, met als enige beperking dat geen geheel nieuwe, ongeregistreerde visualisatietypes buiten de componentbibliotheek kunnen worden bedacht."*

**Audit-oordeel & Falsificatiepunten:**
1. **Fictieve Modellen:** Het rapport noemt OpenUI aangestuurd door *Gemma-4-E4B-it*. Dit model bestaat niet.
2. **Echte MediaPipe Decision Maker beschikbaarheid:** In de v1-uitvoering werd de decision route gesimuleerd via Python heuristieken. De integratie-audit merkte terecht op: *"Geen graphwinst; DecisionRoute is heuristisch"*. In v2 gebruiken we de **werkelijk lokaal aanwezige MediaPipe LiteRT LM backend** (`.cache/genui-models/gemma-decision/embeddinggemma-2-text-270m.litertlm`) en benoemen we eventuele heuristieken expliciet.
3. **Oneerlijke Regeneratiebaseline in v1:** In v1 verving de baseline `FullRegenerationBaseline` moedwillig alle ID's (`id="regen-..."`), waardoor stateverlies gegarandeerd 100% was. De integratie-audit concludeerde: *"Volledige vervanging/stateverlies is ingebouwd in regeneratiebaseline; geen sterke generatieve vergelijking. Suggested execution status for full reference hypothesis: PARTIAL"*.
   In v2 bouwen we een **sterke, statebewuste regeneratiebaseline** die dezelfde oude spec, stabiele ID's en deterministische reconciliatie krijgt als de patch-engine, zodat we eerlijk meten of incrementele patching werkelijk een meerwaarde biedt boven regeneratie met diffing.

---

## 3. De Twee Centrale Onderzoeksvragen voor H6 v2

1. **Vraag 1 (Patching vs. Regeneratie):**  
   *Wat is de meerwaarde van incrementele UI-patches ten opzichte van sterke, statebewuste regeneratie wanneer beide methoden stabiele ID's en deterministische reconciliatie gebruiken?*  
   - Biedt patching een superieur behoud van delicate clientstate (scrollpositie, focus, onopgeslagen formulierinvoer, geopende accordions/panelen)?  
   - Is de end-to-end p95 latentie van patching minimaal $2\times$ lager dan regeneratie?

2. **Vraag 2 (Deterministisch vs. Geleerd):**  
   *Biedt een geleerde selector (text-only of graph-geconditioneerd via LiteRT/MLP) een aantoonbare meerwaarde ($\ge +3$ procentpunt complete taakaccuratesse, 95%-BI $> 0$) boven een deterministische boom-compositor met ordinale/titel-gebaseerde diffing?*  
   - Als text-only en graph-geconditioneerde selectors gelijk presteren, is de meerwaarde van graph-conditionering onbewezen.  
   - Als de deterministische compositor gelijk of beter presteert, adviseren we het behoud van de eenvoudige deterministische baseline zonder neurale complexiteit.

---

## 4. Benchmark- en Fixture-Verbeteringen in v2

Conform de v2-prompt worden de volgende harde methodologische verbeteringen geïmplementeerd:
- **Meerbeurtsepisodes (Multi-turn):** Evaluatie over sequenties van 2 tot 4 opeenvolgende mutaties op dezelfde UI-sessie, waarbij ID-stabiliteit, stale state en rollback van ongeldige mutaties expliciet worden getoetst.
- **Rijke, Gescheiden Clientstate:**
  - `focus`: Actieve DOM-focus op een specifiek invoerveld (`#input-naam`).
  - `dirty_form`: Niet-opgeslagen getypte tekst in een formulierveld.
  - `scroll`: Scrollpositie / tabelpagina in een data-tabel.
  - `selection`: Geselecteerde rij of actief gekozen plan in een pricing-tabel.
  - `open_panels`: Geopende accordions of details-panelen (`#details-provenance`).
- **Gegroepeerde Splits (Family-stratified):**
  Splitsing op 5 onafhankelijke workflow- en componentcombinatiefamilies (`wf_analytics`, `wf_projects`, `wf_admin`, `wf_crm`, `wf_pricing`), zodat er geen sprake is van template- of rijniveau-lekkage.
- **Geïsoleerde Playwright Browserfixture:**
  Naast de formele stateharness valideren we de client-ervaring in een echte headless Chromium browser via Playwright om te bewijzen dat DOM focus, form inputs en selection intact blijven na patchapplicatie.
