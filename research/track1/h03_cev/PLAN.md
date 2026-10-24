# Research Plan — H3: Counterfactual Execution-Verified State Predictor & Escalation Router (CEV-Router)

**Track ID:** `h03_cev`  
**Hypothesis ID:** `H3`  
**Datum:** 2026-10-24  
**Status:** Pre-registered Research & Experiment Plan

---

## 1. Onderzoeksvraag en Doelstelling

### Onderzoeksvraag
> Verbetert gescheiden technische en semantische risicoschatting de keuze tussen opnieuw observeren (`REOBSERVE`), menselijke review (`ASK_REVIEW`), LLM-fallback (`LLM_FALLBACK`) en stoppen (`ABORT_NO_MODEL`) ten opzichte van deterministische checks plus één gecombineerde score?

### Achtergrond en Hypothese (H3)
In autonome systemen zoals ACRE falen acties om fundamenteel verschillende redenen:
1. **Technische uitvoeringsfouten ($V_{\text{exec}} = \text{FAILED}$):**
   - Versieconflicten (stale writes door optimistische concurrency control, OCC);
   - Idempotentie-botsingen of dubbele aanroepen;
   - Verificatie-discrepanties (waarbij een executor succes rapporteert, maar synchrone readback aantoont dat de mutatie niet is toegepast — zgn. *controlled false success*);
   - Timeouts of onbereikbare observaties ($V_{\text{exec}} = \text{UNKNOWN}$).
2. **Semantische inhoudsfouten ($Y_{\text{sem}} = 0$ / $\text{CORRECTS} = 1$):**
   - De actie slaagt technisch en de database-rij wordt geverifieerd ($V_{\text{exec}} = \text{VERIFIED}$), maar de geschreven waarde is inhoudelijk onjuist (bv. factuurtotaal inclusief ipv exclusief btw, verkeerd e-mailadres, verkeerde kandidaat).
   - Als een actie technisch faalt (bv. stale write), zegt dit *niets* over de semantische juistheid van de kandidaatwaarde.
   - Omgekeerd: een succesvol weggeschreven foute waarde blijft semantisch fout.

Een routeringssysteem dat technische en semantische onzekerheid mengt in één score, reageert suboptimaal:
- Bij dreigend technisch falen (hoge staleness) escaleert een single-score router onnodig naar een duur taalmodel (`LLM_FALLBACK`), terwijl een LLM een stale databaseversie niet kan oplossen — alleen een goedkope herobservatie (`REOBSERVE`) kan dat.
- Bij semantische ambiguïteit escaleert een single-score router soms naar herobservatie (zinloos bij een semantisch ambigue prompt) of naar directe uitvoering met stille data-corruptie tot gevolg.

De hypothese stelt dat een **duaal risicomodel** (met gescheiden heads $\hat{r}_{\text{exec}}$ en $\hat{r}_{\text{sem}}$ gekoppeld aan tweetraps conformele risicobeheersing) het aantal onnodige LLM-escalaties bij technische conflicten met ten minste 80% verlaagt, het totale fallback-percentage onder de 15% houdt, en de False Acceptance Rate (FAR) begrenst conform een vooraf ingesteld risiconiveau $\alpha \le 0.02$.

---

## 2. Geverifieerde Aannames en Audit van het Referentierapport

