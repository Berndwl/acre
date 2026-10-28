# Onderzoeksplan H10 v2: Minder vragen bij gelijke oplossingskwaliteit

**Track-ID**: `h10_eger_v2`  
**Datum**: 2026-10-25  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/v2/COMMON.md`  

---

## 1. Primaire Hypothese en Deelclaims

> **Centrale Onderzoeksvraag**: Verlaagt actieve vraagselectie gebruikersbelasting tegenover sterke dependency-aware vraagbaselines? Voegt gekalibreerde entropie iets toe boven distribution-free GBS of kostenbewuste symbolische selectie?

### Vooraf Vastgelegde Deelclaims & Stop/Go Criteria

1. **Claim A (Winst boven Beste Eenvoudige Baseline)**:
   - *Hypothese*: Actieve vraagselectie (`CostAware_VoI` of `EGER_LearnedCalibrated`) behaalt **minimaal 20,0% minder vooraf gewogen vraagbelasting** ($\sum c(q)$) dan de **beste eenvoudige baseline** (`FixedOrder_DependencyAware` of `FixedOrder_Alphabetical`), bij een niet-inferieure correcte oplossingsgraad (verschil in taaksucces $\le 2,0$ procentpunt), met gepaarde 95%-betrouwbaarheidsintervallen.
   - *Beslisregel*: Indien de reductie ten opzichte van de *beste* baseline $< 20,0\%$ bedraagt, wordt Claim A als **NOT_SUPPORTED** beoordeeld (zelfs als de winst t.o.v. de zwakke formulierorde $> 25\%$ is).
2. **Claim B (Meerwaarde van Gekalibreerde Entropie boven GBS)**:
   - *Hypothese*: Shannon Expected Graph Entropy Reduction met op hold-out data geleerde kansen (`EGER_LearnedCalibrated`) behaalt **minimaal 10,0% minder vraagbelasting** dan verdelingsvrije Generalized Binary Search (`SymbolicCoverage_GBS`), zonder verlies in correcte oplossingsgraad.
   - *Beslisregel*: Indien het verschil tussen gekalibreerde entropie en distribution-free GBS $< 10,0\%$ is, vervalt de theoretische noodzaak om kansverdelingen over conformele sets te modelleren. In dat geval adviseert het rapport expliciet om GBS of vaste dependency-aware ordening te hanteren.
3. **Claim C (Empirische Productgaranties vs. Simulatie)**:
   - Zonder representatieve menselijke A/B-sessies blijft elke generalisatieclaim over "menselijke belasting" methodologisch **INCONCLUSIVE**, zelfs wanneer statistisch significante winst in de simulator wordt aangetoond.

---

## 2. Geverifieerde Omgeving & Baseline Code-Integriteit

- **Referentiedocument**: `research/research-track1.md` (SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`).
- **Baseline-hashes**: Alle 23 bronbestanden in `docs/research-track1/BASELINE.json` geverifieerd (0 afwijkingen).
- **Python-omgeving**: Python 3.14.5 in `.venv`. PyTorch 2.11.0+cu128, NumPy 2.5.4, Scikit-Learn 1.9.1.
- **Compute-isolatie**: Launcher `docs/research-track1/v2/run_isolated.py` met track-ID `h10_eger_v2`.

---

## 3. Vergelijkingsmatrix en Baselines

Alle 7 methoden opereren onder exact dezelfde harde ACRE-constraints, dezelfde kandidaatsets, dezelfde vraagkosten ($c(q)$) en hetzelfde budget ($B \le 5$ vragen):

1. **`FixedOrder_FormLayout`** (Zwakke Baseline):
   - Vraagt velden in de volgorde waarin ze in conventionele formulieren staan (`[vendor, store_id, jurisdiction, fiscal_year, ...]`).
2. **`FixedOrder_Alphabetical`** (Naambaseline):
   - Vraagt velden in strikt alfabetische volgorde (`[doc_type, fiscal_year, iban, ...]`).
3. **`FixedOrder_DependencyAware`** (Sterke Eenvoudige Baseline):
   - Vooraf berekende topologische volgorde van de schemafactor-graph: vraagt deterministisch eerst het wortelattribuut (`doc_type`), vervolgens het vertakkingsattribuut (`vendor`/`store_id`), en pas daarna bladafhankelijkheden.
4. **`MostUncertain`** (Myopische Marginale Entropie):
   - Berekent marginale onzekerheid per veld individueel; negeert de gezamenlijke factor-graph structuur.
5. **`SymbolicCoverage_GBS`** (Verdelingsvrij Generalized Binary Search, Nowak 2011):
   - Minimax kandidaatpartitionering: kiest de vraag die de maximale resterende kandidaatverzameling minimaliseert ($\min_q \max_v |\mathcal{C}_{q=v}|$). Vereist geen enkele aanname over kansverdelingen.
