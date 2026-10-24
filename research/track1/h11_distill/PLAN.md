# Onderzoeksplan: H11 — Geselecteerde escalaties benutten voor lokale distillatie (Verification-Gated Distillation)

## 1. Context en status van de referentie
- **Status `research-track1.md`**: Het bestand `research-track1.md` ontbreekt in de repositoryroot (`reference_present: false`). Conform de instructies in `docs/research-track1/COMMON.md` en de H11-prompt wordt de rapportaudit gemarkeerd als ontbrekend; er worden geen claims verzonnen.
- **Hypothese H11**: Levert gecontroleerde distillatie van eerdere escalatie-uitkomsten meer lokale taakdekking zonder foutpropagatie dan voorbeeldretrieval of een statische kleine head?

## 2. Geverifieerde aannames en prior art
1. **Foutpropagatie bij ongevalideerde distillatie (Self-Taught Hallucinations)**:
   - *Bron*: Zelikman et al., "STaR: Bootstrapping Reasoning With Reasoning", NeurIPS 2022 ([https://neurips.cc/](https://neurips.cc/)).
   - *Inzicht*: Bootstrappen op eigen generaties of leraarmodellen faalt wanneer foutieve redeneerpaden en foute labels worden geïncorporeerd. Verificatie tegen een betrouwbare oracle is noodzakelijk om poisoning van de student te voorkomen.
2. **Selectieve classificatie en risico/dekking**:
   - *Bron*: Geifman & El-Yaniv, "SelectiveNet: Deep Neural Networks with an Abstention Option", ICML 2019 ([https://mlr.press/v97/geifman19a.html](https://mlr.press/v97/geifman19a.html)).
   - *Inzicht*: Lokale modellen moeten een expliciete onthoudingsoptie (abstention/escalatie) hebben wanneer onzekerheid hoog is, om de foutmarge op geaccepteerde voorspellingen binnen strikte grenzen te houden.
3. **Catastrofaal vergeten bij continue adaptatie**:
   - *Bron*: Kirkpatrick et al., "Overcoming catastrophic forgetting in neural networks", PNAS 2017 ([https://www.pnas.org/doi/10.1073/pnas.1611835114](https://www.pnas.org/doi/10.1073/pnas.1611835114)).
   - *Inzicht*: Incrementele updates op nieuwe data leiden tot degradatie van eerder beheerste vaardigheden (negatieve backward transfer) tenzij gecontroleerd door replay of behoudende regularisatie.
4. **Exemplar Retrieval vs. Parameter Adaptatie**:
   - *Bron*: Khandelwal et al., "Generalization through Memorization: Nearest Neighbor Language Models", ICLR 2020.
   - *Inzicht*: Retrieval uit een gevalideerd geheugen vermijdt gewichtsvergiftiging en vergeten, maar brengt een latency- en zoekoverhead met zich mee.
5. **ACRE-specifieke runtime**:
   - `decision_maker.py` gebruikt begrensde kandidaatselectie (`BoundedDecisionProvider`) over `DecisionRequest` en `DecisionCandidate`.
   - `ReviewStore` en `ChatStore` leggen menselijke revisies en idempotente acties vast. Een docent-LLM genereert voorstellen, maar readback of syntaxcontrole alleen garandeert geen semantische juistheid.

## 3. Verificatie-architectuur en gates
We modelleren twee expliciet gescheiden verificatiefilters vóór distillatie:
1. **Technical Gate ($G_{tech}$)**:
   - Controleert syntactische integriteit: geldige candidate ID binnen de strikte whitelist, typeveiligheid van argumenten, en idempotentie/dry-run checks.
   - Filtert technische crashes, malformed JSON, en ongeldige acties weg.
2. **Semantic Gate ($G_{sem}$)**:
   - Controleert semantische juistheid (bijvoorbeeld via menselijke review/sign-off in `ReviewStore` of een onafhankelijke betrouwbare verificator).
   - Filtert *plausibele hallucinaties* weg (acties die technisch perfect uitvoerbaar zijn, maar inhoudelijk de verkeerde taak/intentie uitvoeren).
3. **Dual Gate ($G_{dual} = G_{tech} \land G_{sem}$)**:
   - Beide criteria moeten voldaan zijn voordat een escalatie in het distillatiegeheugen komt.

## 4. Te vergelijken benaderingen (gelijke supportbudgetten)
1. **`StaticSmallHead` (No Adaptation)**:
   - Bevroren lineaire/MLP-head getraind op initiële basisdata; escaleert onbekende gevallen, leert niets bij.
2. **`ExemplarRetrieval` (Retrieval Baseline)**:
   - Slaat geaccepteerde escalaties op in een lokaal k-NN / embedding memory (conform SQLite embeddings in `ReviewStore`). Bij inferentie consulteert het model het geheugen.
3. **`StaticRetrained` (Offline Retraining)**:
   - Batch retraining op basisdata plus verzamelde geaccepteerde escalaties.
4. **`IncrementalSmallHead` (Online Distillatie)**:
   - Continue gewichtsupdates van de kleine head via gradient descent op basis van goedgekeurde escalaties.

## 5. Ablaties
- **Gating-ablaties**:
  - `NoGate` (ongefilterde opname van alle docent-uitkomsten inclusief ruis en hallucinaties)
  - `TechnicalOnly` (alleen technische validatie)
  - `SemanticOnly` (alleen semantische validatie)
  - `DualGate` (technische én semantische validatie)
- **Selectiestrategieën**:
  - `RandomSelection`: willekeurige selectie uit goedgekeurde escalaties.
  - `UncertaintySelection`: prioriteit aan escalaties met de hoogste modelonzekerheid (laagste top-1/top-2 marge of hoogste entropie).
- **Tenant- en namespace-scheiding**:
  - `TenantIsolated` vs `CrossTenantContaminated` om datalekken en semantische drift tussen tenants te meten.

## 6. Dataset, taakdomein en chronologische splits
- **Taak**: Bounded Capability Routing (classificatie van gebruiksverzoeken naar concrete ACRE-acties/tools).
- **Representatie**: Echte 256-dimensionale vectoren van `google/embeddinggemma-2` (lokaal aanwezig in HuggingFace cache).
- **Splits**:
  - **Base Dataset ($D_{base}$)**: Initiële distributie van standaardtaken (50 voorbeelden per klasse, 4 klassen = 200 voorbeelden).
  - **Escalation Stream ($D_{stream}$)**: Chronologische reeks van 200 query-episodes met drift, edge cases, nieuwe klassen en ruis:
    - 25% correcte docentrespons;
    - 15% technisch ongeldige docentrespons (foutieve schema's/onbekende ID's);
    - 20% technisch geslaagde maar *semantisch foutieve* docentrespons (hallucinaties);
    - 40% legitieme escalaties over nieuwe tenant-specifieke functionaliteit.
  - **Evaluatiesets (strikt gescheiden)**:
    - $E_{legacy}$ (100 voorbeelden): test op behoud van initiële vaardigheden (catastrofaal vergeten / backward transfer).
    - $E_{escalated}$ (100 voorbeelden): test op taakdekking en nauwkeurigheid van geëscaleerde domeinen.
    - $E_{poisoning}$ (50 voorbeelden): specifieke testgevallen om te meten of docenthallucinaties zijn overgenomen.
    - $E_{cross\_tenant}$ (50 voorbeelden): testgevallen van een andere tenant om kruisbesmetting te verifiëren.

## 7. Vooraf vastgelegde succescriteria en evaluatiemetrieken
1. **Local Task Coverage ($\%$ van queries boven drempelwaarde $\tau$)**:
   - Verwachting: Incrementele distillatie en retrieval verhogen beide de lokale dekking ten opzichte van de statische head.
2. **Local Precision / Accuracy op geaccepteerde queries**:
   - Criterium: Precisie $\ge 85\%$ op geaccepteerde queries.
3. **Error Propagation Rate**:
   - Fractie van giftige/foutieve docentvoorstellen die door het model op $E_{poisoning}$ worden gereproduceerd.
   - Doel: Dual-gating reduceert error propagation tot $0.0\%$, terwijl Technical-only gating faalt tegen semantische hallucinaties.
4. **Catastrophic Forgetting / Backward Transfer**:
   - Retentie op $E_{legacy}$: $\text{Acc}_{post} - \text{Acc}_{pre} \ge -5\%$ (geen ernstige degradatie van oude taken).
5. **Sample Efficiency & Latency ("32 voorbeelden en 3 seconden" claim)**:
   - Meting van leercorves bij $N \in \{4, 8, 16, 32, 64\}$ voorbeelden.
   - Meting van gemiddelde inferentielatency (ms) en adaptatietijd per update onder compute-lock.
