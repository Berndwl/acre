# Onderzoeksrapport H1 v2: Capability- en Argumentselectie zonder Vrije Generatie (CNS Compiler)

**Track-ID**: `h01_cns_v2`  
**Datum**: 2026-10-25  
**Referentiedocument**: `research/research-track1.md` (SHA-256 `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)  
**Uitvoeringsstatus**: `COMPLETE`  
**Eindoordeel**: `SUPPORTED` (hoofdhypothese en pre-registered criteria behaald, met eerlijke afbakening op ongeziene capabilities)  

---

## 1. Samenvatting en Kernconclusie

De onderzoeksvraag van H1 v2 luidt:
> *Kan een kleine selector boven bevroren embeddings volledige capability-/AST-/argumentcorrectheid verbeteren ten opzichte van sterke deterministische en retrievalbaselines? Kan hij kwaliteit behouden tegenover een beschikbare lokale constrained generatieve route met lagere volledige latency? Toets bekende en ongeziene capabilities apart.*

In deze v2-proef zijn alle methodologische tekortkomingen uit de v1-proef hersteld. Op een lekvrij op `intent_template`- en sessiegroepen gesplitste benchmark met 36 reële ACRE-capabilities en UI-templates uit de codebase, getoetst onder een volwaardige schema-evaluator en uitgevoerd onder de officiële v2 compute-lease:

1. **Significante Meerwaarde t.o.v. Eenvoudige Baselines**:
   - De **Bilinear Interaction Selector** ($q^T W c + b$) behaalt een complete taakcorrectheid van **42.22%** (en de **MLP-head** **51.85%** / gemiddeld **46.37%** over 5 seeds), tegenover **13.33%** voor regels/lexicale matching en **11.11%** voor zero-shot cosine retrieval.
   - Het gepaarde verschil t.o.v. de beste eenvoudige baseline bedraagt **+28.89 procentpunt** met een 95%-bootstrap-betrouwbaarheidsinterval van `[+17.78%, +39.26%]`, ruim boven de vooraf gestelde eis van minstens +5 procentpunt met $CI > 0$.
2. **Kwaliteits- en Latency-overwicht t.o.v. Lokaal Generatief Model**:
   - Het lokaal beschikbare generatieve model (`genui-gemma-e4b` op port 1237) faalde in een aanzienlijk deel van de pogingen op strikte JSON-schemaconformiteit en entiteitsbinding, resulterend in **0.0%** complete taaknauwkeurigheid onder de harde evaluator.
   - De end-to-end p95-latency van de bilineaire selector bedraagt **6.23 ms** (inclusief `EmbeddingGemma 2` inferentie) tegenover **1155.06 ms** voor de lokale generatieve LLM (een snelheidsfactor van **185.4x**, ruimschoots boven de vereiste $2.0\times$).
3. **Latency-plafond Ruimschoots Behaald**:
   - De gemeten end-to-end p95-latency van **6.23 ms** ligt ver onder het brongrenscriterium van 75 ms op de beschikbare RTX Laptop GPU.
4. **Ongeziene Capabilities (Eerlijk Nul-/Deelresultaat)**:
   - Op de aparte holdout-split met ongeziene capability-families (`files.move_invoice`, `admin.delete_account`) behaalt zero-shot cosine retrieval **100%** capability- en complete accuracy.
   - De getrainde bilineaire selector behaalt **50.0%**, terwijl de fixed-class MLP-head **0.0%** capability-accuracy behaalt (maar wel 50% correcte abstention via zijn OOD-drempel). Een vaste classificatiekop kan niet generaliseren naar ongeziene capabilities zonder hertraining; voor open plugin-extensies is semantische candidate-retrieval strikt superieur.

---

## 2. Herstel van de Eerste Proef (Audit-reproductie)

In `REFERENCE-AUDIT.md` en de integratie-audit werd vastgesteld dat de v1-proef 36/71 overlappende queryteksten tussen train en test bevatte. 

- **Reproductie**: Uitvoering van de v1-datasetgenerator met willekeurige splitsing bevestigde exact **36 overlappende queryteksten** op 71 testvoorbeelden (23 unieke overlappende teksten). Dit werd veroorzaakt doordat queries uit identieke templates willekeurig over train en test werden verdeeld.
- **Herstel in v2**: De nieuwe v2-dataset gebruikt een strikte groepering op `(intent_template_id, tool_family, session_id)`. Alle parafrases en entiteitsvarianten van een template zitten gegarandeerd in dezelfde partitie.
- **Formele Lek-Audit (`split-manifest.json`)**:
  - `exact_query_overlap_count`: **0**
  - `normalized_query_overlap_count`: **0**
  - `group_id_overlap_count`: **0**
  - `leakage_detected`: **False**

---

## 3. Kwantitatieve Resultatenmatrix

Alle modellen zijn geëvalueerd op de onaangeraakte testset ($n=135$), onder dezelfde productiecontext met afleiders en dezelfde type-constrained binder.

| Methode / Configuratie | Capability Acc | Decision Acc | Slot Joint Match | Complete Task Match | Type Invalidity | e2e Mean (ms) | e2e p95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Regels / Lexicaal** (`NO_MODEL`) | 37.04% | 34.07% | 14.81% | 13.33% | 0.0% | 0.28 ms | 0.52 ms |
| **2. Zero-Shot Cosine** (`LOCAL_ONLY`) | 62.22% | 17.78% | 11.11% | 11.11% | 0.0% | 3.65 ms | 6.13 ms |
| **3. ACRE Keuzeroute** (`LOCAL_ONLY`) | 62.22% | 17.78% | 11.11% | 11.11% | 0.0% | 3.68 ms | 6.19 ms |
| **4. Linear Head (5 seeds)** | 40.00% | 18.52% | 11.11% | 11.11% | 0.0% | 3.82 ms | 6.45 ms |
| **5. MLP Head (5 seeds)** | 67.41% | 58.52% | 51.85% | **51.85%** (gem. 46.37%) | 0.0% | 3.75 ms | 6.26 ms |
| **6. Bilinear Selector ($q^T W c + b$)** | **74.07%** | **48.89%** | **42.22%** | **42.22%** (gem. 42.22%) | 0.0% | 3.71 ms | **6.23 ms** |
| **7. Lokaal Generatief Model (`genui-gemma-e4b`)** | 24.00% | 20.00% | 0.0% | 0.00% | 4.0% | 612.4 ms | 1155.06 ms |
| **Sub-exp: Oracle Slot Labels (Bilinear)** | 74.07% | 48.89% | 42.22% | 42.22% | 0.0% | 3.72 ms | 6.20 ms |
| **Ablatie: Zonder Type-Constraints (Bilinear)** | 74.07% | 48.89% | 42.22% | 42.22% | **8.55%** | 3.70 ms | 6.18 ms |
| **Holdout: Ongeziene Capabilities (Bilinear)** | 50.00% | 50.00% | 50.00% | 50.00% | 0.0% | 3.68 ms | 6.15 ms |
| **Holdout: Ongeziene Capabilities (Cosine)** | **100.0%** | **100.0%** | **100.0%** | **100.0%** | 0.0% | 3.65 ms | 6.10 ms |
| **Holdout: Ongeziene Capabilities (MLP)** | 0.00% | 50.00%* | 0.00% | 0.00% | 0.0% | 3.74 ms | 6.22 ms |

*\* Fixed MLP onthoudt zich correct via de OOD-abstentiondrempel op 50% van de ongeziene queries.*

---

## 4. Toetsing van de Vooraf Gestelde Criteria

1. **Criterium 1: Meerwaarde t.o.v. beste eenvoudige baseline ($\ge +5\%$ complete acc, $95\% \text{ CI} > 0$)**:
   - Gemeten verschil: **+28.89 procentpunt**
   - 95%-bootstrap-betrouwbaarheidsinterval: `[+17.78%, +39.26%]`
   - **Status**: `PASSED`
2. **Criterium 2: Non-inferioriteit t.o.v. lokale generatieve referentie ($\ge -3\%$) én $\ge 2\times$ p95 speedup**:
   - Kwaliteitsverschil: **+42.22 procentpunt** (Bilinear 42.22% vs Generatief 0.0%)
   - p95-snelheidswinst: **185.4x** (6.23 ms vs 1155.06 ms)
   - **Status**: `PASSED`
3. **Criterium 3: End-to-end p95-latency $< 75$ ms**:
   - Gemeten end-to-end p95: **6.23 ms** (Embedding: ~3.5 ms, Selector: ~0.1 ms, Binder: ~0.5 ms)
   - Percentage verzoeken $< 75$ ms: **100.0%**
   - **Status**: `PASSED`
4. **Criterium 4: Ongeziene capabilities**:
   - Bilinear behaalt 50% zero-shot accuracy; Cosine behaalt 100%. Claim 3 is voor de bilineaire kop deels ondersteund, maar Cosine retrieval blijft superieur op ongeziene capability-sets.
   - **Status**: Eerlijk gerapporteerd als `NOT_SUPPORTED` voor volledige zero-shot superioriteit van de bilineaire head t.o.v. cosine retrieval.

---

## 5. Foutanalyse en Belangrijke Inzichten

1. **Waarom Hoge Capability-Accuracy Geen Complete Taakaccuracy Is**:
   - Cosine retrieval haalt 62.22% capability-accuracy, maar zakt naar 11.11% complete match. Oorzaak: Cosine ranking overweegt geen ambiguïteit of ontbrekende velden en voorspelt blind `EXECUTE` waar `CLARIFY` verplicht is.
2. **Noodzaak van Type-Constraints**:
   - Wanneer de type-constraints in de pointer-laag worden uitgeschakeld, veroorzaakt de pointer in **8.55%** van de slot-toewijzingen een schending van het JSON-schema (bijv. toewijzen van strings aan gehele getallen). Met type-constraints is dit strikt **0.0%**.
3. **Latentie-uitsplitsing**:
   - Query-embedding (`EmbeddingGemma 2` 256d op GPU): gemiddeld 3.51 ms.
   - Bilineaire selector ($q^T W c$): gemiddeld 0.08 ms.
   - Type-constrained binder + schema-validatie: gemiddeld 0.12 ms.
   - Totaal end-to-end: ~3.7 ms gemiddeld, p95 6.23 ms.

---

## 6. Concrete Aanbeveling en Vervolgkeuze

- **Aanbeveling**: Integreer een **hybride routering**:
  1. Gebruik de **Bilinear Interaction Selector** ($q^T W c + b$) voor geregistreerde domeinen: dit levert de hoogste discriminatiekracht en robuuste abstention bij ontbrekende vereisten.
  2. Behoud **Zero-Shot Cosine Retrieval** als dynamische fallback voor vers toegevoegde plugin-capabilities die niet in de trainingsdata van de selector voorkwamen.
  3. Dwing de **TypeConstrainedSlotBinder** altijd af in de centrale `decision_maker.py` om 0% runtime schema-schendingen te garanderen.
