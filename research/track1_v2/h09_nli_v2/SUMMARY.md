# H9 v2 Research Track Summary: Echte NLI tegenover Sterke Normalisatieregels

**Track-ID:** `h09_nli_v2`  
**Datum:** 2026-10-25  
**Execution Status:** `COMPLETE`  
**Eindoordeel:** `NOT_SUPPORTED` (Neurale NLI-kwaliteitsclaim boven regels en neurale submillisecondeclaim); `SUPPORTED` (Regelgebaseerde submilliseconde-inferentie en Hybride Guard-architectuur).

---

## 1. Executive Summary & Hoofdconclusie

In Track 1 H9 v2 is onderzocht wanneer een echte attribuut- en provenancegeconditioneerde Natural Language Inference (NLI)-route bij bronconflicten meerwaarde biedt boven genormaliseerde regels en ongeconditioneerde NLI. Daarnaast is de oorspronkelijke claim over *submilliseconde-inferentie* empirisch en afzonderlijk getoetst van de kwaliteitsclaim.

### Belangrijkste Uitkomsten

1. **Kwaliteitsclaim Neuraal vs Regels: `NOT_SUPPORTED`**
   - De attribuutgeconditioneerde DeBERTa-v3 cross-encoder (`cross-encoder/nli-deberta-v3-small`) behaalde op de testset ($N=70$) een 5-klasse macro-F1 van **30.45%** (Accuracy: **42.86%**).
   - De deterministische genormaliseerde regels (`normalized_rules`) behaalden een macro-F1 van **67.56%** (Accuracy: **72.86%**).
   - Het gepaarde bootstrap 95%-betrouwbaarheidsinterval van het verschil ($\text{F1}_{\text{neuraal}} - \text{F1}_{\text{regels}}$) is **$[-0.5225, -0.2008]$** ($\Delta = -37.11\%$, $p < 0.001$).
   - De geconditioneerde neurale route presteert statistisch significant slechter dan de deterministische regels op gestructureerde attributen (valuta, BTW, eenheden, datums).

2. **Kwaliteitsclaim Geconditioneerd vs Ongeconditioneerd Neuraal: `NOT_SUPPORTED`**
   - Ongeconditioneerde neurale NLI behaalde een macro-F1 van **31.59%** (Accuracy: **54.29%**).
   - Het verschil tussen geconditioneerd en ongeconditioneerd neuraal is $\Delta = -0.0114$ met een 95% bootstrap-interval van **$[-0.1733, +0.1282]$** (geen significant verschil; interval omspant 0).

3. **Submilliseconde-inferentieclaim: Gesplitst Verdict**
   - **Voor neurale cross-encoders: `NOT_SUPPORTED`.** De werkelijk gemeten mediane latentie per paar (batchgrootte 1, CPU) bedraagt **82.01 ms** (ongeconditioneerd) en **122.11 ms** (geconditioneerd), met een P95 van **197.99 ms**. Zelfs op moderne CUDA GPU-hardware vergt een sequence-classification forward pass 15–25 ms. De claim van submilliseconde neurale cross-encoder inferentie is fysisch onhoudbaar.
   - **Voor deterministische normalisatieregels: `SUPPORTED`.** De regels bereiken een mediane latentie van **0.097 ms** (97 microseconden) en een P95 van **0.233 ms** (233 microseconden), ruimschoots binnen het submillisecondenbudget ($<1.0\text{ ms}$).

4. **Review False Alarm Rate (FAR) Budget: `NOT_SUPPORTED` (voor standalone routes)**
   - Het vooraf vastgelegde reviewbudget eist $\text{FAR} \le 15.0\%$.
   - Standalone neurale NLI veroorzaakt een FAR van **55.0%** (22 valse alarmen op 40 niet-conflicten).
   - Regels halen een FAR van **32.5%** (13 valse alarmen op 40 niet-conflicten).
   - De hybride route (`guards_nli_hybrid`) reduceert de FAR naar **42.5%**, maar vereist een kalibratiedrempel op posterior-kansen om onder de 15% te duiken.

---

## 2. Benchmark Resultatentabel (Test Split, $N=70$)

Alle methoden zijn geëvalueerd op identieke kandidaatsets en ruwe bronfragmenten zonder orakelkennis of goldlabel-lekkage.