6. **`EGER_LearnedCalibrated`** (Gemini H10 met Echte Kalibratie):
   - Shannon Mutual Information $I(\mathcal{C}; q)$ waarbij kandidaatwaarschijnlijkheden $P(\mathbf{c})$ zijn gekalibreerd via een op hold-out trainingsdata getraind logistisch regressiemodel (Platt scaling op extractiekenmerken).
7. **`CostAware_VoI`** (Voorgestelde Verfijning, Howard 1966; Rao & Daumé III 2018):
   - Expected Value of Information gewogen naar cognitieve vraagkosten: $\frac{I(\mathcal{C}; q)}{c(q)}$.

---

## 4. Bron van Kandidaatgewichten (Geen Handgekozen "Calibrated")

Conform de v2-opdracht wordt de herkomst van elk gewicht expliciet gedefinieerd:
- **`Uniform`**: $P(\mathbf{c}) = 1/|\mathcal{C}|$. Dit representeert de standaard conformele set $\mathcal{C}_{\hat{\lambda}}$ zonder posterior-aannames.
- **`Learned_Calibrated`**: $P(\mathbf{c}) = \frac{\exp(\beta^T \mathbf{f}(\mathbf{c}))}{\sum_{\mathbf{c}'} \exp(\beta^T \mathbf{f}(\mathbf{c}'))}$, waarbij de gewichten $\beta$ zijn gefit op de hold-out `train`-partitie via logistische regressie over extractiekenmerken (span-overlap, modelzekerheid, tokengelijkheid).
- Er worden geen handgekozen getallen meer gebruikt onder de noemer "calibrated".

---

## 5. Data, Splitsing en Lekvrijheid

### A. Echte Geanonimiseerde Lokale Reviewsessies
- Bron: `.cache/genui-reviews.sqlite3` (32 reviews, 28 acties met definitieve bindings).
- Echte menselijke interacties (`accept_candidate`, `skip_field`, `correct_field`) met multi-kandidaat extracties.

### B. Synthetische Multi-Schema Benchmark (240 taken)
- 3 realistische ACRE-domeinen:
  1. *Document Ingestion*: Facturen, Kassabonnen, Contracten, Fiscale formulieren.
  2. *ERP Order & Fulfillment*: Bestellingen, Retouren, Prijsaanpassingen.
  3. *Fiscal Period Reporting*: Rapportageraamwerken en periodeafhankelijke declaraties.
- **Groepssplitsing**:
  - Taken worden gegroepeerd op `(schema_family, template_id, session_id)`.
  - Splits: `train` (50%), `dev` (15%), `calibration` (10%), `test` (25%).
  - Aparte `adversarial_ood` holdout (50 taken).
  - Gegarandeerd 0% overlap tussen train- en testtemplates.

### C. Geteste Gebruikersoracles
1. **`CooperativeUserOracle`**: Beantwoordt conform de ware toestand.
2. **`NoisyUserOracle`**: 15% kans op "UNKNOWN/SKIP", 5% ruis.
3. **`AdversarialInconsistentUserOracle`**: Levert halverwege een tegenstrijdig antwoord om ACRE's inconsistentiedetectie te testen.
4. **`RefusalUserOracle`**: Weigert vragen te beantwoorden om budgetoverschrijding en veilige onthouding te verifiëren.

---

## 6. Evaluatiemetrieken en Statistische Verantwoording

1. **Primaire Gezamenlijke Analyse**:
   - Correcte Oplossingsgraad (*Accuracy Rate*): Percentage sessies dat binnen budget uniek en correct is opgelost ($|\mathcal{C}| = 1$ en $\mathbf{c} = \mathbf{c}^*$).
   - Vraagbelasting per Taak: Gemiddeld aantal vragen en gemiddelde gewogen cognitieve kosten ($\sum c(q_t)$).
   - Vraagbelasting per *Correct Opgeloste Taak*: Voorkomt selectiebias over uitsluitend geslaagde sessies.
2. **Veiligheid en Invarianten**:
   - *False Premature Execution Rate*: Moet **0,0%** zijn (ACRE mag nooit uitvoeren bij $|\mathcal{C}| > 1$ of ongeldige configuratie).
   - *Abstention Rate*: Percentage correcte onthouding (`ABSTAINED_INCONSISTENCY` / `NO_MODEL`) bij OOD/inconsistentie.
3. **Statistische Toetsing**:
   - Gepaarde t-toetsen en bootstrap 95%-betrouwbaarheidsintervallen over onafhankelijke sessiegroepen.
   - Exacte herberekening van alle geëxporteerde metrics zonder maskering door fallback-nullen.
