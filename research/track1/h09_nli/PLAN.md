# PLAN: H9 — Bronconflicten en Temporele Verschillen Onderscheiden (Graph-NLI)

**Track-ID:** `h09_nli`  
**Hypothese-ID:** `H9`  
**Datum:** 24 oktober 2026  
**Auteur:** Track 1 H09 Onderzoeksagent  

---

## 1. Probleemstelling & Onderzoeksvraag

In geautomatiseerde documentextractie en multi-bron dataverificatie (zoals binnen ACRE) verzamelt het systeem meerdere kandidaatwaarden voor hetzelfde attribuut uit verschillende documenten, bronnen of eerdere runs. Een naïeve stringvergelijking (`!=`) is fundamenteel ontoereikend:
- Twee verschillende strings kunnen semantisch identiek zijn (bijv. `"€ 100"` vs `"100 EUR"`).
- Twee verschillende strings kunnen geldige, niet-strijdige feiten zijn die een temporeel verloop weerspiegelen (bijv. `"Prijs in 2024: €10"` vs `"Prijs in 2026: €12"`).
- Twee verschillende strings kunnen betrekking hebben op verschillende eenheden of verpakkingen (bijv. `"€ 1,50 per stuk"` vs `"€ 15 per doos van 10"`).
- Twee subtiel verschillende strings kunnen een directe inhoudelijke contradictie bevatten via negatie (bijv. `"Op voorraad"` vs `"Tijdelijk niet op voorraad"`).

**Onderzoeksvraag:**  
*Kan attribuut-geconditioneerde vergelijking verschil, tegenspraak, ondersteuning en tijds-/eenheidsverschillen beter onderscheiden dan stringvergelijking?*

---

## 2. Kritische Audit van Externe Hypotheses & Aannames

Uit analyse van het referentierapport `research-track1.md` (peildatum 23 oktober 2026):
1. **Sub-milliseconde claim:**  
   Het rapport claimt: *"Sub-Milliseconde Bronconflict- en Entailment-Detectie in de Graph (Graph-NLI)"*.  
   *Audit:* Deze claim is technisch onhoudbaar voor neurale cross-encoders. Een 340M transformermodel heeft een forward pass latency van ~10–30 ms op moderne GPUs (RTX 5070 Ti) en >100 ms op multi-core CPU. Wij zullen de werkelijke inferentiekosten meten en deze sub-milliseconde claim falsifiëren of nuanceren.
2. **GLiNER2.5-Decide claim:**  
   Het rapport stelt dat GLiNER2.5-Decide (340M) via zijn meertalige capaciteit kan fungeren als een 3-weg NLI cross-encoder (`ENTAILS`, `CONTRADICTS`, `COMPLEMENTARY_TEMPORAL`).  
   *Audit:* GLiNER is getraind voor token-span extractie en entity/intent classificatie. We testen GLiNER2.5-Decide empirisch op een geconditioneerde prompt; we verifiëren of de modelarchitectuur daadwerkelijk logische entailment/contradictie generaliseert of faalt op cijfermatige en temporele restricties.
3. **Cosinesimilarity als valkuil:**  
   Het rapport noemt EmbeddingGemma 2 embeddings voor het koppelen van bewijs-spans.  
   *Audit:* Cosine similarity meet semantische nabijheid, géén entailment of waarheid. Tegenovergestelde beweringen ("in voorraad" vs "niet in voorraad") hebben een zeer hoge cosinussimilariteit (> 0.85). Het blindelings drempelen van embeddings leidt tot catastrofale fouten bij contradicties.
4. **Graph-provenance en waarheid:**  
   Een `CONFLICTS_WITH`-relatie in de ACRE-graph is een machine-hypothese met herkomst (`provenance='MACHINE_PROPOSAL'`), geen vastgesteld feitenlabel.

---

## 3. Label Taxonomie & Definities

We definiëren vier onderling uitsluitende relaties tussen twee bronfragmenten \( (s_1, s_2) \) voor een attribuut \( A \) van entiteit \( E \):

