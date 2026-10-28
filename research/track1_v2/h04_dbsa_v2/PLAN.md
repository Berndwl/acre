# Onderzoeksplan H4 v2: Schema-Matching zonder Identieke Profielvingerafdrukken (DBSA v2)

**Track-ID:** `h04_dbsa_v2`  
**Datum:** 2026-10-25  
**Status:** Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/v2/COMMON.md` en `docs/research-track1/v2/h04-schema-matching.md`

---

## 1. Primaire Hypothese en Deelclaims

> **Primaire Onderzoeksvraag:** Wanneer voegen bevroren embeddings en relationele context daadwerkelijk iets toe boven sterke statistische schema-matching wanneer bron- en doeltabellen afkomstig zijn uit onafhankelijke datasteekproeven met veranderde distributies en verwarrende kolommen?

### 1.1 Deelclaims en Vooraf Vastgelegde Criteria

1. **Deelclaim 1 (Hybridedeelclaim — Stats + Embeddings):**
   - *Hypothese:* Het combineren van bevroren representaties met distributiestatistieken voorkomt foutieve koppelingen tussen kolommen met gelijke verdelingen maar verschillende semantische betekenis (bijv. `birth_date` vs `hire_date`; `unit_price` vs `tax_amount`).
   - *Succescriterium:* Minimaal **+3.0 macro-F1 punten** boven de beste eenvoudige baseline (`StatsOnly` of `LexicalTypeBaseline`) op de testset, met een 95%-bootstrap-betrouwbaarheidsinterval strikt boven 0.

2. **Deelclaim 2 (Structuurdeelclaim — Relationele Graafcontext):**
   - *Hypothese:* Pre-matching relationele context (zoals foreign-key topologie en buurkolom-co-occurrence) disambigueert kolommen die zowel semantisch als distributief identiek lijken (bijv. `billing_address_id` vs `shipping_address_id`), zonder target-labels of achteraf-kennis te gebruiken.
   - *Succescriterium:* Minimaal **+2.0 F1 punten** verbetering op de vooraf gemarkeerde *relationeel ambigue* deelverzameling, zonder meer dan 1.0 F1 punt verlies op het totale testcorpus.
   - *Controle-ablatie:* Een ablatie met willekeurig verstoorde foreign keys moet aantoonbaar degraderen naar de score van de niet-structurele matcher, wat bewijst dat de structuurcomponent echte topologie benut en niet lekt.

3. **Deelclaim 3 (Geleerde Gated MLP vs. Vaste Gewichten):**
   - *Hypothese:* Een getrainde Gated MLP-combiner leert dynamische interacties tussen lexicale, statistische en embedding-signalen die superieur zijn aan een vaste handgewogen lineaire combinatie.
   - *Succescriterium:* Statistische pariteit of winst ($\ge 0.0$ F1) met aantoonbaar scherpere beslismarges ($\Delta = s_{(1)} - s_{(2)}$) voor selectieve acceptatie.

4. **Deelclaim 4 (Globale Toewijzing — Hungarian vs. Sinkhorn vs. Greedy):**
   - *Toets:* Vergelijking van 1-op-1 toewijzing onder Hongaarse lineaire sum assignment tegenover relaxaties (zoals greedy top-1 of Sinkhorn), met expliciete ondersteuning voor `UNMATCHED` en analyse van *many-to-one* gevallen.

---

## 2. Baselines en Methode-Ablaties

Alle methoden worden geëvalueerd met **exact dezelfde kandidaatsets**, **dezelfde acceptatiedrempelprocedure ($\tau$)** en **dezelfde globale matching-solver**:

1. **`LexicalTypeBaseline`:**
   - Case-insensitive exact match, genormaliseerde Levenshtein-afstand, n-gram Jaccard en type-compatibiliteitsmasker.
   - Heeft geen toegang tot celwaarden, distributies of foreign-key relaties.
2. **`StatsOnly`:**
   - Berekent 18 deterministische statistieken uit een onafhankelijke datasteekproef van de tabel: datatype, null-ratio, uniekheidsratio, numerieke kwantielen ($p_{10}, p_{25}, p_{50}, p_{75}, p_{90}$), gemiddelde, standaarddeviatie, stringlengte-quantielen, regex-patroondichtheden (IBAN, datum, email, UUID, tel), en Shannon-entropie.
   - Negeert kolomnamen volledig.
3. **`EmbeddingOnly`:**
   - Berekent cosine-similarity over bevroren representaties van kolomdescriptors (kolomnaam + tekstuele celwaarde-voorbeelden) via Google EmbeddingGemma 2 (of SentenceTransformer fallback).
4. **`StatsPlusEmbedding_Fixed`:**
   - Vaste handgewogen combinatie van de genormaliseerde statistische affiniteit en embedding-similariteit ($0.50 \cdot S_{\text{stat}} + 0.35 \cdot S_{\text{emb}} + 0.15 \cdot S_{\text{lex}}$).
5. **`StatsPlusEmbeddingPlusStruct_Fixed`:**
   - Breidt de vaste hybride uit met pre-matching relationele context (tabel-domein representatie, foreign-key rol-overeenkomst en gemiddelde buurkolom-vector).
6. **`GatedMLP_Learned`:**
   - 2-laags Gated Multi-Layer Perceptron getraind op de `train`-split. Projecteert de 8-dimensionale feature-vector naar een paarsgewijze affiniteitsscore $s_{ij} \in [0, 1]$.
7. **`Struct_Ablated_CorruptedFK`:**
   - Dezelfde structuurmatcher maar met willekeurig verwisselde / verstoorde foreign-key links (ter controle van toevalstreffers).

---

## 3. Data-opzet: Onafhankelijke Populaties en Gecontroleerde Perturbaties

### 3.1 Onafhankelijke Datasteekproeven (Geen Fingerprint Cloning)
In tegenstelling tot v1 kopieert de generator nooit brondata of statistieken:
- Bron- en doeltabellen worden gegenereerd uit twee afzonderlijke synthetische populaties met eigen random seeds.
- Doelpopulaties hebben andere gemiddelden (bijv. prijzen $+15\%$), gewijzigde varianties, afwijkende null-percentages (bijv. $5\%$ vs $25\%$), gewijzigde formaten (Unix timestamps vs ISO-strings, enum-afkortingen vs volledige strings) en slechts partiële waarde-overlap ($10\% - 40\%$).

### 3.2 Vijf Schema-Families
1. **`Ecommerce_Retail`** (Train): Orders, Customers, OrderItems, Payments, Shipments.
2. **`HR_Enterprise`** (Train): Employees, Departments, Salaries, JobHistory, ProjectAllocations.
3. **`Financial_Banking`** (Dev / Kalibratie): Accounts, Transactions, Cards, Loans, Merchants.
4. **`Healthcare_Clinical`** (Test In-Domain): Patients, Visits, Diagnoses, LabResults, Prescriptions.
5. **`Logistics_Fleet`** (Test Out-of-Domain Holdout): Vehicles, Routes, Waybills, TelemetryLogs, Maintenance.

### 3.3 Perturbatie- en Uitdagingsscenario's
Voor elke zaadtabel worden zes gecontroleerde varianten gegenereerd:
1. `CLEAN_SYNONYMS`: Domeinsynoniemen (`client_number` $\leftrightarrow$ `customer_id`).
2. `OPAQUE_STRIPPED`: Kolomnamen vervangen door anonieme identifiers (`col_0`, `col_1`, ...) conform SOTAB-SM.
3. `DISTRIBUTION_SHIFT`: Gewijzigde numerieke marges, andere null-percentages en andere categorische coderingen.
4. `CONFUSING_TWINS`: Kolommen met nagenoeg identieke datatypes en distributies maar verschillende betekenis (bijv. `date_of_birth` vs `hire_date`; `unit_price` vs `tax_amount` vs `shipping_cost`). Hier moet de semantiek of structuur het onderscheid maken!
5. `STRUCTURAL_UNMATCHED`: Tabellen met kolommen in bron die niet in doel bestaan, en omgekeerd.
6. `MANY_TO_ONE`: Samengestelde relaties (`first_name` + `last_name` $\to$ `full_name`).

### 3.4 Lekvrije Splits
- Alle tabellen, afgeleide populaties en perturbaties van een schemafamilie blijven strikt binnen dezelfde split:
  - `train`: `Ecommerce_Retail` & `HR_Enterprise` (voor training Gated MLP en afstemmen kandidaatdrempels).
  - `dev`: `Financial_Banking` (voor hyperparameter-validatie).
  - `test_in_domain`: `Healthcare_Clinical` (volledig ongeziene in-domain familie).
  - `test_out_of_domain`: `Logistics_Fleet` (ongezien out-of-domain domein).

---

## 4. Evaluatiemetrieken en Experimentele Hygiëne

- **Macro-F1:** Gemiddelde F1 over alle geëvalueerde tabelparen.
- **Full Mapping Exact Match (FMEM):** Percentage tabellen waarin *alle* kolommen 100% foutloos zijn gemapt.
- **Unmatched Precision & Recall:** Nauwkeurigheid bij het correct identificeren van kolommen zonder tegenhanger (`target = None`).
- **Beslismarge ($\Delta$):** $s_{(1)} - s_{(2)}$ voor correcte versus foutieve matches.
- **Latentiemeting:** Afzonderlijke meting van feature-extractie, embedding-inferentie, matrixscoring en globale assignment (koude vs. warme run).
- **Bootstrap-onzekerheid:** 95%-betrouwbaarheidsintervallen via 1.000 gepaarde bootstrap-herhalingen over onafhankelijke tabelparen.
- **Vaste seeds:** Python `42`, NumPy `42`, PyTorch `42`.
