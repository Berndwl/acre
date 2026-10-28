# Research Plan — H3 v2: Routeren bij Gelijk Risico en Echte Routekosten

**Track ID:** `h03_cev_v2`  
**Hypothese ID:** `H3`  
**Datum:** 2026-10-25  
**Status:** Pre-registered Research Plan (Fase B)

---

## 1. Onderzoeksvraag en Deelclaims

### Centrale Vraag
> Verlaagt gescheiden technische en semantische risicoschatting de totale escalatielast (gewogen som van LLM- en reviewlast) bij aantoonbaar gelijk semantisch risico ($\text{FAR} \le 2\%$) én niet-triviale autonome dekking ($\ge 20\%$)?

### Afzonderlijke Deelclaims:
1. **Deelclaim C1 (Waarde van Deterministische Guards):**  
   Deterministische prechecks (OCC-versievergelijking en idempotentie) vangen versieconflicten en stale writes af via herlezing (`REOBSERVE`), waardoor technische escalaties naar LLM met minimaal 80% dalen.
2. **Deelclaim C2 (Waarde van Geleerde Dual-Heads):**  
   Het ontkoppelen van technische risicokop ($\hat{r}_{\text{exec}}$) en semantische risicokop ($\hat{r}_{\text{sem}}$) maakt selectieve acceptatie mogelijk, waardoor de totale escalatielast met $\ge 35\%$ daalt ten opzichte van de beste eenvoudige veilige baseline bij gelijke veiligheid.
3. **Deelclaim C3 (Waarde van IPS/DR Propensity Correction):**  
   Doubly Robust training van de semantische kop corrigeert selectiebias bij offline $\epsilon$-audits, waardoor kalibratiedrempels stabieler blijven onder chronologische data-drift.

---

## 2. Harde Baselines en Vergelijkbaarheid

Alle methoden krijgen dezelfde harde guards, refreshmogelijkheid, invoerfeatures en kandidaatopties:

1. **$B_0$: Deterministische Guards met Vaste Reviewregels**  
   - Indien staleness gedetecteerd $\to$ `REOBSERVE`.  
   - Na refresh: vaste heuristische drempel op semantische onzekerheid.  
   - Geen getrainde ML-modellen.
2. **$B_1$: Deterministische Guards + Eén Gekalibreerde Score (Single-Score Head)**  
   - Eén getrainde MLP-kop schat gecombineerd faalrisico $\hat{r}_{\text{comb}} = P(\text{Taak Faalt})$.  
   - Zelfde deterministische guards en `REOBSERVE`-refresh.  
   - Gekalibreerd op de Calibration-split voor de target $\alpha = 0.02$.
3. **$B_2$: Deterministische Guards + Twee Naïeve Heads (Supervised)**  
   - Twee gescheiden MLP-koppen ($\hat{r}_{\text{exec}}$ en $\hat{r}_{\text{sem}}$) getraind met standaard BCE op geobserveerde data.  
   - Gate 1: technisch risico $\to$ `REOBSERVE`.  
   - Gate 2 (na refresh): semantisch risico $\to$ `AUTO_EXEC` / `ASK_REVIEW` / `LLM_FALLBACK`.
4. **$B_3$: CEV-Router (Twee Heads met Doubly Robust / IPS Correctie + Safe Abstain)**  
   - Zelfde architectuur als $B_2$, maar $\hat{r}_{\text{sem}}$ getraind met Doubly Robust counterfactual loss.  
   - Safe abstain fallback: als geen drempel $\text{FAR} \le \alpha$ haalt, wordt `AUTO_EXEC` uitgeschakeld.

---

## 3. Chronologische Sessiesplits en Drift-opzet

