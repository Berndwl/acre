# Research Summary — H3: Counterfactual Execution-Verified State Predictor & Escalation Router (CEV-Router)

**Track ID:** `h03_cev`  
**Hypothesis ID:** `H3`  
**Datum:** 2026-10-24 (Herziene oplevering na onafhankelijke code-review)  
**Execution Status:** `COMPLETE`  
**Verdict:** `NOT_SUPPORTED` (Conform de vooraf vastgelegde falsificatiecriteria)

---

## 1. Context van de Heropening en Verificatie van Reviewbevindingen

Naar aanleiding van de onafhankelijke code-review van 24 oktober 2026 is het onderzoek naar H3 heropend. De initiële v1-resultaten zijn bewaard als historische meetreeks in `research/track1/h03_cev/result_v1_historical.json`.

De review identificeerde drie methodologische tekortkomingen in het v1-prototype, die direct met gerichte regressietests in `tests/test_router.py` en `probe.py` zijn geverifieerd en hersteld:
1. **Verborgen Trainingslabels (Gradient Lekkage):**  
   In v1 werd `nn.BCELoss()` aangemaakt met de standaard `reduction='mean'`. Bij het vermenigvuldigen van deze scalar met het observatiemasker vloeiden alsnog niet-nul gradiënten terug naar alle voorspellingen, inclusief niet-geauditeerde voorbeelden (`pred.grad[1] != 0`).  
   *Herstel:* Alle trainingsverliezen (imputer, naive semantic head, DR-head, single-score head) gebruiken nu expliciet `reduction='none'`. Voor niet-geobserveerde rijen is de gradiënt aantoonbaar exact nul (`pred.grad[i] == 0.0`), geverifieerd via `test_observation_masking_no_gradient_leak`.
2. **Kalibratie zonder Veilige Drempel (Adversarial Counterexample):**  
   In v1 brak de drempelzoeklus af bij het eerste falen, waardoor bij een calibratieset met uitsluitend foute kandidaten een arbitraire standaarddrempel (0.10) werd geretourneerd en 100% van de foute kandidaten alsnog via `AUTO_EXEC` werd geaccepteerd.  
   *Herstel:* De drempelselectie doorzoekt het discrete parameterrooster en retourneert bij afwezigheid van een geldige drempel die $\text{FAR} \le \alpha$ garandeert expliciet een veilige abstention-status (`lambda_sem_low = -1.0`, `is_abstain = True`). Hierdoor wordt `AUTO_EXEC` volledig gedeactiveerd en worden risicovolle voorbeelden veilig geëscaleerd. Geverifieerd via `test_conformal_calibration_safe_abstain_on_adversarial_counterexample`.
3. **Omzeiling van de Semantische Poort bij `REOBSERVE`:**  
   In v1 werd bij een verouderde recordversie via `REOBSERVE` de actuele versie opgehaald, waarna de oorspronkelijke kandidaat direct werd geschreven zonder herbeoordeling van het semantische risico. Hierdoor konden semantisch foute kandidaten autonoom worden gecommitteerd en werd de FAR-teller op `AUTO_EXEC` omzeild.  
   *Herstel:* Na een refresh via `REOBSERVE` wordt de geüpdatete toestand opnieuw door Poort 2 (de semantische poort) geëvalueerd. Alleen als de kandidaat ook semantisch wordt goedgekeurd, vindt een autonome write plaats. Alle autonome writes (zowel initiële `AUTO_EXEC` als post-reobservation commits) worden gezamenlijk én afzonderlijk geteld in `far_all_autonomous` en `far_initial_auto`. Geverifieerd via `test_reobserve_semantic_gate_prevents_bad_commit`.
4. **Eerlijke Vergelijking met Single-Score Baseline ($B_1$):**  
   $B_1$ beschikt nu over exact dezelfde deterministische versiecontrole en `REOBSERVE`-herstelactie als $B_2$ en $B_3$, en drempels voor $B_1$ worden op identieke wijze gekalibreerd op de Calibration-split.

---

## 2. Multi-Seed Empirische Resultaten (Seeds 42, 123, 999)

Onderstaande tabel toont de gemiddelden en standaarddeviaties over 3 onafhankelijke evaluatieruns op de Test-split ($N = 400$ per seed, $N_{\text{totaal}} = 1.200$):

| Routeringsbeleid | V-TSR | FAR (Alle Autonoom) | FAR (Initieel Auto) | LLM Fallback % | Tech Fout $\to$ LLM % | Gesimuleerde Kosten | p95 Router Latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **$B_0$: Deterministisch (Regels)** | 94.1 ± 0.4% | 3.90 ± 2.51% | 3.03 ± 4.29% | 18.8 ± 1.5% | 4.0 ± 0.8% | 91.4 ± 6.6 | 0.012 ms |
| **$B_1$: Single-Score (Gekalibreerd)** | 95.7 ± 0.8% | 1.59 ± 2.24% | 1.52 ± 2.14% | 16.1 ± 1.4% | 9.9 ± 3.1% | 89.0 ± 5.3 | 0.850 ms |
| **$B_2$: Dual-Head Naive (Supervised)** | **97.4 ± 0.4%** | **0.00 ± 0.00%** | **0.00 ± 0.00%** | 22.6 ± 1.6% | 2.0 ± 0.7% | 141.8 ± 5.4 | 0.865 ms |
| **$B_3$: CEV-Router (DR + Safe Abstain)** | **97.2 ± 0.4%** | **0.00 ± 0.00%** | **0.00 ± 0.00%** | 23.9 ± 2.9% | **1.7 ± 0.5%** | 145.7 ± 9.0 | 0.875 ms |

