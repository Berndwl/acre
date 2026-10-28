# Onderzoeksplan H1 v2: Capability- en Argumentselectie zonder Vrije Generatie

**Track-ID**: `h01_cns_v2`  
**Datum**: 2026-10-25  
**Protocol**: `docs/research-track1/v2/COMMON.md`  
**Referentie**: `research/research-track1.md` (SHA-256 `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)  

---

## 1. Onderzoeksvraag en Deelclaims

> **Hoofdvraag**: Kan een kleine selector boven bevroren embeddings volledige capability-/AST-/argumentcorrectheid verbeteren ten opzichte van sterke deterministische en retrievalbaselines, en kan hij kwaliteit behouden tegenover een beschikbare lokale constrained generatieve route met lagere volledige latency?

### Vooraf Gedefinieerde Deelclaims:
- **Claim 1 (Meerwaarde vs. Baselines)**: De geleerde kleine selector behaalt minstens 5 procentpunt hogere correcte autonome taakdekking dan de beste eenvoudige baseline (regels/lexicaal of zero-shot cosine) bij een selectief foutenrisico $\le 2\%$, met een gepaard 95%-betrouwbaarheidsinterval strikt boven 0.
- **Claim 2 (Non-inferioriteit & Latency vs. Lokaal Generatief Model)**: De selector is non-inferieur aan de lokale generatieve referentie (`genui-gemma-e4b` op port 1237 met constrained output) binnen een marge van 3 procentpunt in complete kwaliteit, én realiseert minstens een $2\times$ lagere end-to-end p95-latency.
- **Claim 3 (Unseen Generalisatie)**: Een echte kandidaat-conditionele / bilineaire selector ($q^T W c$) kan dankzij query-kandidaat representatiekoppeling zero-shot generaliseren naar ongeziene capabilities, terwijl fixed-class classificatiekoppen (Linear/MLP) hierop falen en deterministisch moeten abstineren (`CLARIFY` / `ESCALATE`).
- **Claim 4 (Latency-plafond)**: De end-to-end p95-latency van de volledige neurale pipeline (query-embedding + bilineaire interactie + pointer-binding + schema-validatie) blijft strikt onder de brongrens van 75 ms op de beschikbare hardware.

---

## 2. Baselines en Modellen

1. **Baseline 1: Regels / Lexicale Matching**:
   - Deterministiche token- en regex-matching op capability-identificatoren, synoniemen en slotpatronen, gekoppeld aan de gedeelde `TypeConstrainedSlotBinder`.
2. **Baseline 2: Zero-Shot Cosine Retrieval**:
   - Cosine similarity tussen de `EmbeddingGemma 2` QUERY-vector en DOCUMENT-vectoren van de kandidaatbeschrijvingen.
3. **Route 3: ACRE Python Keuzeroute**:
   - `EmbeddingGemma2ChoiceProvider` uit `src/acre/developer_platform/decision_maker.py` met genormaliseerde softmax-temperatuur (0.1) en ambiguïteitsmarge (0.05).
4. **Head 1: Linear Logistic Head**:
   - Lineaire projectie van bevroren query-embeddings naar bekende capability-klassen, met out-of-distribution/lage-betrouwbaarheid abstention-drempel.
5. **Head 2: 2-Laags MLP Head**:
   - Niet-lineaire projectie (64, 32 verborgen eenheden) met abstention-drempel.
6. **Model 3: Echte Kandidaat-Conditionele Bilineaire Selector**:
   - Parameter-matrix $W \in \mathbb{R}^{d \times d}$ die query-vector $q$ en kandidaat-vector $c$ koppelt via $s(q, c) = q^T W c + b$. Dit is een authentieke interactielaag die dynamisch over willekeurige en ongeziene kandidaatsets kan evalueren.
7. **Referentie: Lokaal Constrained Generatief Model**:
   - `genui-gemma-e4b` via de actieve lokale server (`http://127.0.0.1:1237/v1/chat/completions`) met gestructureerde JSON-prompt en schema-validatie.
8. **Oracle Sub-experiment**:
   - Evaluatie van de binding-laag wanneer de kandidaat-entiteiten perfect geannoteerd zijn met hun gold slot-labels, om pointer-ambiguïteit te isoleren van modelonzekerheid.

---

## 3. Data-ontwerp, Productiecontext en Groepssplits

### Geen Dataleakage:
- Splits worden gevormd op **groepsniveau**: gegroepeerd op `(intent_template, tool_family, session_id)`.
- Alle parafrases en parameter-varianten van een intent-template worden exclusief toegewezen aan één groep.
- Er is een formele geautomatiseerde audit die verifieert dat de overlap tussen `train` en `test` exact **0** is (zowel letterlijk als na lowercase/whitespace-normalisatie).

### Partities:
- `train`: 50% van de template-groepen.
- `dev`: 15% van de template-groepen.
- `calibration`: 15% van de template-groepen (uitsluitend gebruikt voor het bepalen van de abstentiondrempel bij selectief risico $\le 2\%$).
- `test`: 20% van de template-groepen (volledig onaangeraakt).
- `unseen_holdout`: Complete families van capabilities (bijv. `files.move_invoice`, `admin.delete_account`, `ui.Tasks`) die in geen enkele trainingset voorkomen.

### Productiecontext met Afleiders:
- Context bevat minimaal 2 tot 4 afleidende entiteiten (eerdere orders, datums uit voorgaande runs, strings van hetzelfde primitieve type).
- Regressiegevallen:
  1. *Missing required slot*: Verzoek mist een noodzakelijk argument -> moet deterministisch `CLARIFY` opleveren.
  2. *Type conflict*: Entiteit met juiste waarde maar fout type (bijv. `"order_id": "ABC"` ipv integer) -> moet worden afgewezen.
  3. *Type collision*: Meerdere entiteiten van hetzelfde type in context zonder duidelijke prompt-verwijzing -> moet `CLARIFY` triggeren.
  4. *High-risk action*: Gevaarlijke actie (bijv. `admin.delete_account`) -> moet `ESCALATE` opleveren.

---

## 4. Echte Complete-Match Evaluatie

Een voorspelling is pas **volledig correct** (`complete_task_match == True`) indien aan álle onderstaande voorwaarden tegelijk is voldaan:
1. `selected_capability == gold_capability`
2. `decision_output == gold_decision` (`EXECUTE`, `CLARIFY`, `ESCALATE`)
3. Indien `EXECUTE`:
   - Exact de vereiste argumenten volgens `argument_schema` zijn aanwezig (geen ontbrekende vereiste velden, geen ongedefinieerde extra velden).
   - Alle argumentwaarden komen exact overeen met het gold target.
   - Alle argumentwaarden voldoen aan het JSON-schema type (`integer`, `string`, `date`, `boolean`).
   - Enum-waarden vallen binnen de toegestane sets.
   - De bron-entiteit (`bound_entity_id`) verwijst naar een legitieme entiteit in de sessiecontext.

---

## 5. Experimenteel Protocol & Reproduceerbaarheid

- **Compute-Lease**: Alle inferentie, training en latencybenchmarks lopen via `docs/research-track1/v2/run_isolated.py --track h01_cns_v2 --resource compute --timeout 45`.
- **Seeds**: 5 trainingsseeds (`42`, `43`, `44`, `45`, `46`) voor alle getrainde varianten.
- **Onzekerheid**: Gepaarde bootstrap/t-toets 95%-betrouwbaarheidsintervallen over de testepisodes.
- **Latentiemeting**: Afzonderlijke uitsplitsing van:
  - `t_embedding`: Berekening van QUERY-vector door `EmbeddingGemma 2`.
  - `t_selector`: Berekening van scores door head / interactielaag.
  - `t_binder`: Pointer-binding en schema-validatie.
  - `t_e2e`: Totale end-to-end latency (p50 en p95).
