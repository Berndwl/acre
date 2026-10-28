# Reference Audit H10 v2: De nuttigste verduidelijkingsvraag selecteren (EGER)

**Track-ID**: `h10_eger_v2`  
**Datum**: 2026-10-25  
**Referentiedocument**: `research/research-track1.md`  
**Geverifieerde SHA-256**: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Vorige resultaatstatus**: `research/track1/h10_eger/result.json` (COMPLETE / SUPPORTED)  
**Integratie-audit**: `research/track1/integration/SUMMARY.md` & `evidence-matrix.json` (INCONCLUSIVE / PARTIAL)  

---

## 1. Referentiecitaat en Oorspronkelijke Hypothese (H10)

In `research/research-track1.md` wordt H10 op vier plaatsen formeel gespecificeerd:

### A. Tabel 5: Specificatie van Onderzoekshypothesen (regels 42283–42310)
> **Hypothese**: *H10: EGER — Actieve disambiguatie via maximalisatie van verwachte entropiereductie over de factor-graph van voorspelsets.*  
> **Voorgestelde Oplossing**: *Geen extra training; gebruikt gekalibreerde Decision Maker kansen en graph-schema.*  
> **Baselines**: *Uitvragen van het individueel minst zekere veld en LLM-vervolgvragen.*  
> **Falsificatiecriterium**: *Minder dan 25% reductie in het aantal benodigde gebruikersklikken om een volledig geverifieerd record te bereiken.*

### B. Sectie 4.10: Formele Wiskundige Uitwerking (regels 53972–54400)
> *"Wanneer de conformele voorspelset $\mathcal{C}_{\hat{\lambda}}(x)$ in ACRE meerdere kandidaat-configuraties bevat ($|\mathcal{C}_{\hat{\lambda}}(x)| > 1$), berekent EGER zuiver wiskundig over de factor-graph van schema-afhankelijkheden (USES_SCHEMA, HAS_ATTRIBUTE) welk enkelvoudig review-attribuut $q^* \in \mathcal{Q}_{\text{allowed}}$ de hoogste verwachte Shannon-entropiereductie oplevert:*
> $$q^* = \arg\max_{q \in \mathcal{Q}_{\text{allowed}}} \left[ H(\mathcal{C}_{\hat{\lambda}}) - \sum_{v \in \text{Val}(q)} P(q=v) H(\mathcal{C}_{\hat{\lambda}} \mid q=v) \right]$$
> *Doordat het bevestigen van één sleutelveld (zoals een leveranciers-ID of tabelkolom) via graph-constraints direct de geldigheid van meerdere afhankelijke velden vastlegt, daalt het aantal benodigde gebruikersinteracties drastisch zonder dat een enkel generatief token hoeft te worden berekend."*

### C. Sectie 5.2 & 6.2: ACRE Execution Guard en Rollout (regels 63811–63850 en 96235)
> *"Indien $|\mathcal{C}_{\hat{\lambda}}| = 0$ (OOD) of voor enig verplicht slot $\arg\max_v \text{score}(r_j, v) = v_{\emptyset}$ geldt, weigert ACRE stilzwijgend raden (NO_MODEL) en vraagt het via EGER (H10) exact het ontbrekende of ambigue slot uit in de UI. Alleen wanneer $|\mathcal{C}_{\hat{\lambda}}| = 1$ en elk slot eenduidig boven de conformele drempel aan een geverifieerde node is gebonden, voert ACRE de data-AST of capability uit met synchrone idempotency- en readback-verificatie."*

---

## 2. Audit van de Eerste Proef (`research/track1/h10_eger/`)

De integratie-audit (`research/track1/integration/SUMMARY.md` en `evidence-matrix.json`) heeft de v1-proef kritisch beoordeeld en de status terecht bijgesteld naar `INCONCLUSIVE / PARTIAL`. De belangrijkste auditbevindingen zijn:

1. **Herberekening van de Gemiddelden en Baseline-Keuze**:
   - In v1 behaalde `EGER_Calibrated` 2,06 vragen tegenover 2,78 vragen voor `FixedOrder_FormLayout`. De gerapporteerde reductie van **25,90%** gold uitsluitend ten opzichte van deze zwakke formulierindeling.
   - Tegenover de alfabetische baseline (`FixedOrder_Alphabetical`), die toevallig 1,92 vragen behaalde doordat het veld `doc_type` alfabetisch vooraan stond, behaalde EGER juist **-7,29%** (geen winst).
   - Tegenover de sterke verdelingsvrije Generalized Binary Search (`SymbolicCoverage_GBS`) behaalde EGER exact **0,00 verschil** (2,06 vs 2,06 vragen). De claim dat Shannon-entropie noodzakelijk is boven zuiver symbolische partitionering was daarmee empirisch ongegrond.