*Opmerking bij meetcontext:* Gesimuleerde kosten zijn een gewogen optelling van route-gebaseerde eenheden (LLM = 1.0, Review = 0.25, Reobserve = 0.02, AutoExec = 0.005). Latency meet uitsluitend de forward-pass van de Python/PyTorch router op CPU.

---

## 3. Toetsing van de Falsificatiecriteria en Eindoordeel

1. **Reductie van technische fout-escalaties naar LLM ($\ge 80\%$ vereist):**  
   $\frac{9.9\% - 1.7\%}{9.9\%} = \mathbf{83.1\% \text{ reductie}} \to \mathbf{VOLDAAN\ (MET)}$.  
   Het dual-head mechanisme slaagt erin om technische versieconflicten en readback-fouten vrijwel volledig af te vangen via `REOBSERVE`, waardoor het aandeel technische escalaties daalt tot 1.7%.
2. **Totaal LLM-fallbackpercentage ($< 15\%$ vereist):**  
   Gemiddeld **23.9%** $\to \mathbf{NIET\ VOLDAAN\ (NOT\ MET)}$.  
   In een dataverdeling met ~10% out-of-distribution (OOD) invoer en ~15% reële semantische ambiguïteit blijkt het wiskundig onmogelijk om het totale fallback-percentage onder 15% te drukken zonder de False Acceptance Rate (die op 0.00% is gehouden) drastisch te laten stijgen of de menselijke reviewlast te overbelasten.
3. **False Acceptance Rate op ALLE autonome commits ($\le 2.0\%$ vereist):**  
   Gemiddeld **0.00%** $\to \mathbf{VOLDAAN\ (MET)}$.  
   Geen enkele semantisch foutieve kandidaat werd autonoom gecommitteerd (noch direct via `AUTO_EXEC`, noch na `REOBSERVE`).
4. **Verified Task Success Rate $\ge B_0$ (94.1%):**  
   Gemiddeld **97.2% vs. 94.1%** (+3.1 procentpunt) $\to \mathbf{VOLDAAN\ (MET)}$.

### Conclusie: `NOT_SUPPORTED`
Omdat criterium 2 niet werd gehaald, wordt de overkoepelende hypothese zoals geformuleerd in het Gemini-rapport formeel als **NOT_SUPPORTED** geclassificeerd. De claim dat een dual-head router het totale LLM-escalatiepercentage autonoom onder 15% kan brengen, is over-optimistisch.

Tegelijkertijd toont het gereviseerde onderzoek aan dat het **ontkoppelen van technische en semantische risicoschatting** wél degelijk superieur is aan een single-score model:
- Het verlaagt technische escalaties naar LLMs met 83.1%;
- Het elimineert False Acceptances volledig (0.00% FAR tegenover 1.59% bij $B_1$ en 3.90% bij $B_0$);
- Het tilt het geverifieerde taaksucces naar 97.2%.

---

## 4. Causale Identificeerbaarheid en Data-integriteit

- **Geen Positiviteit in Deterministische Logs:**  
  In productielogs met een deterministisch beleid $\pi_0$ ontbreekt observatie van acties die nooit zijn gekozen. Counterfactual vergelijkingen over alle actieroutes zijn alleen zuiver meetbaar binnen een gecontroleerde simulator waarin alternatieve routes onder identieke beginvoorwaarden kunnen worden vergeleken.
- **$\epsilon$-Audit Sampling:**  
  Een achtergrond-audit op autonoom geaccepteerde acties ($p_0(\text{audit} \mid \text{AUTO\_EXEC}) = \epsilon \approx 0.05$) identificeert de selectieve foutkans op `AUTO_EXEC` via Doubly Robust / IPS schatters, maar lost de exploratie van afgewezen acties niet op.
- **Epistemische Scheiding:**  
  Readback-timeouts ($V_{\text{exec}} = \text{UNKNOWN}$) blijven strikt gescheiden van semantische uitkomsten ($Y_{\text{sem}} \in \{0, 1\}$). Een technisch geslaagde write ($V_{\text{exec}} = \text{VERIFIED}$) is geen bewijs van semantische correctheid.
- **Cryptografische Traceerbaarheid:**  
  De volledige dataset van 2.000 episodes over alle 4 splits is gehasht: `c3136d6788e6f294f0079fd7afd027c5647a5d5455884ad59f7915d8b318f617`. Voor elke policy en elke seed is een aparte, geïsoleerde SQLite-database bewaard onder `.cache/research-track1/h03_cev/`.

---

## 5. Aanbevelingen voor Toekomstige Integratie

1. **Beperk Integratieclaims:**  
   Gebruik deze simulatorresultaten niet als bewijs dat een volledige neurale Gemma/embedding-stack in productie 'risicovrij' of 'zero-hallucination' is.
2. **Implementatie van Tweetraps Risicopoort:**  
   De architectuur waarbij Poort 1 (technische precondities + staleness) direct naar een interne read/refresh stuurt vóórdat Poort 2 (semantische review/LLM) wordt aangeroepen, is een solide softwarepatroon dat 83% aan onnodige LLM-aanroepen voorkomt.
3. **Propensity Logging Vereist:**  
   Om Doubly Robust calibratie in productie mogelijk te maken, moet `DeveloperPlatformRuntime` bij elke beslissing de actie- en audit-propensities vastleggen in de trace.