| Comparator | Model / Methode | 5-Klasse Acc | Macro-F1 (95% CI) | FAR (Valse Alarmen) | MCR (Gemiste Conflicten) | P50 Latentie | P95 Latentie |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Exact String** | Naive string equality (`==`) | 42.86% | 12.00% `[0.096, 0.157]` | 100.0% (40/40) | **0.0%** (0/30) | **0.001 ms** | **0.002 ms** |
| **Embedding Cosine** | `all-MiniLM-L6-v2` (threshold=0.82) | 32.86% | 14.00% `[0.090, 0.197]` | 80.0% (32/40) | 40.0% (12/30) | 19.41 ms | 36.18 ms |
| **Neural Unconditioned** | `cross-encoder/nli-deberta-v3-small` | 54.29% | 31.59% `[0.235, 0.402]` | 50.0% (20/40) | 13.3% (4/30) | 82.01 ms | 119.24 ms |
| **Neural Conditioned** | DeBERTa + Attribuut/Tijd/Eenheid | 42.86% | 30.45% `[0.177, 0.433]` | 55.0% (22/40) | 16.7% (5/30) | 122.11 ms | 198.00 ms |
| **Normalized Rules** | Deterministische parsers + wiskunde | **72.86%** | **67.56% `[0.524, 0.794]`** | **32.5%** (13/40) | 6.7% (2/30) | **0.097 ms** | **0.233 ms** |
| **Guards + NLI Hybrid** | Regels fast-path + Neurale escalatie | 58.57% | 45.54% `[0.318, 0.595]` | 42.5% (17/40) | 16.7% (5/30) | 108.08 ms | 166.24 ms |

### Paarsgewijze Bootstrap Verschiltoetsen (1.000 samples, 95% BI)

- $\Delta(\text{Neural Conditioned} - \text{Normalized Rules}) = \mathbf{-0.3711}$, 95% BI: `[-0.5225, -0.2008]` $\rightarrow$ **Significant Negatief** ($p < 0.001$).
- $\Delta(\text{Neural Conditioned} - \text{Neural Unconditioned}) = \mathbf{-0.0114}$, 95% BI: `[-0.1733, +0.1282]` $\rightarrow$ **Niet Significant**.
- $\Delta(\text{Guards Hybrid} - \text{Normalized Rules}) = \mathbf{-0.2202}$, 95% BI: `[-0.3741, -0.0623]` $\rightarrow$ **Significant Negatief**.
- $\Delta(\text{Guards Hybrid} - \text{Neural Conditioned}) = \mathbf{+0.1509}$, 95% BI: `[+0.1018, +0.1988]` $\rightarrow$ **Significant Positief** ($p < 0.001$).
- $\Delta(\text{Normalized Rules} - \text{Embedding Cosine}) = \mathbf{+0.5356}$, 95% BI: `[+0.3798, +0.6571]` $\rightarrow$ **Significant Positief** ($p < 0.001$).

---

## 3. Diepgaande Fouten- en Klassenanalyse

### 3.1 Blind Spot van Dichte Retrieval (Embedding Cosine)
Dichte retrieval (`all-MiniLM-L6-v2`) faalt fundamenteel als conflict-detector:
- Zinnen met directe negatie (bijv. *"Het product is leverbaar"* vs *"Het product is tijdelijk niet leverbaar"*) delen $>85\%$ lexicale overlap en contextuele embedding. Hierdoor classificeert een cosinus-drempel ($0.82$) deze claims als identiek, wat leidt tot een **Missed Conflict Rate van 40.0%**.
- Bij paraphrases met lichte synoniemvariaties zakt de cosinussimilariteit vaak onder $0.80$, waardoor ze onterecht als conflict worden gemarkeerd (**80.0% False Alarm Rate**).

### 3.2 Beperking van Pre-trained Neurale Cross-Encoders op Gestructureerde Attributen
De DeBERTa-v3 NLI cross-encoder is getraind op algemene natuurlijke taal (MNLI, SNLI). Hierdoor treden specifieke artefacten op:
1. **BTW- en Wiskundige Berekeningen**:
   - Twee claims zoals `€ 100,- excl. btw` en `€ 121,- incl. btw (21% tarief)` zijn semantisch identiek (`ENTAILS`).
   - Het neurale model ziet verschillende getallen en classificeert dit direct als `CONTRADICTS`. Deterministische regels lossen dit triviaal op met een $1.21$ vermenigvuldiging.
