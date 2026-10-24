# Onderzoeksplan H10: De nuttigste verduidelijkingsvraag selecteren (EGER)

**Track-ID**: `h10_eger`  
**Datum**: 2026-10-24  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/COMMON.md`  

---

## 1. Onderzoeksvraag en Doel

> **Onderzoeksvraag**: Welke gerichte vraag reduceert resterende taakambiguïteit met de minste gebruikersinspanning, beter dan een vaste veldvolgorde?

In geverifieerde taak- en extractiesystemen zoals ACRE leidt onzekere documentextractie of taakbinding tot meerdere toelaatbare kandidaatconfiguraties ($\mathcal{C} = \{\mathbf{c}_1, \dots, \mathbf{c}_K\}$). Wanneer $|\mathcal{C}| > 1$, moet het systeem disambigueren voordat het side-effects uitvoert. Conventionele systemen kiezen vaak voor:
1. Een **vaste veldvolgorde** (statische formulier- of schemavolgorde);
2. Het **meest onzekere veld** (laagste marginale zekerheid / hoogste marginale entropie), waarbij afhankelijkheden tussen velden worden genegeerd;
3. Of een generatieve LLM die vrije tekstvragen stelt, wat latentie, hallucinaties en vage open vragen introduceert.

In het Gemini-rapport (`research-track1.md`, H10) wordt **EGER** (Expected Graph Entropy Reduction) voorgesteld:
$$q^* = \arg\max_{q \in \mathcal{Q}_{\text{allowed}}} \left[ H(\mathcal{C}_{\hat{\lambda}}) - \sum_{v \in \text{Val}(q)} P(q=v) H(\mathcal{C}_{\hat{\lambda}} \mid q=v) \right]$$
waarbij beweerd wordt dat disambiguatie over de factor-graph van schema-afhankelijkheden (`USES_SCHEMA`, `HAS_ATTRIBUTE`) het aantal gebruikersinteracties met ten minste 25% reduceert zonder vrije tokengeneratie.

Dit onderzoek toetst deze claim empirisch en formeel, evalueert de wiskundige aannames kritisch, en vergelijkt EGER met drie sterke baselines en vier ablaties.

---

## 2. Geverifieerde Aannames, Omgeving & Baseline Code-Integriteit

1. **Referentiedocument `research-track1.md`**:
   - Aanwezig op `research/research-track1.md` met SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`.
   - Rapport-audit: Geverifieerd tegen sectie H10 (regels 42283–42310, 53972–54400, 63811–63850 en 96235).
2. **Baseline code-integriteit**:
   - Gecontroleerd tegen `docs/research-track1/BASELINE.json`. Relevante bestanden (`src/acre/reference_app/edge/review_graph.py`, `src/acre/reference_app/edge/review_pipeline.py`, `src/acre/public_api/engine.py`) hebben 0 afwijkingen van de geregistreerde SHA-256 hashes.
3. **Schrijfeigendom**:
   - Uitsluitend schrijftoegang in `research/track1/h10_eger/` en `.cache/research-track1/h10_eger/`. Geen bewerkingen in gedeelde bestanden of externe worktrees.
4. **Compute-omgeving**:
   - Python 3.14.5 in `.venv`. PyTorch 2.11.0+cu128, NumPy 2.5.4, Scikit-Learn 1.9.1.
   - Lokale CPU-uitvoering voor simulaties en discrete factor-graph optimalisatie. Gedeelde compute-lease via `run_isolated.py` voor benchmarks.

---

## 3. Theoretische Analyse en Kritiek op Gemini's EGER-Formule

Het Gemini-rapport formuleert EGER over $\mathcal{C}_{\hat{\lambda}}$, de conformele voorspelset. Hierop zijn fundamentele methodologische kanttekeningen van toepassing:

1. **Een conformele predictieset is geen posterior-verdeling**:
   - Inductive Conformal Prediction garandeert marginaal dat $\mathbb{P}(Y^* \in \mathcal{C}_{\hat{\lambda}}) \ge 1 - \alpha$.
   - Conformal prediction levert een *verzameling* toelaatbare configuraties, **geen** kansverdeling over de elementen in $\mathcal{C}_{\hat{\lambda}}$.
   - Shannon-entropie $H(\mathcal{C}_{\hat{\lambda}}) = -\sum p_i \log_2 p_i$ vereist een geldige kansverdeling. Het zonder rechtvaardiging aannemen van een uniforme verdeling (Laplace principle of indifference) is een heuristische keuze, geen formeel bewezen posterior.
   - Wanneer gekalibreerde modelkansen beschikbaar zijn (bijv. genormaliseerde softmax of Platt-geschaalde scores), kan een echte verwachte informatiewinst worden berekend. Wij scheiden deze twee gevallen expliciet: EGER-Uniform vs. EGER-Calibrated.