1. **Locatie referentierapport:**  
   Het brondocument `research-track1.md` bevindt zich in de repository onder `research/research-track1.md` met SHA256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`.
2. **Audit H3 en MVP 3:**  
   Paragrafen 1.3, 2.1, 3 (H3), 4.3 (CEV-Router) en 6.2 (MVP 3) specificeren:
   - Gescheiden voorspellingskoppen: $\hat{r}_{\text{exec}} \approx P(V_{\text{exec}} = \text{FAILED} \mid X)$ en $\hat{r}_{\text{sem}} \approx P(\text{CORRECTS} = 1 \mid X, V_{\text{exec}} = \text{VERIFIED})$.
   - Training van de semantische kop met Doubly Robust / Inverse Propensity Scoring om selectiebias in offline logs te corrigeren.
   - Conformal Risk Control op een gediscretiseerd rooster $\Lambda_{\text{exec}} \times \Lambda_{\text{sem}}$.
   - Harde regel: Writeguards, idempotentie en autorisatie mogen **nooit** door een model worden overruled.
3. **Audit van Causale Identificeerbaarheid en Transportbeperkingen:**
   - **Positiviteit (Overlap):** Deterministische historische logs bevatten geen uitkomsten voor nooit gekozen acties ($p_0(a \mid x) = 0$). Off-policy policy evaluation over alle actieroutes is wiskundig **niet identificeerbaar** vanuit zuiver deterministische logs.
   - **Audit-propensity versus Actie-exploratie:** Een $\epsilon$-greedy audit op autonoom geaccepteerde acties ($p_0(\text{audit} \mid \text{AUTO\_EXEC}) = \epsilon \approx 0.05$) identificeert de selectieve foutkans op $\text{AUTO\_EXEC}$ via IPS/DR, maar geeft géén observatie van wat er zou gebeuren als een afgewezen actie wél was uitgevoerd.
   - **Transportbeperking:** Evaluatie van hypothetische tegenfeitelijke routes vereist een gecontroleerde simulator waarin counterfactuals voor identieke begintoestanden exact kunnen worden getoetst. In productie gelden deze garanties uitsluitend onder de aanname van uitwisselbaarheid (exchangeability) en $\epsilon$-audit logging.

---

## 3. Formele Labeldefinities en Features

### Labels
- **$V_{\text{exec}} \in \{\text{VERIFIED}, \text{FAILED}, \text{UNKNOWN}\}$:**
  - $\text{VERIFIED}$: Actie geaccepteerd door executor én geverifieerd via readback.
  - $\text{FAILED}$: OCC-versieconflict, idempotentie-weigering of readback-discrepantie (gecontroleerde false success).
  - $\text{UNKNOWN}$: Readback time-out of onbereikbare observatie (wordt **nooit** automatisch geïnterpreteerd als semantisch fout!).
- **$Y_{\text{sem}} \in \{1 \text{ (JUIST)}, 0 \text{ (FOUT)}, \text{UNOBSERVED}\}$:**
  - $1$: Waarde komt exact overeen met onafhankelijke semantische ground truth.
  - $0$: Waarde wijkt af van de doelwaarde (of reviewer geeft $\text{CORRECTS}$).
  - $\text{UNOBSERVED}$: Actie is autonoom uitgevoerd zonder audit, of actie is niet uitgevoerd.

### Features ($X_t$, uitsluitend bekend vóór de beslissing)
1. `staleness_ticks`: Tijd/mutaties sinds de laatste inspectie van het record.
2. `concurrency_level`: Actieve gelijktijdige taken op hetzelfde record/domein.
3. `idempotency_seen`: Of het idempotency-token al eerder in de cache voorkwam.
4. `executor_error_prior`: Historisch faalpercentage van de betrokken capability.
5. `semantic_confidence`: Hoogste modelscore $\max_k p_k$ uit de upstream Decision Maker.
6. `candidate_margin`: Verschil tussen top-1 en top-2 kandidaat ($\Delta p = p_{(1)} - p_{(2)}$).
7. `ood_distance`: Mahalanobis- of cosinus-afstand tot de centroid van bekende invoerpatronen.
8. `graph_conflict_count`: Aantal conflicterende bronnen/claims in de semantische graph voor dit attribuut.
9. `prompt_ambiguity`: Indicator van meervoudige kandidaat-entiteiten in de broncontext.

---

## 4. Te Vergelijken Baselines en Routeringsbeleid

### Baselines
1. **$B_0$: Deterministische Regels (Geen ML)**
   - Controleert versie en preconditie. Indien versie verouderd is, direct `REOBSERVE`.
   - Vaste heuristische drempel op semantische onzekerheid.
2. **$B_1$: Deterministische Guards + Single-Score Head**
   - Eén getrainde MLP-kop schat een gecombineerd risico $\hat{r}_{\text{comb}} = P(\text{Taak Faalt})$.
   - Beslisregel: als $\hat{r}_{\text{comb}} > \tau$, routeer naar `LLM_FALLBACK` of `ASK_REVIEW`.
3. **$B_2$: Dual-Head met Naive Supervised Learning**
   - Twee gescheiden MLP-koppen ($\hat{r}_{\text{exec}}$ en $\hat{r}_{\text{sem}}$), beide getraind met standaard Binary Cross-Entropy op de geobserveerde data zonder propensity-correctie.
4. **$B_3$: CEV-Router (Dual-Head met Doubly Robust Loss + Conformal Risk Control)**
   - $\theta_{\text{exec}}$ getraind met BCE op alle runs (volledig geobserveerd via readbacks).
   - $\theta_{\text{sem}}$ getraind met Doubly Robust loss op basis van gelogde audit-propensities $p_0(\text{audit} \mid X)$.
   - Conformeel rooster $\Lambda = \Lambda_{\text{exec}} \times \Lambda_{\text{sem}}$ gekalibreerd op de Calibration-split.

### Beslislogica van de CEV-Router
```
Poort 1 (Technisch Risico):
  Als deterministische writeguards falen:
      STOP / REJECT (geen model mag guards overrulen!)
  Als r_hat_exec > lambda_exec:
      Routeer naar REOBSERVE (lees toestand opnieuw; escaleer NIET naar LLM)