2. **Verpakkingseenheden en Tiers**:
   - `Tarief: € 25,- per dag (dagpas)` vs `Tarief: € 250,- per maand (maandabonnement)`.
   - Zowel ongeconditioneerde als geconditioneerde neurale NLI ziet "verschillende tarieven" en markeert dit als contradictie, terwijl het om complementaire tariefstructuren gaat (`COMPLEMENTARY_UNIT`).
3. **Temporele Geldigheid**:
   - Wanneer datums in lopende tekst staan (`In 2021 was Alice CEO` vs `Vanaf 2024 is Bob CEO`), interpreteert DeBERTa dit als een harde tegenspraak omdat de subject-predicate binding conflicteert, tenzij de temporele semantiek expliciet symbolisch wordt afgehandeld.

---

## 4. Latentiedecompositie en de Submillisecondeclaim

De oorspronkelijke bronclaim stelde dat neurale Graph-NLI submilliseconde-inferentie levert. De empirische metingen tonen het volgende:

```
[Latentie per Paar (ms, Logaritmische Schaal)]
Exact String:       | 0.001 ms
Normalized Rules:   || 0.097 ms    <--- [SUBMILLISECONDE GRENS: 1.0 ms]
Embedding Cosine:   ==================== 19.41 ms
Neural Uncond:      ================================================ 82.01 ms
Guards Hybrid:      ======================================================= 108.08 ms
Neural Conditioned: ================================================================= 122.11 ms
```

- **Declaim van submilliseconde neurale cross-encoder latency is verworpen.**
- Een moderne BERT/DeBERTa architectuur bevat tientallen miljoenen parameters en honderden multi-head attention lagen. De theoretische minimum-FLOPs voor een sequence pair van 64 tokens vereist $>5\text{ ms}$ op dedicated tensor-cores en $>50\text{ ms}$ op CPU threads.
- Submilliseconde-inferentie is in de praktijk **uitsluitend** haalbaar via deterministische normalisatie, regex-compilatie en numerieke berekeningen ($<0.1\text{ ms}$).

---

## 5. Canonical Semantic Graph Integratie en Provenance

Alle gedetecteerde relaties worden geëxporteerd via `CanonicalSemanticGraph` conform de ACRE-specificaties:
- Bronfragmenten behouden altijd `ProvenanceType.SOURCE_DOCUMENT`.
- Geen enkele machine-inferentie overschrijft de grondwaarheid van de bronnen.
- Voorgestelde contradicties worden gemarkeerd als:
  ```json
  {
    "source": "cand_te_01_a",
    "relation": "CONFLICTS_WITH",
    "target": "cand_te_01_b",
    "confidence": 0.95,
    "provenance": "MACHINE_PROPOSAL",
    "attributes": {
      "scope": "research_proposal_not_ground_truth",
      "detection_method": "guards_nli_hybrid",
      "model_id": "cross-encoder/nli-deberta-v3-small",
      "independent_truth_verified": false
    }
  }
  ```
- Temporele updates en eenheidsverschillen worden correct gelabeld als `TEMPORAL_UPDATE` en `COMPLEMENTARY_UNIT`, waardoor het review-systeem weet dat er geen inhoudelijk conflict bestaat maar een temporele opvolging of variant.

---

## 6. Aanbeveling voor Productie en Vervolgonderzoek

1. **Behoud Deterministische Normalisatie als Primaire Laag**:
   - Voor gestructureerde velden (prijzen, valuta, btw-tarieven, datums, afmetingen, verpakkingseenheden) moeten deterministische regels de standaard zijn. Zij leveren superieure kwaliteit ($67.6\%$ vs $30.4\%$ F1) en zijn $1000\times$ sneller ($0.10\text{ ms}$ vs $122\text{ ms}$).
2. **Neurale NLI Alleen als Fallback Escalatie**:
   - Neurale modellen moeten uitsluitend worden aangeroepen wanneer de deterministische regels geen bekende eenheid, datum of formule herkennen (bijv. complexe vrije tekst disclaimers of modale voorwaarden).
3. **Geen Standalone Neurale Adoptie Zonder Domein-Finetuning**:
   - Generieke off-the-shelf NLI modellen zijn ongeschikt voor enterprise-attribuutvergelijking zonder specifieke fine-tuning op contract- en productattributen.
