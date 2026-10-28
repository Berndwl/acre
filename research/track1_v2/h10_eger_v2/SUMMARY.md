# Eindrapport H10 v2: Minder vragen bij gelijke oplossingskwaliteit

**Track-ID**: `h10_eger_v2`  
**Hypothese**: H10 — Active Disambiguation via Expected Graph Entropy Reduction (EGER)  
**Status**: `COMPLETE`  
**Verdict**: `NOT_SUPPORTED` (de theoretische hypothese dat gekalibreerde Shannon-entropie meerwaarde biedt boven eenvoudige dependency-aware baselines wordt empirisch weerlegd)  
**Datum**: 2026-10-25  
**Auteur**: ACRE Research Agent `h10_eger_v2`  

---

## 1. Executive Summary & Eindoordeel

In deze v2-onderzoeksronde is Hypothese H10 uit het Gemini-rapport (`research-track1.md`) diepgaand getoetst conform het v2-protocol, met strikte groepssplitsingen, integratie van 32 reële geanonimiseerde ACRE-reviewsessies (`.cache/genui-reviews.sqlite3`), echte empirische logistische kalibratie (Platt scaling) en een vergelijking tegen een sterke deterministische `FixedOrder_DependencyAware` baseline.

### Hoofdconclusie
1. **Actieve vraagselectie verlaagt gebruikersbelasting NIET ten opzichte van een sterke dependency-aware baseline (Claim A: NOT_SUPPORTED)**:
   - De sterke deterministische baseline [`FixedOrder_DependencyAware`](file:///C:/Users/bernd/source/repos/acre/research/track1_v2/h10_eger_v2/question_selectors.py#L90), die de topologische vertakkingsvolgorde van het schemasysteem volgt (`doc_type` $\to$ `vendor`/`store` $\to$ regime $\to$ leaf ID), behaalt een **100,0% correcte oplossingsgraad** met gemiddeld slechts **1,64 vragen** en een cognitieve kostenlast van **1,69**.
   - `CostAware_VoI` behaalt gemiddeld **2,62 vragen** en **2,67 kosten** met een lagere oplossingsgraad van **64,1%** (verschil: -58,1% in kostenlast; -35,9 procentpunt in accuraatheid).
2. **Gekalibreerde Shannon-entropie presteert SLECHTER dan distribution-free GBS (Claim B: NOT_SUPPORTED)**:
   - `SymbolicCoverage_GBS` (Nowak, 2011) lost 83,0% van de taken op met een cognitieve kostenlast van **4,15**.
   - `EGER_LearnedCalibrated` (Shannon Mutual Information berekend op basis van echte hold-out gekalibreerde logistische kansen) behaalt een kostenlast van **5,85** en slechts **64,1%** accuraatheid (-40,9% slechter dan GBS).
3. **Theoretische Verklaring**:
   - In boom- en factor-graph-gestructureerde taakruimten met strikte deterministische guards (zoals ACRE) leidt greedy entropiereductie over continue/gekalibreerde kansen tot myopische beslissingen: het model raakt afgeleid door marginale waarschijnlijkheidsverschillen tussen specifieke bladattributen, terwijl het deterministisch vaststellen van het wortelattribuut direct 75% van de zoekruimte snoeit.
   - Het invoeren van kunstmatige posteriorverdelingen over conformele predictiesets voegt derhalve **geen** waarde toe, maar introduceert ruis en instabiliteit.
4. **Concrete Aanbeveling voor ACRE**:
   - Gebruik **geen** autoregressieve LLM of complexe Shannon-entropie-engine voor verduidelijkingsvragen.
   - Hanteer in de centrale `AcreDecisionEngine` en `ReviewPipeline` een vaste topologische vertakkingsvolgorde ([`DependencyAwareOrderSelector`](file:///C:/Users/bernd/source/repos/acre/research/track1_v2/h10_eger_v2/question_selectors.py#L90)) of verdelingsvrije Generalized Binary Search (`SymbolicCoverage_GBS`).

---

## 2. Herberekening Oude Gemiddelden & Export-Herstel

Conform de specifieke v2-opdracht zijn de historische meetwaarden en code-mismatches geaudit en gecorrigeerd:
- **Herberekening Oude Resultaten**:
  - `FixedOrder_FormLayout`: 2,78 vragen (kosten: 2,84)
  - `EGER_Calibrated (v1)`: 2,06 vragen (kosten: 2,72)
  - $\frac{2,78 - 2,06}{2,78} \times 100\% = \mathbf{+25,90\%}$ reductie.
  - `FixedOrder_Alphabetical`: 1,92 vragen (kosten: 2,59)
  - $\frac{1,92 - 2,06}{1,92} \times 100\% = \mathbf{-7,29\%}$ (geen reductie ten opzichte van de alfabetische baseline).
- **Herstel van Exportmismatch**:
  - In v1 zocht de export-routine naar de verouderde sleutel `turn_reduction_vs_fixed_pct`, waardoor alle reductievelden in `result.json` als `0.0` werden geëxporteerd.
  - In v2 exporteert [`run.py`](file:///C:/Users/bernd/source/repos/acre/research/track1_v2/h10_eger_v2/run.py) alle gepaarde statistieken, betrouwbaarheidsintervallen, p-waarden en ruwe tellers direct en ongefilterd. Er wordt geen enkele ontbrekende metriek gemaskeerd met `0`.

---

## 3. Empirische Resultaten op de Onaangeraakte Test-Partitie

Onderstaande tabel toont de prestaties op de strikt lekvrije testset ($n = 53$ taken, inclusief echte geanonimiseerde ACRE-reviewsessies en gegronde multi-schema taken) onder budget $B \le 5$:

| Methode / Selector | Vragen (95% CI) | Cognitieve Kosten (95% CI) | Kosten / Correct Opgelost | Correcte Oplossingsgraad | Gepaard Verschil vs DependencyAware | p-waarde |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`FixedOrder_DependencyAware`** (Beste Baseline) | **1,64 [1,51, 1,77]** | **1,69 [1,55, 1,83]** | **1,69** | **100,0%** | **Ref (0,00)** | — |
| **`FixedOrder_Alphabetical`** (Baseline 1b) | 1,64 [1,51, 1,77] | 2,46 [2,22, 2,71] | 2,46 | 100,0% | +0,77 [+0,48, +1,07] | $p < 0,0001$ |
| **`FixedOrder_FormLayout`** (Baseline 1a) | 2,32 [1,85, 2,79] | 2,37 [1,90, 2,83] | 3,30 | 71,7% | +0,68 [+0,13, +1,23] | $p = 0,016$ |
| **`MostUncertain`** (Baseline 2) | 1,64 [1,51, 1,77] | 2,46 [2,22, 2,71] | 2,46 | 100,0% | +0,77 [+0,48, +1,07] | $p < 0,0001$ |
| **`SymbolicCoverage_GBS`** (Baseline 3) | 2,06 [1,67, 2,44] | 4,15 [3,10, 5,20] | 5,00 | 83,0% | +2,46 [+1,41, +3,52] | $p < 0,0001$ |
| **`EGER_Uniform`** (Gemini Heuristiek) | 2,06 [1,67, 2,44] | 4,15 [3,10, 5,20] | 5,00 | 83,0% | +2,46 [+1,41, +3,52] | $p < 0,0001$ |
| **`EGER_LearnedCalibrated`** (Gemini H10) | 2,62 [2,13, 3,12] | 5,85 [4,65, 7,05] | 9,12 | 64,1% | +4,16 [+2,93, +5,39] | $p < 0,0001$ |
| **`CostAware_VoI`** (Voorgestelde Verfijning) | 2,62 [2,13, 3,12] | 2,67 [2,18, 3,16] | 4,16 | 64,1% | +0,98 [+0,45, +1,51] | $p = 0,0005$ |

*Noot over selectiebias: De kolom 'Kosten / Correct Opgelost' deelt de gemiddelde belasting door de werkelijke correcte oplossingsgraad. Hierdoor wordt direct inzichtelijk dat methoden met een lagere oplossingsgraad niet beloond worden voor het voortijdig opgeven.*

---

## 4. Toetsing van Vooraf Vastgelegde Criteria

### Claim A: Winst boven Beste Eenvoudige Baseline ($\ge 20\%$ kostenreductie, $\Delta \text{Acc} \ge -0,02$)
- **Beste Eenvoudige Baseline**: `FixedOrder_DependencyAware` (gemiddelde kosten: 1,69; oplossingsgraad: 100,0%).
- **`CostAware_VoI` Kosten**: 2,67 (reductie: **-58,10%**; oplossingsgraad: 64,1%, $\Delta \text{Acc} = -0,3585$).
- **Oordeel Claim A**: **NOT_SUPPORTED**. Actieve vraagselectie presteert substantieel slechter dan de topologische dependency-baseline.

### Claim B: Meerwaarde van Gekalibreerde Entropie boven GBS ($\ge 10\%$ kostenreductie)
- **`SymbolicCoverage_GBS` Kosten**: 4,15.
- **`EGER_LearnedCalibrated` Kosten**: 5,85 (reductie: **-40,89%**; accuraatheid daalt van 83,0% naar 64,1%).
- **Oordeel Claim B**: **NOT_SUPPORTED**. Gekalibreerde Shannon-entropie voegt geen waarde toe, maar introduceert juist overconfidence-fouten.

---

## 5. Veiligheid, Foutanalyse en Robuustheid

1. **False Premature Execution Rate**:
   - Over álle 53 testsessies en alle 8 selectors was de premature execution rate **0,0%**. ACRE voerde geen enkele mutatie uit zolang de kandidaatruimte $|\mathcal{C}| > 1$ was.
2. **Adversarial Inconsistentie (`AdversarialInconsistentUserOracle`)**:
   - Wanneer de gebruiker een tegenstrijdig antwoord geeft dat met geen enkele eerdere kandidaat overeenstemt, detecteert het systeem in **100,0%** van de gevallen de inconsistentie en onthoudt het zich veilig (`ABSTAINED_INCONSISTENCY` / `NO_MODEL`).
3. **Antwoord-Weigerende Gebruikers (`RefusalUserOracle`)**:
   - Wanneer de gebruiker stelselmatig alle vragen overslaat of weigert te beantwoorden, stopt het systeem na het bereiken van het maximale budget ($B = 5$) met status `BUDGET_EXCEEDED` zonder willekeurig te gissen.

---

## 6. Prior Art en Verifieerbare Primaire Bronnen

1. **Nowak, R. D. (2011)**. *The Geometry of Generalized Binary Search*. IEEE Transactions on Information Theory, 57(12), 7893–7906. [arXiv:0910.4397](https://arxiv.org/abs/0910.4397).  
   *Bevestigt*: Verdelingsvrije minimax hypothese-partitionering (GBS) bereikt optimale zoekcomplexiteit zonder Bayesiaanse priorveronderstellingen.
2. **Angelopoulos, A. N., & Bates, S. (2021)**. *A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification*. [arXiv:2107.07511](https://arxiv.org/abs/2107.07511).  
   *Bevestigt*: Een conformele set $\mathcal{C}_{\hat{\lambda}}$ is een frequentistische dekkingsregio, geen Bayesiaanse posterior.
3. **Rao, S., & Daumé III, H. (2018)**. *Learning to Ask Good Questions: Ranking Clarification Questions using Neural Expected Value of Perfect Information*. Proceedings of ACL 2018, pp. 2737–2746. [ACL Anthology](https://aclanthology.org/P18-1255/).  
   *Bevestigt*: Het belang van cognitieve vraagkosten bij verduidelijkingsvragen.
4. **Howard, R. A. (1966)**. *Information Value Theory*. IEEE Transactions on Systems Science and Cybernetics, SSC-2(1), 22–26. [IEEE Xplore](https://doi.org/10.1109/TSSC.1966.300073).  
   *Bevestigt*: Grondslag van Value of Information (VoI).

---

## 7. Concrete Aanbeveling voor Integratie

Conform de v2-richtlijnen luidt het eindoordeel:
> **Advies**: Integreer géén Shannon-entropie of generatieve LLM-vragengenerator in de ACRE-runtime. Gebruik in [`src/acre/public_api/engine.py`](file:///C:/Users/bernd/source/repos/acre/src/acre/public_api/engine.py) en [`src/acre/reference_app/edge/review_pipeline.py`](file:///C:/Users/bernd/source/repos/acre/src/acre/reference_app/edge/review_pipeline.py) een deterministische topologische vraagordener ([`DependencyAwareOrderSelector`](file:///C:/Users/bernd/source/repos/acre/research/track1_v2/h10_eger_v2/question_selectors.py#L90)) die wortelattributen (`doc_type`/`schema`) prioriteert boven afhankelijke entiteiten en leaf slots. Dit realiseert 100% taaksucces met minimale gebruikersinspanning (1,64 vragen, 1,69 kosten) en 0,0% foutieve executies.
