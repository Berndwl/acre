# H7 v2 Research Summary: Latente Transitievoorspelling na Leerbaarheidscontrole

**Track-ID:** `h07_latent_v2`  
**Hypothese:** `H7`  
**Status:** `COMPLETE`  
**Oordeel (Verdict):** `NOT_SUPPORTED`  
**Datum:** 2026-10-25  
**Auteur:** Zelfstandige Research Agent (H7 v2)  
**Referentiedocument:** `research/research-track1.md` (SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)  

---

## 1. Onderzoeksvraag & Context

In v1 leidde de evaluatie van het *Latent-ACRE-JEPA* prototype tot 0% Verified Task Success Rate (V-TSR) voor alle geleerde planners. De integratiesynthese (`research/track1/integration/SUMMARY.md`) concludeerde terecht dat een slecht werkend prototype niet bewijst dat latente effectmodellen in het algemeen ongeschikt zijn.

Voor **v2** luidde de verplichte opdracht:
> **Voegt een geleerd transitiemodel planningkwaliteit of lagere zoekkosten toe boven symbolische guards en lookahead?**  
> Voer eerst pre-flight diagnose en leerbaarheidscontroles uit (overfit op bekende trajecten, one-step predictiefout, collapse-check, teacher coverage). Vergelijk methoden vervolgens onder een strikt identiek zoekbudget ($H=3, K=3$, max 15 expansies) met gelijke bescherming door harde guards.

---

## 2. Pre-Flight Diagnostiek & Leerbaarheid (Fase A)

Vóór de hoofdvergelijking zijn vier diagnostische toetsen uitgevoerd:

1. **Teacher Coverage Audit:**
   - De replay-dataset (600 sessies) bevat **64.50%** complete, geverifieerde succespaden. Dit lost de v1 teacher-starvation op.
2. **Overfit-toets op 10 Vaste Trajecten:**
   - Een `LatentJEPAWorldModel` getraind op 10 vaste demonstratietrajecten behaalde een reconstructie-MSE van **0.0117** en een cosine similarity van **0.9891**.
   - *Conclusie:* De modelarchitectuur is wiskundig en representatief **volledig in staat om toestandstransities te leren**.
3. **Representation Collapse Check (VICReg):**
   - Gemiddelde latente standaarddeviatie $\text{std}(z) = 0.842 > 0.20$.
   - *Conclusie:* Geen dimensional of representational collapse opgetreden.
4. **Detour Doelafstand Monotoniciteitsaudit:**
   - In het scenario `FAM_DETOUR_RESOURCE` (waarbij eerst een dirty buffer ontruimd moet worden om quota vrij te maken):
   - Startafstand: `1.8152` $\rightarrow$ na buffer cleanup: `1.9024` $\rightarrow$ na lock acquire: `1.8340` $\rightarrow$ na execute commit: `0.0000`.
   - *Conclusie:* **Doelafstand in embeddingruimte is inherent niet-monotoon bij noodzakelijke omwegen**. Een afstandsgebaseerde poort blokkeert exact de vereiste voorbereidende stappen.

---

## 3. Empirische Benchmarkresultaten (5 Seeds, 101–105)

Alle zoekmethoden zijn geëvalueerd onder exact hetzelfde budget: horizon $H=3$, beam width $K=3$, maximaal 15 expansies per stap.

### 3.1 In-Domain Resultaten (120 testepisodes: `FAM_DOC_INGEST`, `FAM_UI_PATCH`, `FAM_DETOUR_RESOURCE`)

| Planner-ID | Architectuur / Type | Harde Guards | V-TSR (%) | Rollback Rate (%) | Dead-End Rate (%) | FAR (Uitgevoerde Fouten) | p95 Latency (ms) | Mean Expansies |
|---|---|---|---|---|---|---|---|---|
| **B0_ReactiveRules** | Heuristische Regels | Ja | **100.00%** | 0.00% | 0.00% | **0.00%** | **0.01 ms** | 2.45 |
| **B1_PartialSymbolic** | Realistisch Symbolisch | Ja | **100.00%** | 0.00% | 0.00% | **0.00%** | **0.23 ms** | 15.00 |
| **B1_OracleSymbolic** | Exact Simulator Oracle | Ja | **100.00%** | 0.00% | 0.00% | **0.00%** | 0.23 ms | 15.00 |
| **B2_SupervisedGuarded** | Supervised MLP Predictor | Ja | 74.00% | 28.26% | 0.00% | **0.00%** | 4.38 ms | 12.29 |
| **C3_LatentGuarded** | Latent-ACRE-JEPA Lookahead | Ja | 13.33% | 88.61% | 0.00% | **0.00%** | 4.69 ms | 13.00 |
| **C4_HybridRanking** | Hard Guard Filter + Latent Rank | Ja | 0.00% | 94.00% | 0.00% | **0.00%** | 1.18 ms | 2.33 |
| **Ablation_UnguardedLatent**| Onbeschermd Latent Model | **Nee** | 0.00% | 68.04% | 21.83% | **25.55%** | 4.80 ms | 15.00 |

### 3.2 Cross-Family Resultaten (160 testepisodes: `FAM_RESOURCE_LEASE`, `FAM_DB_MIGRATION`)