2. **Symbolische Branch Coverage / Generalized Binary Search (GBS) behoeft geen kunstmatige entropie**:
   - In zuiver symbolische beslisbomen is het minimaliseren van de worst-case of verwachte kandidaatgrootte (Nowak, 2011; Dasgupta, 2005) een natuurlijk verdelingsvrij alternatief. Wij implementeren een symbolische *Branch Coverage Selector* als sterke non-probabilistische baseline.

3. **Bevestiging van één veld impliceert geen magische kennis van afhankelijke data**:
   - Als de gebruiker bevestigt dat `leverancier = Acme BV`, legt dit het schema vast (bijv. `BTW-verlegd` schema), maar het levert *niet* automatisch de ontbrekende factuurdatum of bedrag op. ACRE-constraints bewaken toelaatbaarheid; het model mag geen ontbrekende feiten verzinnen.

4. **Kosten en cognitieve last (Value of Information - VoI)**:
   - Niet elke vraag heeft dezelfde gebruikersinspanning. Een ja/nee-keuze of domeinselectie kost minder moeite dan het opzoeken van een IBAN of ordernummer. EGER moet worden vergeleken met een kostenbewuste variant: $\frac{\Delta H(q)}{c(q)}$ conform Howard (1966) en Rao & Daumé III (2018).

---

## 4. Te Vergelijken Methoden & Baselines

We implementeren en vergelijken 6 selectiestrategieën onder exact hetzelfde antwoordbudget en dezelfde oracledynamiek:

1. **Baseline 1: Vaste Veldvolgorde (`FixedOrderSelector`)**:
   - Vraagt ontbrekende of ambigue velden uit in een statische, canonieke volgorde (bijv. velddefinitie- of alfabetische volgorde).
2. **Baseline 2: Meest Onzekere Veld (`MostUncertainSelector`)**:
   - Berekent marginale entropie/onzekerheid per veld individueel, zonder rekening te houden met de factor-graph of downstream schema-afhankelijkheden. Vraagt het veld met de minste marginale zekerheid uit.
3. **Baseline 3: Symbolische Branch/Coverage Heuristiek (`SymbolicCoverageSelector`)**:
   - Verdelingsvrije Generalized Binary Search heuristiek: selecteert het veld $q$ dat de kandidaatruimte in de meest evenwichtige partities verdeelt (minimaal $\max_v |\mathcal{C}_{q=v}|$), maximaliseert worst-case pruning.
4. **Methode 4: EGER met Uniforme Aanname (`EGERUniformSelector`)**:
   - Shannon Mutual Information $I(\mathcal{C}; q)$ berekend over toelaatbare kandidaten onder een uniforme verdeling $P(\mathbf{c}) = 1/|\mathcal{C}|$.
5. **Methode 5: EGER met Gekalibreerde Kansen (`EGERCalibratedSelector`)**:
   - Shannon Mutual Information $I(\mathcal{C}; q)$ gewogen met vooraf gekalibreerde softmax/likelihood gewichten $P(\mathbf{c}) \propto w(\mathbf{c})$.
6. **Methode 6: Kostenbewuste EGER / VoI (`CostAwareEGERSelector`)**:
   - Verwachte informatiewinst per eenheid gebruikersinspanning: $\frac{I(\mathcal{C}; q)}{c(q)}$.

---

## 5. Ablaties

1. **A1: Zonder Graph-Afhankelijkheden (`AblationNoDependencies`)**:
   - Schakelt de relationele afhankelijkheden (`USES_SCHEMA`, hiërarchische veldkoppelingen) uit; behandelt alle velden als orthogonaal.
2. **A2: Zonder Symbolische Constraints (`AblationNoConstraints`)**:
   - Negeert toelaatbaarheidsregels; laat kandidaten met ongeldige attribuutcombinaties in de set staan.
3. **A3: Zonder Gekalibreerde Gewichten (`AblationUncalibrated`)**:
   - Vergelijkt prestaties wanneer kandidaatgewichten willekeurig verstoord of uniform zijn versus exact gekalibreerd.