2. **Exportmismatch in `run.py`**:
   - In v1 hernoemde de code de interne metric `turn_reduction_vs_fixed_pct` naar `turn_reduction_vs_fixed_form_pct`, maar zocht bij de export naar `m.get('turn_reduction_vs_fixed_pct', 0.0)`. Hierdoor kregen alle geëxporteerde reductie-velden in `result.json` de waarde `0.0`. Dit maskeerde ontbrekende of hernoemde sleutels.
3. **Kandidaatgewichten en Conformeel-Posterior Drogreden**:
   - In v1 werden vaste getallen (`0.35`, `0.25`, etc.) handmatig in de dataclass ingevoerd en vervolgens "calibrated" genoemd. Dit waren handgekozen simulatieparameters, geen empirisch geleerde of gekalibreerde kansen.
   - Zoals Angelopoulos & Bates (2021) benadrukken: een conformele predictieset $\mathcal{C}_{\hat{\lambda}}$ is een frequentistische dekkingsregio, **geen Bayesiaanse posterior**.
4. **Gebrek aan Echte Gebruikers- of Sessiedata**:
   - De v1-evaluatie draaide uitsluitend op een synthetische simulator. Zonder geanonimiseerde lokale reviewsessies met onafhankelijke definitieve bindings blijft elke generalisatieclaim over "menselijke belasting" methodologisch `INCONCLUSIVE`.

---

## 3. Corrigerende Maatregelen voor v2

Conform `h10-active-clarification.md` worden de volgende structurele correcties doorgevoerd:

1. **Reële Reviewdata & Onafhankelijke Bindings**:
   - Extractie en analyse van de 32 geanonimiseerde reviewsessies en 28 voltooide reviewcommando's uit `.cache/genui-reviews.sqlite3` met onafhankelijke definitieve menselijke bindings (`confirmed`/`corrected`).
   - Groepssplitsing op sessieniveau, schemafamilie (`product`, `contact`, multi-schema) en brontemplate, zodat er geen datalekage optreedt.
2. **Echte Empirisch Geleerde Kalibratie vs. Handgekozen Gewichten**:
   - Gewichten worden expliciet onderscheiden:
     - `Uniform` (de zuivere verdelingsvrije aanname over conformele sets);
     - `Empirical_Calibrated` (kansen geschat via logistische regressie / Platt scaling op de hold-out trainingsplit);
     - Handgekozen weights worden niet meer als "calibrated" aangeduid.
3. **Volledige Baselinematrix met Vooraf Vastgelegde Primaire Vergelijking**:
   - Vergelijking tussen 7 methoden:
     1. `FixedOrder_FormLayout` (zwakke baseline)
     2. `FixedOrder_Alphabetical` (ongeconditioneerde naambaseline)
     3. `FixedOrder_DependencyAware` (sterke deterministische volgorde: vraagt eerst root schema/vendor)
     4. `MostUncertain` (myopische marginale entropie)
     5. `SymbolicCoverage_GBS` (verdelingsvrij Generalized Binary Search)
     6. `EGER_LearnedCalibrated` (Shannon EIG met op train geleerde kansen)
     7. `CostAware_VoI` (Expected Value of Information gewogen naar cognitieve vraagkosten)
   - **Primaire vergelijking vooraf**: EGER en VoI worden primair getoetst tegen de **beste eenvoudige baseline** (`FixedOrder_DependencyAware` of `SymbolicCoverage_GBS`), **niet** achteraf tegen de zwakste formulierorde.
4. **Strikte Evaluatie en Exportgaranties**:
   - Alle sessies worden integraal gerapporteerd (inclusief budgetoverschrijding, onopgeloste taken en onthoudingen).
   - Geen masking van ontbrekende waarden met `0.0`.
   - Geautomatiseerde integriteitstests die ruwe tellers, baselineverschillen en de aanbevelingstekst sluitend verifiëren.
