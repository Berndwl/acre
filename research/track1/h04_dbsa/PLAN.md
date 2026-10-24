# Onderzoeksplan H4: Distributie- en structuurbewuste schema-matching (DBSA)

**Track-ID**: `h04_dbsa`  
**Datum**: 2026-10-24  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/COMMON.md` en `docs/research-track1/prompts/h04-schema-matching.md`  

---

## 1. Onderzoeksvraag en Doel

> **Vraag**: Kunnen bevroren embeddings gecombineerd met kolomstatistieken en relationele structuurcontext schema-matching robuuster en goedkoper maken dan conventionele matchers (lexicaal, alleen waarden of ongeconditioneerde LLM/embedding-matching), met name bij onduidelijke of geobfusceerde kolomnamen en samengestelde structuren?

In enterprise data lakes, microservice-integraties en ACRE's semantische integratielagen ontmoeten systemen tabellen met afwijkende, afgekapte of generieke kolomnamen (zoals `col_0`, `f_12`, `cust_ref`, `amt_ex_vat`). Conventionele lexicale matchers falen zodra namen onduidelijk zijn. Puur instance-gebaseerde statistieken missen semantische nuances tussen kolommen met identieke numerieke types (bijv. `unit_price` vs `discount_rate` vs `tax_amount`). Generatieve LLMs zijn te duur, traag en non-deterministisch voor grootschalige schema-discovery.

Dit onderzoek onderzoekt een getrapte benadering (**DBSA: Distribution- and Structure-Aware schema matching**):
1. **Bevroren embeddings** (EmbeddingGemma-2) coderen semantische kolomdescriptors (naam + tekstuele voorbeeldwaarden).
2. **Kolomdistributiestatistieken** vangen datatype, cardinaliteit, null-ratio, numerieke kwantielen, stringlengte en patroonkarakteristieken.
3. **Relationele structuur** (geïnspireerd op SemStruct) verschaft context via co-occurrence in rijen/tabellen en foreign-key/referentierelaties in de relationele graaf.
4. **Constante kandidaatvorming en matchingprocedure**: alle varianten delen exact dezelfde kandidaatpool en globale toewijzingsprocedure (Hungarian alignment met expliciete ondersteuning voor `unmatched/null` en analyse van `many-to-one` transformaties).

---

## 2. Geverifieerde Aannames & Primaire Bronnen

### 2.1 Referentierapport en Baseline
- **Referentierapport `research-track1.md`**: Het rapport ontbreekt in de repository-root (`reference_present: false`, `reference_sha256: null`). Conform het protocol verzinnen we geen rapporttekst, voeren we code-inspectie, primaire-bronvalidatie, benchmarks en tests volledig zelfstandig uit, en markeren we de auditstatus van het ontbrekende Gemini-rapport als onvoltooid.
- **Bestaande code & baseline-integriteit**:
  - `docs/research-track1/BASELINE.json` bevat 23 geselecteerde bronbestanden; alle hashes zijn intact.
  - `src/acre/structured_semantics/canonical_graph.py` definieert de getypeerde relationele graaf (`SemanticNodeType`, `SemanticRelationType`).
  - `src/acre/semantic_retrieval/context.py` implementeert `SemanticEmbeddingContext` met `google/embeddinggemma-2` als standaard model-identiteit.
  - `src/acre/developer_platform/embeddings.py` specificeert `EmbeddingProvider` met strikte vectortype-validatie.

### 2.2 Primaire Bronnen
1. **Valentine Benchmark**:
   - *Bron*: Koutras et al., "Valentine: Evaluating Matching Techniques for Dataset Discovery", *PVLDB* 2021 (arXiv:2010.07386).
   - *Inzicht*: Formuleert vier matching-scenario's (Overlapping domains, Exact matches, View-based, Heterogeneous representations). Evalueert Similarity Flooding, COMA en instance-based matchers. Toont aan dat naamgebaseerde matchers dramatisch instorten bij geobfusceerde of generieke kolomnamen.
2. **SOTAB-SM (WDC Schema Matching Benchmark)**:
   - *Bron*: Primpeli & Bizer, "WDC Schema Matching Benchmark", ISWC / Web Data Commons.
   - *Inzicht*: Gebaseerd op Schema.org tabellen uit Common Crawl. Introduceert expliciet benchmarks waarin headers ontbreken of vervangen zijn door numerieke IDs (`col_0`, `col_1`), waardoor systemen verplicht worden op kolomwaarden en distributiestatistieken te leunen.
3. **SemStruct**:
   - *Bron*: Kang et al., "SemStruct: Contextualizing Semantic Embeddings with Structural Information for Schema Matching", 2024 (arXiv:2407.19077).
   - *Inzicht*: Combineert bevroren PLM-embeddings met een lichtgewicht graafstructuur (heterogene graaf met kolom-, rij- en celknopen). Toont aan dat rijknopen fungeren als topologische conductoren voor contextverspreiding zonder zware end-to-end model-finetuning.
4. **Magneto**:
   - *Bron*: Liu et al., "Magneto: Combining Small and Large Language Models for Schema Matching", *PVLDB* 2025 (arXiv:2412.08194).
   - *Inzicht*: Tweefasige architectuur: snelle SLM candidate retrieval gevolgd door selectieve LLM reranking. Laat zien dat candidate pruning cruciaal is voor schaalbaarheid.

---

## 3. Te Vergelijken Methoden (Ablation-Hiërarchie)

Om een eerlijke en reproduceerbare vergelijking te garanderen, gebruiken alle methoden **dezelfde kandidaatparen**, **dezelfde normalisatie** en **dezelfde globale matching-oplossing**:

1. **Baseline 1 — `NamesOnly` (Lexicaal)**:
   - Combineert case-insensitive exact matching, genormaliseerde Levenshtein-afstand en character 3-gram Jaccard-overlap op kolomnamen.
   - Geen toegang tot kolomwaarden, distributies of structuur.
2. **Baseline 2 — `StatsOnly` (Waarden & Distributies)**:
   - Negeert kolomnamen volledig (zoals in het SOTAB-SM `no_header` scenario).
   - Berekent type-compatibiliteit, null-ratio verschil, cardinaliteit/uniqueness ratio, kwantiel-overlap (Wasserstein/KS-achtige afstandsmaat voor numerieke data), gemiddelde stringlengte, en token Jaccard-overlap van frequentste tekstwaarden.
3. **Baseline 3 — `FrozenEmbeddings` (Zero-Shot Semantisch)**:
   - Berekent cosine-similarity over bevroren embeddings van kolomdescriptors (kolomnaam + representatieve steekproef van kolomwaarden).
   - Gebruikt `google/embeddinggemma-2` (of fallback deterministische denta-embeddings bij afwezigheid van GPU-lease).
4. **Methode 4 — `EmbeddingsPlusStats` (DBSA Hybrid Scorer)**:
   - Een lichte, getrainde logistische/ensemble-scorer die de semantische cosine-similarity combineert met de statistische distributievector ($d_{\text{type}}, \Delta_{\text{null}}, \Delta_{\text{unique}}, d_{\text{distrib}}, J_{\text{tokens}}$).
5. **Methode 5 — `EmbeddingsPlusStatsPlusStructure` (DBSA-Struct)**:
   - Verrijkt de hybrid scorer met structurele/relationele context:
     - *Tabelcontext*: cosine-similarity tussen geaggregeerde tabelrepresentaties.
     - *Co-occurrence*: correlatie van aanwezigheid van gerelateerde foreign-key doelkolommen in dezelfde tabel/query.
     - *Buurcontext*: gewogen overlap van buurkolom-embeddings binnen dezelfde relatie.

---

## 4. Matchingprocedure & Globaal Contract

### 4.1 Pairwise Scoring Matrix
Voor een bronschema met $M$ kolommen en doelschema met $N$ kolommen construeert elke methode een affiniteitsmatrix $S \in [0, 1]^{M \times N}$.

### 4.2 Hungarian Matching & Unmatched/Null Handling
- Klassieke Hongaarse matching dwingt $\min(M, N)$ paren af. In reële scenario's hebben veel kolommen echter geen tegenhanger in het doelschema (`unmatched`/`null`).
- Wij breiden de globale toewijzing uit met een gekalibreerde acceptatiedrempel $\tau$: matches met score $s_{ij} < \tau$ worden afgewezen als `UNMATCHED`.
- Kostenmatrix voor Hungarian: $C_{ij} = 1.0 - S_{ij}$. Na toewijzing worden paren met $S_{ij} < \tau$ ontkoppeld.

### 4.3 Many-to-One / Samengestelde Relaties
- Hungarian matching lost 1-op-1 toewijzingen op. Arbitraire transformaties (zoals `first_name` + `last_name` $\to$ `full_name`) vereisen een aparte detectievariant.
- Wij evalueren naast 1-op-1 ook expliciet een unconstrained top-$k$ toewijzingsvariant om samengestelde/many-to-one relaties te identificeren en rapporteren.

---

## 5. Datasets, Splits en Perturbaties

### 5.1 Relationale Schema-Families
We construeren een realistische multi-tabel benchmark over vier representatieve relationele domeinen:
1. **`Ecommerce_Retail`**: Tabellen voor Customers, Orders, OrderItems, Payments, Products, Shipments.
2. **`HR_Enterprise`**: Tabellen voor Employees, Departments, Payroll, JobRoles, ProjectAssignments.
3. **`Financial_Banking`**: Tabellen voor Accounts, Transactions, Counterparties, Loans, Currencies.
4. **`Logistics_Fleet`** (Out-of-Domain Holdout): Tabellen voor Vehicles, Trips, Telemetry, Maintenance, Drivers.

### 5.2 Realistische Perturbaties (geïnspireerd op Valentine & SOTAB)
Voor elk bronschema genereren we doelvarianten met gecontroleerde perturbaties:
- **`Clean_Synonyms`**: Synonieme en domeinverwante kolomnamen (`customer_id` $\leftrightarrow$ `client_no`, `registered_at` $\leftrightarrow$ `signup_date`).
- **`Opaque_Stripped`**: Kolomnamen volledig vervangen door anonieme identifiers (`col_0`, `col_1`, `attr_4`), representatief voor headers-loze SOTAB-SM tabellen.
- **`Noisy_Abbreviations`**: Ingekorte namen en typefouten (`cust_addr`, `pymt_dt`, `amt_ex_tx`).
- **`Structural_Variations`**: Genormaliseerde vs gedenormaliseerde tabellen (bijv. adresvelden gesplitst of samengevoegd; order en customer gecombineerd in één view).

### 5.3 Strikte Splits (Lekvrij)
- **Regel**: Zaadtabellen en al hun afgeleide perturbaties blijven strikt binnen dezelfde split!
- **`train`** (60%): Voor het fitten/kalibreren van de hybrid scorer gewichten en drempelwaarde $\tau$.
- **`dev`** (15%): Voor hyperparameter-validatie (temperatuur, drempel $\tau$).
- **`test_in_domain`** (15%): Evaluatie op ongeziene zaadtabellen binnen de bekende domeinen (`Ecommerce`, `HR`, `Financial`).
- **`test_out_of_domain`** (10%): Evaluatie op het volledig ongeziene domein (`Logistics_Fleet`) om generalisatie naar nieuwe schema-families te meten.

---

## 6. Metrieken en Succescriteria

Elke methode wordt geëvalueerd op:
1. **Mappingkwaliteit**:
   - `Precision = \frac{TP}{TP + FP}`
   - `Recall = \frac{TP}{TP + FN}`
   - `F1 = \frac{2 \cdot P \cdot R}{P + R}`
   - `Top-1 Accuracy` & `Top-3 Accuracy`
   - `MRR` (Mean Reciprocal Rank)
2. **Ambiguïteitsmarge**:
   - Marge tussen de hoogste en de op één na hoogste kandidaatscore: $\Delta = s_{(1)} - s_{(2)}$.
   - Een betrouwbare matcher vertoont een significant hogere marge bij correcte voorspellingen ($\Delta_{\text{corr}}$) dan bij foute voorspellingen ($\Delta_{\text{err}}$).
3. **Reken- en Resourcekosten**:
   - Pairwise scoring latency (ms per kolomparkoppeling).
   - Totale schema-matching latency (ms per schemapaar).
   - Throughput (kolomparen per seconde).
4. **Besliscriteria voor Hypothese H4**:
   - `SUPPORTED`: `EmbeddingsPlusStatsPlusStructure` (DBSA-Struct) behaalt op de gecombineerde test-set een F1-verbetering $\ge 15\%$ ten opzichte van `NamesOnly` én $\ge 10\%$ ten opzichte van `StatsOnly` en `FrozenEmbeddings`, met behoud van robuustheid op de `Opaque_Stripped` perturbatie en out-of-domain holdout.
   - `NOT_SUPPORTED`: De toevoeging van statistieken en structuur aan embeddings levert geen statistisch significante verbetering op ($< 3\%$ F1-verschil), of de extra latentiekosten zijn onevenredig hoog ($> 20\times$ trager zonder noemenswaardige winst).
   - `INCONCLUSIVE`: Resourcebeperkingen verhinderen een betrouwbare evaluatie of de resultaten op in-domain en out-of-domain spreken elkaar fundamenteel tegen.