| Label | Betekenis | Voorbeeld | ACRE Graph Actie |
|---|---|---|---|
| `ENTAILS` | Beide fragmenten bevestigen hetzelfde feit of zijn semantisch equivalent (parafrazen, valutanotaties, afkortingen). | `"€ 121 incl. btw"` vs `"€ 100 excl. btw (21% btw)"` | Consolideren onder zelfde kandidaat; provenance uitbreiden. |
| `CONTRADICTS` | De fragmenten spreken elkaar direct tegen over hetzelfde attribuut en tijdstip; ze kunnen niet beide waar zijn. | `"Op voorraad"` vs `"Niet leverbaar"` | Aanmaken van `CONFLICTS_WITH` proposal-edge; trigger Clarify/Review UI. |
| `TEMPORAL_UPDATE` | Verschillende tijdstippen of geldigheidsperioden. Beide feiten zijn geldig in hun eigen temporele context. | `"Prijs 2024: € 10"` vs `"Prijs 2026: € 12"` | Geen conflict; aanmaken van temporele annotatie / versie-edge. |
| `COMPLEMENTARY_UNIT` | Verschillende eenheden, verpakkingen of aspecten die niet strijdig zijn. | `"€ 2,50 per stuk"` vs `"€ 20 per doos (10 stuks)"` | Geen conflict; aparte getypeerde meeteenheid bewaren. |

---

## 4. Datasetontwerp & Splits

We bouwen een geharde, gebalanceerde benchmarkset (`conflict_eval_set.json`) met 120 representatieve, geannoteerde gevallen verdeeld over 6 domeincategorieën:
1. `negation` (aanwezigheid, compatibiliteit, geschiktheid)
2. `currency` (valutasymbolen, ISO-codes, conversieverschillen)
3. `vat` (inclusief vs exclusief btw, tariefverschillen)
4. `packaging_units` (stuk, doos, kg, liter, bundels)
5. `temporal_validity` (historische audits, peildata, seizoensprijzen, functiewissels)
6. `conflicting_identity` (CEO, vestigingsplaats, fabrikant, SKU)

**Split-strategie:**
- `Train / Calibration`: 40 voorbeelden (voor drempeloptimalisatie en prompt-tuning).
- `Dev`: 20 voorbeelden (voor featurevalidatie).
- `Test`: 60 voorbeelden (strikt ongezien; templates en entiteiten uit de testset komen niet voor in train/dev).

---

## 5. Te Vergelijken Systemen (Baselines & Ablaties)

1. **Baseline 1: `ExactStringComparator`**  
   `claim1.strip() == claim2.strip() -> ENTAILS`, anders `CONTRADICTS`.  
   *Verwachting:* 100% false alarms op parafrases, temporele updates en eenheidsverschillen.
2. **Baseline 2: `NormalizedRuleComparator`**  
   Witteken- en kastnormalisatie + deterministische parsers voor:
   - Valuta en bedragen (via ACRE `money()`)
   - BTW-logica (tariefberekening)
   - Eenheden en verpakkingen (via ACRE `basis()`)
   - Temporele uitdrukkingen (jaartallen, datums, "sinds", "per", "vanaf").
3. **Ablation 3: `EmbeddingCosineComparator`**  
   Cosine similarity via bevroren embeddings. Drempel \( \tau \) getuned op Train/Dev.
4. **Baseline 4: `CrossEncoderWithoutContext`**  
   Cross-encoder / NLI paarmodel op louter `"claim1"` vs `"claim2"` zonder schema/attribuut context.
5. **Methode 5: `GraphNLI_AttributeConditioned` (Hybride Graph-NLI)**  
   Attribuut- en graph-geconditioneerde vergelijking: combineert deterministische eenheid-/tijd-guards met semantische NLI en schema-metadata.
6. **Ablation 6: `GLiNERDecideAdapter`**  
   Evaluatie van `fastino/GLiNER2.5-multi-decide` op de geprompte NLI-classificatietaak om de rapportclaim te toetsen.

---

## 6. Evaluatiecriteria & Metrics

Voor elk systeem meten we:
1. **False Alarm Rate (FAR / FPR on Non-Conflicts):**  
   Percentage van geldige temporele updates, eenheidsverschillen en entailments dat onterecht als `CONTRADICTS` wordt gemarkeerd. (Cruciaal voor gebruikerservaring).
2. **Missed Conflict Rate (MCR / FNR on Conflicts):**  
   Percentage van werkelijke tegenstrijdigheden dat gemist wordt.
3. **Macro F1-score:**  
   Over de 4 doelklassen.
4. **Inference Latency:**  
   Gemiddelde en P95 latentie per paar (in milliseconden).
5. **Graph Consistency:**  
   Controle of voorgestelde `CONFLICTS_WITH` edges correcte provenance bevatten en brondata ongewijzigd laten.

---

## 7. Compute & Resource Afspraken

- Zware modelinferentie en benchmarks gebruiken de centrale compute-lease (`scripts/research_track1/run_isolated.py --track h09_nli --resource compute`).
- Testen en datavoorbereiding draaien lokaal onder eigen cache (`.cache/research-track1/h09_nli`).
- Alle resultaten worden reproduceerbaar gerapporteerd in `SUMMARY.md` en `result.json`.
