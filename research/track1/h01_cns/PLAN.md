# Onderzoeksplan H1: Capability- en argumentselectie zonder vrije generatie (CNS Compiler)

**Track-ID**: `h01_cns`  
**Datum**: 2026-10-24  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/COMMON.md`  

---

## 1. Onderzoeksvraag en Doel

> **Vraag**: Kan een kleine selector op bevroren EmbeddingGemma 2-features capabilities, AST-templates en argumentbindingen verbeteren ten opzichte van regels, retrieval en bestaande decision-routes?

Vrije generatie van code, function calls of UI-trees door generatieve LLMs introduceert syntaxfouten, hallucinaties van entiteiten, schemainvaliditeit en non-determinisme. In ACRE is de architectuur gebaseerd op begrensde, getypte besluitvorming ("bounded decisions"):
1. De set capabilities en AST-templates is strikt geregistreerd.
2. Argumenten mogen uitsluitend binden aan geobserveerde, type-compatibele entiteiten uit de toestand/context (pointer-binding).
3. Beslisuitkomsten moeten deterministisch onderscheid maken tussen `EXECUTE`, `CLARIFY` (bij ontbrekende/dubbelzinnige data) en `ESCALATE` (bij ontoelaatbare risico's of onbekende acties).
4. Uitvoeringsbeleid (`NO_MODEL` vs. `LOCAL_ONLY`) moet principieel gescheiden blijven van de semantische beslisuitkomst.

---

## 2. Geverifieerde Aannames & Omgeving

1. **Referentiedocument `research-track1.md`**:
   - Gecontroleerd: Het bestand ontbreekt in de repository-root (`reference_present: false`, `reference_sha256: null`).
   - Gevolg conform protocol: Geen fictieve rapporttekst aannemen; code-audit, HARNESS, empirische vergelijking en tests uitvoeren; status markeren als `PARTIAL` en `INCONCLUSIVE` voor de volledige rapportaudit.
2. **Baseline code-integriteit**:
   - Alle 23 geregistreerde bronbestanden in `docs/research-track1/BASELINE.json` hebben geverifieerd 0 afwijkingen (`deviations: []`).
3. **Model- en runtimebeschikbaarheid**:
   - `google/embeddinggemma-2` (snapshot `914f7f89142e33e77833254d9c9b90c3cef7303b`) is lokaal aanwezig in de HuggingFace hub-cache (`sentence-transformers` 6.1.0, PyTorch 2.11.0+cu128).
   - `MediaPipe Decision Maker`: MediaPipe 0.10.35 is aanwezig, maar `mediapipe.tasks.python.decision` ontbreekt en het LiteRT `.litertlm`-model is niet gedownload. Dit wordt expliciet als ontbrekende afhankelijkheid geregistreerd in `result.json`.
   - Echte repo-capabilities: `src/acre/developer_platform/registry.py` bevat 28 getypte `PlatformCapability`-definities (niet de fictieve "15/25" uit externe rapporten). `src/acre/reference_app/edge/catalog.py` bevat 8 shadcn UI-componenttemplates (`Metrics`, `DataTable`, `BarChart`, `Tasks`, `Form`, `Settings`, `Pricing`, `Summary`).

---

## 3. Te Vergelijken Methoden & Baselines

1. **Regels / Lexicaal**:
   - Regex- en trefwoordgebaseerde matching conform `planner.py` en `discovery.py` synoniementabel.
2. **Kale Embedding-Retrieval (Zero-Shot)**:
   - Cosine-similarity tussen bevroren EmbeddingGemma 2 query-vector en capability/template-beschrijvingen.
3. **Bestaande Python-Keuzeroute**:
   - `EmbeddingGemma2ChoiceProvider` uit `src/acre/developer_platform/decision_maker.py` met genormaliseerde softmax-similariteit en ambiguïteitsmarge.
4. **MediaPipe Decision Maker**:
   - Inspectie/probe conform API-contract (status: niet beschikbaar in huidige omgeving).
5. **Geleerde Selector op Frozen Features (Lineair / Logistisch)**:
   - LogisticRegression classifier getraind op bevroren 256d/768d EmbeddingGemma-representaties.
6. **Geleerde Bilineaire / MLP Selector Head**:
   - Kleine 2-laags MLP / bilineaire interactiehead getraind op query- en kandidaat-features zonder encoder finetuning.
7. **Type-Constrained Slot Binder (Pointer Network)**:
   - Bint argumenten uitsluitend aan type-compatibele entiteiten in context.
   - Bij ontbrekende verplichte argumenten of nul geldige kandidaten: dwingt onthouding (`CLARIFY`) af.

---

## 4. Ablaties

1. **Zonder embeddings**: Lexicale/regelgebaseerde matching versus semantische representaties.
2. **Zonder geleerde head**: Kale embedding-ranking versus getrainde selectorhead.
3. **Zonder type-constraints**: Vrije pointer-toewijzing versus strikte schematype-validatie (meet percentage ongeldige slot-types).
4. **Generalisatie naar ongeziene capabilities**: Evaluatie op een untouched holdout-set van capabilities (kan een vaste classificatiehead generaliseren, of vereist dit bilineaire candidate-matching?).

---

## 5. Dataset en Splits

- **Domeinen**: Echte ACRE-domeinen (orders, customer, support, calendar, email, files, browser, catalog, ui_components).
- **Vooraf vastgelegde splits**:
  - `train`: 60% voor het trainen van de lichte heads.
  - `dev`: 15% voor hyperparameterafstemming (temperatuur, drempelwaarden).
  - `calibration`: 10% voor conformal risk-coverage drempels.
  - `test`: 15% strikt onaangeraakte testset.
  - `unseen_capabilities`: Aparte holdout-set met ongeziene capability-families om generalisatie te testen.
- **Stress-scenario's**:
  - *Missing slots*: Prompt mist verplichte entiteit (b.v. "Annuleer de bestelling" zonder ordernummer) -> vereist `CLARIFY`.
  - *Multiple candidates*: Context bevat 2+ entiteiten van hetzelfde primitieve type (b.v. 2 order-IDs of 2 datums) -> vereist disambiguatie.
  - *Zero valid candidates*: Geen enkele entiteit voldoet aan het gevraagde type -> vereist abstention / `CLARIFY`.

---

## 6. Evaluatiecriteria en Metrieken

1. **Template / Capability Selection Accuracy**:
   - Exact match van gekozen capability / AST-operator.
2. **Joint Slot Binding Accuracy (Exact Match)**:
   - Percentage voorbeelden waarin *alle* argumenten correct zijn gebonden.
3. **Abstention / Clarification Accuracy**:
   - F1-score op het correct genereren van `CLARIFY` wanneer slots ontbreken versus `EXECUTE` wanneer compleet.
4. **Type-Invalidity Rate**:
   - Percentage bindings dat de JSON-schema typeschendingen veroorzaakt (moet 0.0% zijn onder type constraints).
5. **Risk–Coverage Curve**:
   - Nauwkeurigheid als functie van dekkingsgraad bij afwijzing onder een betrouwbaarheidsdrempel.
6. **Latentie (CPU vs GPU)**:
   - Inferenzietijd per verzoek (warm en cold).
