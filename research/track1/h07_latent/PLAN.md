# H7 Onderzoeksplan: Latente Transitievoorspelling boven ACRE-Toestanden (Latent-ACRE-JEPA)

**Track-ID:** `h07_latent`  
**Datum:** 2026-10-24  
**Auteur:** Zelfstandige Research Agent (H7)  
**Referentiedocument:** `research/research-track1.md` (SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)  
**Baseline-manifest:** `docs/research-track1/BASELINE.json` (23 geverifieerde bestanden, 0 deviaties)  

---

## 1. Probleemstelling & Onderzoeksvraag

In het Gemini-syntheserapport (`research-track1.md`, o.a. sectie 1.2, tabel sectie 3, en sectie 4.5/H7) wordt voorgesteld:
> *"H7 — Symbolisch-Latente Effectvoorspeller voor Pre-Executie Veiligheid (Latent-ACRE-JEPA): In meerstaps workflows voor procesbesturing of data-mutatie traint Latent-ACRE-JEPA een compacte transitie-predictor $T_{\psi}(z_t, e_a) \rightarrow \hat{z}_{t+1}$ (5M parameters) in de 256d EmbeddingGemma 2-ruimte... Als de voorspelde post-actie representatie $\hat{z}_{t+1}$ verder van de Goal-embedding afdrijft dan de huidige toestand $z_t$, blokkeert ACRE de uitvoering preventief... Target: ten minste 15% reductie in benodigde ACRE-rollbacks op meerstaps workflows (3–5 stappen)."*

De formele onderzoeksvraag luidt:
> **Voegt een klein geleerd transitiemodel (zoals Latent-ACRE-JEPA) iets toe aan meerstapsplanning boven expliciete toestandsovergangen, deterministische precondities en korte symbolische lookahead?**

### Kernvragen voor empirische verificatie:
1. Kan een latente embedding-predictor betrouwbaar onderscheid maken tussen veilige toestandsovergangen en fatale dead-ends/autorisatiefouten die afhangen van discrete numerieke of identiteitsgrenzen (bijv. OCC versienummers, lock-deadlines, resourcequota)?
2. Is "afstand tot een goal-embedding" een veilige of monotone maatstaf voor voortgang en autorisatie in multi-staps workflowplanning?
3. Hoe verhoudt een zuiver symbolische lookahead (met expliciete guards) zich tot een supervised numerieke predictor, een puur latent JEPA-model, en een hybride vorm, onder identieke zoekbudgetten ($B$) en observatievensters?

---

## 2. Geverifieerde Primaire Bronnen & Prior Art

1. **UI-JEPA (Fu et al., Apple, arXiv:2409.04081, 2024)**  
   *UI-JEPA: Video-transformer getraind met masked frame prediction in latente ruimte + gefinetunede LLM-decoder.*  
   *Bevinding:* UI-JEPA richt zich op continue video/pixel-observaties in web-GUIs waar geen expliciete AST of formele toestand beschikbaar is. In ACRE is de toestand echter al een formele property graph (`CanonicalGraph`, `DeveloperPlatformRuntime`) met expliciete versies en OCC-locks.

2. **I-JEPA / V-JEPA & VICReg (Assran et al., CVPR 2023; Bardes, Ponce, LeCun, ICLR 2022)**  
   *VICReg: Variance-Invariance-Covariance Regularization for Self-Supervised Learning.*  
   *Relevantie:* Voorkomt representatiecollapse zonder negatieve samples via een variantieterm ($\text{std}(z) \ge 1$) en een covariantie-decorrelatieterm ($\text{Cov}(z)_{i \neq j} \to 0$). We implementeren deze exacte collapsepreventie voor ons latente kandidaatmodel.

3. **Symbolic AI & Automated Planning (Ghallab, Nau, Traverso, 2004; Russell & Norvig, 4th ed.)**  
   *STRIPS/PDDL planning vs Model-Based Reinforcement Learning.*  
   *Relevantie:* In discrete algebraïsche domeinen met bekende executiecontracten is symbolische lookahead exact, bewijsbaar correct en levert geen valse acceptaties op ($\text{FAR} = 0\%$).

---

## 3. Simulator- & Omgevingsarchitectuur

We bouwen een modulaire, reproduceerbare ACRE-transitiesimulator met vier verschillende workflow- en graphfamilies:

| Familie-ID | Taakbeschrijving | Kenmerken & Valkuilen | Aantal Stappen |
|---|---|---|---|
| `FAM_DOC_INGEST` | Multi-staps document- en data-ingestie | Schema-validatie, span-extractie, optimistic locking, token-budget | 3–5 stappen |
| `FAM_UI_PATCH` | React/shadcn UI-patch planning | Dirty subgraph analyse, component-mutatie, readback-verificatie | 3–5 stappen |
| `FAM_RESOURCE_LEASE` | Concurrency & resource management | Gedistribueerde leases, quota-uitputting, race conditions, dead-ends | 4–5 stappen |
| `FAM_DB_MIGRATION` | Schema-evolutie & data-mutatie | Onomkeerbare mutaties, foreign-key integriteit, rollback-kosten | 4–6 stappen |

Elke toestand $s_t$ bevat:
- **Exacte discrete status:** Actieve stap, open transacties, bezette leases, foutvlaggen, OCC versienummers.
- **Partiële / continue observaties:** Genormaliseerde featurevectoren en semantische tekstcontext (gecodeerd via een 256d representatieve embedding).
- **Hard constraints:** Precondities per capability (bijv. `lock_acquired == True`, `version == current_version`, `budget >= cost`).

---

## 4. Te vergelijken Baselines & Modellen

Onder een **strikt identiek zoekbudget** (beam search / lookahead met breedte $K=3$, diepte $H=3$):

1. **B0: Greedy Reactive Baseline (No Predictor / No Lookahead)**  
   Kiest lokaal de actie met de hoogste heuristische affiniteit of semantische doelovereenkomst. Geen toekomstsimulatie.
2. **B1: Pure Symbolic Preconditions + Symbolic Lookahead (ACRE Reference Guard)**  
   Gebruikt expliciete precondities en harde guards in een deterministische lookahead-boom.
3. **B2: Supervised Numeric/Feature Predictor (Tabular MLP)**  
   Traint een supervised neuraal netwerk om de exacte state-delta $\Delta s_{t+1} = s_{t+1} - s_t$ en foutkans $P(\text{error} \mid s_t, a)$ te voorspellen via MSE + BCE-loss.
4. **C3: Latent-ACRE-JEPA Model ($T_\psi(z_t, e_a) \rightarrow \hat{z}_{t+1}$)**  
   Representeert toestand in een 256d latente ruimte $z_t$. Predictor $T_\psi$ voorspelt $\hat{z}_{t+1}$. Getraind met predictor MSE + VICReg collapse-preventie (variantie- en covariantie-boetes). Gebruikt afname van afstand tot goal-embedding als sturings-/blokkeringscriterium.
5. **C4: Hybride Neuro-Symbolische Lookahead**  
   Harde symbolische precondities filteren illegale acties vooraf; het latente model rankt of evalueert overblijvende geldige takken.

---

## 5. Splits & Evaluatiemetrics

### Dataset Splits:
- **In-Domain Splits:** 800 episodes (Train: 600, Dev: 100, In-Domain Test: 100) verdeeld over Families 1 & 2.
- **Out-of-Domain / Cross-Family Split:** 200 episodes op Families 3 & 4 (volledig ongezien tijdens training) om overdraagbaarheid naar nieuwe graph-topologieën te toetsen.

### Vooraf vastgelegde Succescriteria & Metrics:
1. **Verified Task Success Rate (V-TSR):** Percentage runs dat het doel bereikt met volledige invariant-verificatie ($V_{\text{exec}} = 1$).
2. **Rollback Rate (%):** Aandeel stappen dat teruggedraaid moet worden wegens falende verificatie.
3. **Dead-End Rate (%):** Aandeel episodes dat vastloopt in een onherstelbare toestand.
4. **False Acceptance Rate (FAR):** Percentage acties dat door het model als "veilig/doelgericht" werd voorspeld maar in werkelijkheid faalde of een harde restrictie schond.
5. **p95 Latency per Planning Step (ms):** Inferentietijd per beslismoment.
6. **Model Parameters & VRAM Footprint:** Aantal gewichten en geheugengebruik.

### Hypothese-uitkomst Criteria:
- **SUPPORTED:** Latent-ACRE-JEPA behaalt $\ge 15\%$ relatieve rollback-reductie ten opzichte van de baselines zónder dat de FAR boven $\alpha = 1.0\%$ uitkomt.
- **NOT_SUPPORTED:** Latent-ACRE-JEPA faalt om rollback-reductie te bieden, óf introduceert onaanvaardbare FAR ($> 1.0\%$), óf presteert significant slechter dan pure symbolische lookahead ($\text{V-TSR}_{\text{latent}} < \text{V-TSR}_{\text{symbolic}}$).
- **INCONCLUSIVE:** Resource- of datalimieten verhinderen een betrouwbare vergelijking.
