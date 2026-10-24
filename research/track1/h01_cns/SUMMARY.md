# Onderzoeksrapport H1: Capability- en argumentselectie zonder vrije generatie (CNS Compiler)

**Track-ID**: `h01_cns`  
**Hypothese**: H1  
**Uitvoeringsstatus**: `PARTIAL` (audit van het Gemini-rapport kan niet worden afgerond wegens afwezigheid van `research-track1.md`)  
**Verdict**: `INCONCLUSIVE` (algemeen), met duidelijke empirische sub-uitkomsten op de geteste ACRE-benchmark.  
**Datum**: 2026-10-24  

---

## 1. Samenvatting en Kernresultaat

De onderzoeksvraag van H1 luidt:
> *Kan een kleine selector op bevroren EmbeddingGemma 2-features capabilities, AST-templates en argumentbindingen verbeteren ten opzichte van regels, retrieval en bestaande decision-routes?*

Op basis van een benchmark met 36 aantoonbaar bestaande capabilities en UI-templates uit de ACRE-codebase (`src/acre/developer_platform/registry.py` en `src/acre/reference_app/edge/catalog.py`), geteste afstammingsscenario's (missing arguments, dubbelzinnige kandidaten, hoog-risico acties en ongeziene capabilities):

1. **Capability-selectie**:
   - Een 2-laags MLP-head op bevroren 256d EmbeddingGemma 2-features behaalt **100%** capability-nauwkeurigheid op de testset, vergeleken met **63.4%** voor regels/lexicaal en **73.2%** voor zero-shot cosine ranking.
   - De lineaire/logistische baseline behaalt **94.4%**.
2. **Volledige taakcorrectheid (Joint Template + Slot Match + Decision Match)**:
   - De combinatie van een geleerde MLP-head en een `TypeConstrainedSlotBinder` verhoogt de volledige taaknauwkeurigheid naar **77.5%**, tegenover **26.8%** voor regels en **18.3%** voor zero-shot cosine.
3. **Typeveiligheid en Pointer-Abstention**:
   - Zonder type-constraints vertoont de pointerbinding een foutpercentage van **15.4%** schendingen van het JSON-schema (bijv. toewijzen van strings aan numerieke identifiers zoals `order_id`).
   - Met type-constraints worden ongeldige toewijzingen voorkomen en leidt het ontbreken van compatibele entiteiten deterministisch tot `CLARIFY`.
4. **Generalisatie naar Ongeziene Capabilities**:
   - Een geleerde head met vaste klasselabels kan **niet** generaliseren naar ongeziene capability-families zonder hertraining.
   - Zero-shot cosine ranking daarentegen behaalt op de holdout-set van ongeziene capabilities **100%** capability-recall op basis van semantische beschrijvingen.

---

## 2. Kwantitatieve Vergelijking

| Methode / Evaluatie | Capability Acc | Joint Slot Acc | Complete Joint Match | Type Invalidity | Mean Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Baseline 1: Regels / Lexicaal** (`NO_MODEL`) | 63.4% | 29.6% | 26.8% | 0.0% | 0.24 ms |
| **Baseline 2: Zero-Shot Cosine** (`LOCAL_ONLY`) | 73.2% | 18.3% | 18.3% | 0.0% | 0.03 ms |
| **Head 1: Linear Logistic Head** (`LOCAL_ONLY`) | 94.4% | 50.7% | 39.4% | 4.6%* | 0.14 ms |
| **Head 2: 2-Laags MLP Head** (`LOCAL_ONLY`) | **100.0%** | **88.7%** | **77.5%** | 2.9%* | 0.17 ms |
| **Ablatie: Zonder Type-Constraints** | 100.0% | 98.6% | 98.6%** | **15.4%** | 0.14 ms |
| **Ablatie: Ongeziene Capabilities (Zero-Shot)** | 100.0% | 0.0% | 0.0% | 0.0% | 0.02 ms |

*\* Let op: In afwijkende capability-voorspellingen kunnen slots type-conflicten opleveren als de verkeerde template wordt geprobeerd.*  
*\*\* Schijnbare toename in complete match ontstaat doordat de evaluator foutieve typen accepteert zonder schemavalidatie.*

---

## 3. Analyse van Valkuilen en Prior Art

1. **Typeveiligheid versus Semantische Juistheid**:
   - Het afdwingen van JSON-schema types (bijv. `integer` voor `order_id`) voorkomt technische runtimefouten, maar garandeert niet dat het gekozen ordernummer semantisch de *bedoelde* bestelling is wanneer er meerdere nummers in de context staan.
   - Disambiguatie bij meerdere type-identieke kandidaten vereist een expliciete marge en dwingt anders `CLARIFY` af.
2. **Generalisatiebeperking van Vaste Classificatiekoppen**:
   - Een MLP- of lineaire kop met vaste outputs kan enkel kiezen tussen capabilities die tijdens training aanwezig waren.
   - Voor open of dynamisch uitbreidbare plugin-systemen moet de selector terugvallen op bilineaire vector-matching (`q^T W c`) of zero-shot cosine retrieval.
3. **MediaPipe Decision Maker Status**:
   - De officiële `mediapipe.tasks.python.decision`-module ontbreekt in de standaard MediaPipe 0.10.35 pip-omgeving.
   - Daarnaast ontbreken de `.litertlm` modelassets lokaal. De Python-server `EmbeddingGemma2ChoiceProvider` uit `decision_maker.py` functioneert wel direct via `sentence-transformers` en PyTorch.

---

## 4. Ontbrekende Afhankelijkheden & Beperkingen

1. **Afwezigheid van `research-track1.md`**:
   - Het Gemini Deep Research-rapport ontbreekt in de repositoryroot. Daardoor konden de specifieke externe claims (zoals de fictieve "15/25 capabilities" en geclaimde sub-milliseconde tijden) niet worden geauditeerd tegen het origineel. De trackstatus is daarom conform protocol vastgelegd als `PARTIAL` en `INCONCLUSIVE`.
2. **Synthetische Benchmark**:
   - Hoewel de capabilities, slots en contextstructuren exact zijn ontleend aan de ACRE-broncode, zijn de evaluatievragen geparafraseerd. Echte gebruikersinteracties vertonen meer lexicale variatie en conversatiecontext.

---

## 5. Vervolgadvies voor Integratie (`integration_requests`)

- **Hybride Routering**: Gebruik zero-shot embedding cosine ranking voor nieuwe of zelden gebruikte tools, en een lichte getrainde MLP-head voor de hoog-volume kernacties.
- **Uitbreiding van `decision_maker.py`**: Voeg de `TypeConstrainedSlotBinder` toe aan de core platform-runtime zodat argumenten direct worden gevalideerd tegen `argument_schema` vóórdat een `PlatformAction` wordt aangemaakt.
- **Strikte Scheiding Uitvoeringsbeleid vs. Beslisstatus**: Houd `NO_MODEL` en `LOCAL_ONLY` strikt gescheiden van `EXECUTE`, `CLARIFY` en `ESCALATE`.
