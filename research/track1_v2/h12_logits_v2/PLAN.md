# Onderzoeksplan H12 v2: Prefill-logits, één-tokenkeuze en generatie onderscheiden

**Track-ID**: `h12_logits_v2`  
**Datum**: 2026-10-25  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/v2/COMMON.md`  

---

## 1. Onderzoeksvraag en Deelclaims

### 1.1 Hoofdvraag
> *Hoeveel kwaliteits- en latencywinst levert directe logitkeuze of één-tokenkeuze op bij begrensde beleidsbeslissingen ten opzichte van korte en uitgebreide generatieve routes? Welke prefixcache- en explanationfunctionaliteit ondersteunt de daadwerkelijk beschikbare runtime, en wanneer heeft een 270M/768M embeddingmodel al voldoende kwaliteit?*

### 1.2 Vooraf Geformuleerde Deelclaims & Toetscriteria

1. **Deelclaim 1 — Runtime-onderscheid Zero-Decode vs. Één-Token**:
   - *Hypothese*: De actieve `llama-server.exe` ondersteunt geen zuivere 0-token decode via `/completion` en `/embeddings` is 501 Not Implemented; de lokaal ondersteunde route is een discrete één-token constrained generatieroute (`n_predict=1`).
   - *Criterium*: Vaststellen van het werkelijk aantal gegenereerde tokens (`tokens_predicted >= 1`).
2. **Deelclaim 2 — Non-inferioriteit Één-Token vs. Korte Constrained Generatie**:
   - *Hypothese*: Één-token constrained generatie behaalt een accuratesse binnen 3,0 procentpunt van de beste korte generatieve route (JSON constrained), met een gepaard 95%-bootstrap betrouwbaarheidsinterval dat non-inferioriteit ($\Delta \ge -3.0\%$) ondersteunt.
3. **Deelclaim 3 — Latencywinst (P95 Reductie)**:
   - *Hypothese*: De end-to-end p95-latency van de één-tokenroute is minimaal **2.0x lager** dan die van de korte constrained generatie en minimaal **5.0x lager** dan die van Full Chain-of-Thought generatie.
4. **Deelclaim 4 — Grenzen van Embeddingmodellen per Taakfamilie**:
   - *Hypothese*: Echte bi-encoders (`google/embeddinggemma-2` 768d en MediaPipe LiteRT 270M) behalen hoge accuratesse (>85%) op pure intent-routing (Family A), maar degraderen significant (<65%) op negaties (Family C) en meervoudige conjuncties (Family D), waar taalmodellen noodzakelijk zijn.
5. **Deelclaim 5 — Conforme Kalibratie vs. Ruwe Modelmassa**:
   - *Hypothese*: Een credible set gebaseerd op 90% ruwe softmaxmassa behaalt onder distributieverschuivingen een onvoorspelbare dekking (<80%), terwijl een formele **Split Conformal Prediction** procedure op een held-out kalibratieset de gewenste empirische dekking $\ge 90\%$ met 95% betrouwbaarheid garandeert.
6. **Deelclaim 6 — Prefix Cache & Lazy Explanation**:
   - *Hypothese*: Bij opeenvolgende uitlegvragen met identieke prefix in llama.cpp toont de runtime-teller `cache_n > 0`, wat bewijst dat de KV-cache van de context behouden blijft en prefill latency voor de uitleg wordt geëlimineerd.

---

## 2. Benchmark Dataset & Groepssplits

We construeren een begrensde beleidsbenchmark (`PolicyBenchmarkV2`) bestaande uit **80 onafhankelijke scenario's**, verdeeld over **5 onafhankelijke beleidsfamilies**:
- **Family A: `intent_routing` (16 items)**: Directe routering naar ACRE UI- en toolcomponenten.
- **Family B: `state_freshness` (16 items)**: Beslissingen geconditioneerd op datastatus (`STALE`, `UNKNOWN`, `VERIFIED`, `CONFLICT`).
- **Family C: `negation_constraints` (16 items)**: Harde negatieve uitsluitingsregels ("mits NIET gecompromitteerd", "geen destructieve DDL zonder dual signoff").
- **Family D: `conjunction_precedence` (16 items)**: Meerstaps-precedentie (prioriteit van centrale directory boven lokale cache; budget én fiat beide vereist).
- **Family E: `ood_edge_cases` (16 items)**: Out-of-distribution beleidsregels (industriële veiligheid, medische compliance, noodinterventies).

### Groepssplits (Geen Template Leakage):
Om data-lekkage tussen train/kalibratie en test te voorkomen, worden de 16 scenario's per familie gegroepeerd in afzonderlijke template-subgroepen:
- **Train / Prior Calibration (30 scenario's)**: 6 scenario's per familie (gebruikt voor prior-bias schatting).
- **Held-out Conformal Calibration (20 scenario's)**: 4 scenario's per familie (uitsluitend gebruikt voor conformele cutoff $\hat{q}$).
- **Dev Split (10 scenario's)**: 2 scenario's per familie (gebruikt voor CoT tokenbudget-afstemming en heuristiekselectie).
- **Frozen Test Split (20 scenario's)**: 4 scenario's per familie (uitsluitend gebruikt voor finale gerapporteerde evaluatie).

### Permutatie-Invariantie:
Voor elk scenario wordt de volgorde van de 4 kandidaten (en hun aliassen A, B, C, D) gerandomiseerd en wordt getoetst of de beslissing van het model invariant is onder permutatie van de kandidatenlijst.

---

## 3. De Zeven Te Evalueren Routes

1. **Route 1: `Rule-Based Baseline`**:
   - Deterministische symbolische beleidsengine die toestand en regels direct parseert en evalueert.
2. **Route 2: `google/embeddinggemma-2 (768d Bi-Encoder)`**:
   - Lokale `SentenceTransformer` instantie op het officiële Google EmbeddingGemma 2 snapshot.
3. **Route 3: `MediaPipe LiteRT 270M Decision Maker`**:
   - `MediaPipeEmbeddingGemma2DecisionProvider` via de officiële C-API met centroid whitening en prior-normalisatie.
4. **Route 4: `Zero-Decode Logits (Prefill-Only)`**:
   - Zuivere 0-token decode route. Status wordt geëvalueerd via de runtime audit (gerapporteerd als niet geëxposeerd door llama-server).
5. **Route 5: `One-Token Constrained Generation (Gemma 4 E4B)`**:
   - `n_predict: 1` met grammar `root ::= [A-D]`, `temperature: 0.0` en logprob uitlezing over de 4 discrete keuzes.
   - Keuze, confidence en conformele predictieset worden berekend uit dezelfde coherente beslisscore.
6. **Route 6: `Short Constrained JSON Generation (Gemma 4 E4B)`**:
   - Korte generatieve baseline (`max_tokens: 24`, grammar: `{"decision": "[A-D]"}`).
7. **Route 7: `Full Chain-of-Thought Generation (Gemma 4 E4B)`**:
   - Volledige redenering voorafgaand aan beslissing. Ruim tokenbudget (384 tokens), waarbij truncatie en onparseerbare formats expliciet als `ABSTENTION / FAILURE` worden geregistreerd.

---

## 4. Evaluatiemetrieken en Statistische Verantwoording

1. **Top-1 Accuratesse & Complete Beslisjuistheid**:
   - Fraction correct op ground truth; onparseerbare outputs tellen als fout.
2. **Conforme Predictieset Kalibratie**:
   - Split Conformal Prediction non-conformity score: $s_i = 1 - P(y_i \mid x_i)$.
   - Quantiel $\hat{q} = \text{Quantile}\left(\frac{\lceil (n_{\text{cal}} + 1)(1 - \alpha) \rceil}{n_{\text{cal}}}, \{s_i\}\right)$ bij target coverage $1 - \alpha = 0.90$.
   - Predictieset: $\mathcal{C}(x) = \{y \in \mathcal{Y} \mid P(y \mid x) \ge 1 - \hat{q}\}$.
   - Rapportage van empirische testdekking met 95% Wilson score-interval en gemiddelde setgrootte.
3. **Kalibratiekwaliteit**:
   - Expected Calibration Error (ECE met 10 bins) en multi-class Brier score.
4. **Latencyprofielen**:
   - Volledige decompositie: model load / prewarm, prefill ms, decode ms, transport ms en totale tijd (mean, p50, p95).
5. **Statistische Hypothesetoets**:
   - Gepaarde 95% bootstrap betrouwbaarheidsintervallen over de testscenario's voor:
     * $\Delta \text{Acc} = \text{Acc}(\text{One-Token}) - \text{Acc}(\text{Short JSON})$;
     * $\text{Ratio}_{\text{p95}} = \text{p95}(\text{Short JSON}) / \text{p95}(\text{One-Token})$.