4. **A4: Zonder Kostenweging (`AblationUnitCost`)**:
   - Stelt alle vraagkosten gelijk ($c(q) = 1.0$), waardoor complexe en eenvoudige vragen gelijk gewaardeerd worden.

---

## 6. Dataset, Scenario's en Splits

We ontwerpen realistische ACRE-extractietaken met hiërarchische afhankelijkheden:
- **Scenario 1: Factuur / Bon / Contract (Document Class Routing)**:
  - Veld `doc_type` bepaalt welk schema van toepassing is. Elk schema activeert 3–5 specifieke velden.
  - Veld `vendor` bepaalt landspecifieke BTW- en betalingsvelden (IBAN vs. Routing transit number vs. VAT reverse charge).
- **Scenario 2: ERP Bestelling / Retoer / Wijziging (Workflow Intent Routing)**:
  - Intentie bepaalt autorisatievelden en benodigde orderreferenties.
- **Scenario 3: Boeking / Jaar / Fiscale Periode (Temporal & Schema Binding)**:
  - Fiscaal jaar bepaalt welke rapportageregels en subcodes toelaatbaar zijn.

### Data Splits
- **Train / Development (60%)**: 300 cases voor tuning van heuristieken en interactieparameters.
- **Calibration (15%)**: 75 cases voor bepalen van abstention thresholds.
- **Test (25%)**: 125 onaangeraakte testcases voor definitieve vergelijking.
- **Adversarial / OOD (Aparte holdout, 50 cases)**:
  - Gevallen met tegenstrijdige of "UNKNOWN" antwoorden van de gebruiker om de ACRE ask/stop garantie te testen.

---

## 7. Evaluatiemetrieken en Falsificatiecriteria

### Primaire Metrieken
1. **Gemiddeld aantal vragen per opgeloste taak**: Aantal interacties tot $|\mathcal{C}| = 1$ en alle verplichte velden geverifieerd zijn.
2. **Totale Cognitieve Kosten**: $\sum_{t=1}^T c(q_t)$ per opgeloste taak.
3. **Foutieve Voortijdige Uitvoering (False Premature Execution Rate)**:
   - Percentage runs waarin de taak werd uitgevoerd terwijl $|\mathcal{C}| > 1$ of een ongeldige configuratie werd gekozen (moet **0,0%** zijn conform ACRE-garanties).
4. **Percentage Irrelevante / Redundante Vragen**:
   - Vragen over velden die buiten het uiteindelijke geldige schema vallen, of waarvan het antwoord al logisch vaststond.
5. **Taakoplossingspercentage (Resolution Rate)**:
   - Percentage taken succesvol opgelost binnen een strikt budget van maximaal 5 vragen.
6. **Robuustheid bij Tegenstrijdig/Onbekend Antwoord**:
   - Percentage correcte onthouding (`ABSTAIN` / `CLARIFY_ESCALATE`) bij OOD/inconsistente inputs.

### Falsificatiecriterium (Gemini H10)
- **Claim**: EGER reduceert het aantal benodigde gebruikersklikken/interacties met $\ge 25\%$ ten opzichte van baselines.
- **Falsificatie**: Indien de reductie ten opzichte van sterke baselines (zoals Symbolic Coverage of Most Uncertain) **minder dan 25%** bedraagt, of indien EGER niet significant beter presteert dan een verdelingsvrije Generalized Binary Search, wordt H10 beschouwd als **NOT_SUPPORTED** of **INCONCLUSIVE**.

---

## 8. Onderzoekshygiëne & Verifieerbare Externe Bronnen

- **Nowak, R. D. (2011)**: *The Geometry of Generalized Binary Search*. IEEE Transactions on Information Theory, 57(12), 7893–7906. arXiv:0910.4397.
- **Dasgupta, S. (2005)**: *Analysis of a greedy algorithm for active learning*. COLT 2005 / NeurIPS.
- **Rao, S. & Daumé III, H. (2018)**: *Learning to Ask Good Questions: Ranking Clarification Questions using Neural Expected Value of Perfect Information*. ACL 2018, 2737–2746.
- **Angelopoulos, A. N., & Bates, S. (2021)**: *A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification*. arXiv:2107.07511.
- **Howard, R. A. (1966)**: *Information Value Theory*. IEEE Transactions on Systems Science and Cybernetics, SSC-2(1), 22–26.