In plaats van willekeurige shuffle worden 2.500 episodes gegenereerd over 6 expliciete sessiefamilies:
1. **Train-split:** Sessiefamilies `family_A_early` en `family_B_mid` ($N = 1.000$, vroege periode).
2. **Dev-split:** Sessiefamilie `family_C_dev` ($N = 250$, voor tuning en hyperparameter-selectie).
3. **Calibration-split:** Sessiefamilie `family_D_cal` ($N = 250$, uitsluitend voor het bepalen van conformele drempels $\hat{\lambda}$).
4. **In-Distribution Test-split:** Sessiefamilie `family_E_test` ($N = 500$, latere periode onder zelfde verdeling).
5. **Drift Test-split:** Sessiefamilie `family_F_drift` ($N = 500$, verhoogde concurrency, hogere stale write frequentie, en verschoven prompt-ruis).

---

## 4. Meting, Event-Level Routekosten en Primaire Criteria

### 4.1 Primaire Veiligheidsmaat
$$\text{FAR}_{\text{all\_auto}} = \frac{\text{foutieve autonome commits}}{\text{alle autonome commits (inclusief post-refresh commits)}}$$
*Harde regel:* Indien de noemer nul is ($\text{commits} = 0$), is $\text{FAR} = \text{null}$. Nulacceptatie kan **nooit** slagen als veilige autonomie!  
Daarnaast wordt de 95% Clopper-Pearson / Wilson score bovengrens gerapporteerd: vereist $\text{Upper}_{95\%}(\text{FAR}) \le 0.02$.

### 4.2 Dekkingseisen
- **Autonome Taakdekking:** $\text{Coverage}_{\text{auto}} = \frac{\text{alle autonome commits}}{N} \ge 0.20$ (minimaal 20% van de taken moet autonoom worden afgehandeld).
- **Correcte Autonome Dekking:** $\text{Coverage}_{\text{correct\_auto}} = \frac{\text{correcte autonome commits}}{N}$.
- **Verified Task Success Rate (V-TSR):** $\text{V-TSR} \ge \text{V-TSR}(B_0) - 0.02$ (maximaal 2 procentpunt verlies ten opzichte van de deterministische baseline).

### 4.3 Gebeurtenisniveau-Kostenfunctie
Elke stap in het traject wordt gelogd als discreet event:
$$L = 1.0 \times N_{\text{LLM\_calls}} + 0.25 \times N_{\text{Review\_events}} + 0.02 \times N_{\text{Refresh\_reads}} + 0.005 \times N_{\text{Auto\_commits}}$$
Alle LLM-calls en review-events die plaatsvinden na een refresh of retry worden expliciet meegeteld.

### 4.4 Hoofdcriterium voor Efficiëntiewinst
$$\text{Reductie in Escalatielast} = \frac{L_{\text{beste\_baseline}} - L_{B3}}{L_{\text{beste\_baseline}}} \ge 35\%$$
met een gepaard tweezijdig 95%-betrouwbaarheidsinterval strikt boven nul ($p < 0.05$).

### 4.5 Gevoeligheidsanalyse (Oracle vs. Realistisch)
- **Oracle-ceiling:** Reviewer en LLM corrigeren 100% accuraat.
- **Realistische foutanalyse:** Menselijke review mist 5% van de fouten; LLM heeft 8% faalkans op OOD/ambigue gevallen. Toont de impact op de Pareto-curve.

---

## 5. Experimentele Uitvoering en Seeds

- **Seeds:** 5 vooraf vastgelegde seeds: `[42, 123, 456, 789, 999]`.
- **Statistiek:** Gepaarde $t$-toetsen en bootstrapped 95%-betrouwbaarheidsintervallen over de sessiefamilies.
- **Stop / Go & Verdictregels:**
  - `SUPPORTED`: Voldaan aan alle 4 criteria (FAR $\le 0.02$ met 95% CI $\le 0.02$, Coverage $\ge 0.20$, Lastreductie $\ge 35\%$ met 95% CI > 0, en $\Delta \text{V-TSR} \ge -2\%$).
  - `NOT_SUPPORTED`: De hoofdtoets is geldig uitgevoerd, maar de claim wordt statistisch weerlegd (bv. lastreductie $< 35\%$ of onvoldoende dekking).
  - `INCONCLUSIVE`: Indien de veilige baseline zelf geen $\ge 20\%$ coverage haalt of statistische precisie ontoereikend is.