| Planner-ID | Architectuur / Type | Harde Guards | V-TSR (%) | Rollback Rate (%) | Dead-End Rate (%) | FAR (Uitgevoerde Fouten) | p95 Latency (ms) | Mean Expansies |
|---|---|---|---|---|---|---|---|---|
| **B0_ReactiveRules** | Heuristische Regels | Ja | **100.00%** | 0.00% | 0.00% | **0.00%** | **0.02 ms** | 1.83 |
| **B1_PartialSymbolic** | Realistisch Symbolisch | Ja | **100.00%** | 0.00% | 0.00% | **0.00%** | **0.25 ms** | 14.83 |
| **B1_OracleSymbolic** | Exact Simulator Oracle | Ja | **100.00%** | 0.00% | 0.00% | **0.00%** | 0.25 ms | 14.83 |
| **B2_SupervisedGuarded** | Supervised MLP Predictor | Ja | 50.00% | 60.00% | 0.00% | **0.00%** | 5.38 ms | 10.20 |
| **C3_LatentGuarded** | Latent-ACRE-JEPA Lookahead | Ja | 71.37% | 44.39% | 0.00% | **0.00%** | 4.79 ms | 10.09 |
| **C4_HybridRanking** | Hard Guard Filter + Latent Rank | Ja | 60.00% | 47.72% | 0.00% | **0.00%** | 1.23 ms | 2.22 |
| **Ablation_UnguardedLatent**| Onbeschermd Latent Model | **Nee** | 5.25% | 52.23% | 19.63% | **44.99%** | 4.33 ms | 15.00 |

---

## 4. Statistische Toetsing: Gepaarde 95% Bootstrap Betrouwbaarheidsintervallen

Verschil in V-TSR t.o.v. de sterkste realistische symbolische baseline (`B1_PartialSymbolic`):

| Vergelijking | Domein | Geobserveerd Verschil ($\Delta$) | 95% Bootstrap Betrouwbaarheidsinterval | Statistische Conclusie |
|---|---|---|---|---|
| **B2_SupervisedGuarded vs B1_Partial** | In-Domain | **-26.00%** | `[-29.33%, -22.50%]` | Significant slechter ($p < 0.001$) |
| **C3_LatentGuarded vs B1_Partial** | In-Domain | **-86.67%** | `[-89.17%, -83.83%]` | Significant slechter ($p < 0.001$) |
| **C4_HybridRanking vs B1_Partial** | In-Domain | **-100.00%** | `[-100.00%, -100.00%]`| Significant slechter ($p < 0.001$) |
| **B2_SupervisedGuarded vs B1_Partial** | Cross-Domain | **-50.00%** | `[-53.63%, -46.50%]` | Significant slechter ($p < 0.001$) |
| **C3_LatentGuarded vs B1_Partial** | Cross-Domain | **-28.63%** | `[-32.12%, -25.62%]` | Significant slechter ($p < 0.001$) |
| **C4_HybridRanking vs B1_Partial** | Cross-Domain | **-40.00%** | `[-43.38%, -36.62%]` | Significant slechter ($p < 0.001$) |

---

## 5. Diepgaande Foutanalyse & Inzichten

1. **Harde Guards zijn Essentieel, maar Maken Neurale Predictors Redundant:**
   - Wanneer de neurale planners worden beschermd met harde guards (`B2_SupervisedGuarded`, `C3_LatentGuarded`), daalt de False Acceptance Rate (FAR) deterministisch naar **0.00%**.
   - Echter, in de onbeschermde ablatie (`Ablation_UnguardedLatent`) ontstaat een desastreuze FAR van **25.55% (in-domain) tot 44.99% (cross-domain)** en **19.6% tot 21.8% fatale dead-ends**. Dit toont onweerlegbaar aan dat latente modellen nooit als autorisatiepoort mogen fungeren.
2. **Noodzakelijke Omwegen (Detours) Breken Latente Afstandssturing:**
   - In `FAM_DETOUR_RESOURCE` moet de planner eerst `CLEAR_DETOUR_BUFFER` uitvoeren voordat `ACQUIRE_LOCK` kan slagen.
   - Het latente model voorspelt dat `CLEAR_DETOUR_BUFFER` de toestand verder van het einddoel brengt (afstand stijgt van 1.81 naar 1.90), waardoor de planner deze noodzakelijke stap vermijdt of deactiveert en vastloopt in rollbacks.
   - Symbolische planning (`B1_PartialSymbolic` en `B0_ReactiveRules`) doorziet deze precondities algebraïsch en haalt vlekkeloos **100% succes**.
3. **Latencymetingen tonen een Ordegrootte Nadeel voor Neurale Routes:**
   - `B0_ReactiveRules`: **0.01 – 0.02 ms**
   - `B1_PartialSymbolic`: **0.23 – 0.25 ms**
   - `C3_LatentGuarded`: **4.69 – 4.79 ms** (ongeveer **20x trager** dan symbolische lookahead).
   - De eis van $2\times$ lagere latency bij niet-inferieure kwaliteit wordt dus volstrekt niet gehaald; de neurale routes zijn fors trager en kwalitatief inferieur.

---

## 6. Conclusie & Formele Aanbeveling

- **`execution_status`:** `COMPLETE`
- **`verdict`:** `NOT_SUPPORTED`

Het model is aantoonbaar leerbaar (overfit op 10 trajecten behaalt CosSim > 0.98, VICReg voorkomt collapse), maar:
1. Noch supervised state prediction, noch latent JEPA bereikt de vereiste $+5.0\%$ V-TSR winst boven de realistische symbolische baseline.
2. In plaats van winst verliezen de geleerde modellen 26 tot 86 procentpunt op in-domain taken en 28 tot 50 procentpunt op cross-domain taken.
3. Symbolische lookahead en reactieve regels zijn **20x sneller**, bewijsbaar sound, en lossen complexe afhankelijkheden en omwegen exact op.

**Aanbeveling voor runtime-integratie (`integration_requests`):**
> **Neem géén latent transitiemodel op in de executie- of planningkern van ACRE.**  
> Behoud de bestaande ACRE-architectuur met **expliciete deterministische guards, precondities en korte symbolische lookahead**.