Poort 2 (Semantisch Risico, uitsluitend als technisch risico aanvaardbaar is):
  Als r_hat_sem <= lambda_sem_low EN ood_distance <= ood_thresh:
      AUTO_EXEC (met epsilon=0.05 kans op achtergrond-audit)
  Als lambda_sem_low < r_hat_sem <= lambda_sem_high:
      ASK_REVIEW (gericht veld uitvragen aan gebruiker/mens)
  Als r_hat_sem > lambda_sem_high OF ood_distance > ood_thresh:
      LLM_FALLBACK (of ABORT_NO_MODEL onder LOCAL_ONLY beleid)
```

---

## 5. Experimentele Splits en Simulatoropzet

- **Dataomvang:** $N = 2.000$ gesimuleerde taken over geïsoleerde SQLite-records (vergelijkbaar met ShowcaseStore / EffectStore uit ACRE).
- **Splits:**
  - Train: 50% ($N = 1.000$)
  - Development: 15% ($N = 300$)
  - Calibration: 15% ($N = 300$, voor conformele drempels $\hat{\lambda}$)
  - Test: 20% ($N = 400$, onaangeraakt tot eindevaluatie)
- **Foutverdeling (realistisch gemengd):**
  - Natuurlijke semantische ambiguïteit: 20% van de gevallen
  - Stale writes (OCC-versieconflict): 15% van de gevallen
  - Controlled false success (executor meldt succes, readback constateert mismatch): 10% van de gevallen
  - Readback timeout/UNKNOWN: 5% van de gevallen
  - Schone / succesvolle gevallen: 50% van de gevallen

---

## 6. Pre-Registered Evaluatiecriteria en Stop/Go

### Harde Falsificatiecriteria (uit h03-dual-risk-routing.md en research-track1.md)
1. **Reductie onterechte LLM-escalaties bij louter technische fouten:**  
   $\ge 80\%$ daling ten opzichte van $B_1$ (Single-Score).
2. **Totaal LLM-fallback percentage:**  
   $< 15\%$ op de testset.
3. **False Acceptance Rate (FAR op AUTO_EXEC):**  
   $\le \alpha = 2.0\%$ (empirische risicobeheersing).
4. **V-TSR (Verified Task Success Rate):**  
   Hoger dan of gelijk aan deterministische baseline $B_0$.

### Stop/Go & Verdict-regels
- **SUPPORTED:** Aan alle 4 kwantitatieve criteria voldaan op de Test-split, met een statistisch significant voordeel van de dual-head scheiding boven de single-score baseline.
- **NOT_SUPPORTED:** Dual-head router presteert gelijk of slechter dan een deterministische pre-check + single confidence score, of faalt om de 80% reductie in onnodige escalaties te halen.
- **INCONCLUSIVE:** Data-ruis of overlappingen maken de routeverschillen statistisch niet-onderscheidend ($p \ge 0.05$).
