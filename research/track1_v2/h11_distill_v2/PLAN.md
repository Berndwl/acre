# Experimenteel Onderzoeksplan: H11 v2 — Chronologische Distillatie met Gecontroleerde Gates

**Track ID:** `h11_distill_v2`  
**Datum:** 2026-10-25  
**Protocol:** `docs/research-track1/v2/COMMON.md`  
**Verplichte Referentie:** `research/research-track1.md` (SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)

---

## 1. Primaire Hypothese & Afzonderlijke Deelclaims

### Primaire Hypothese (H11 v2)
*Vergroot geverifieerde lokale adaptatie van eerdere escalatie-uitkomsten de correcte autonome taakdekking boven sterke k-NN retrieval en statische training bij een gelijk selectief risico ($\le 2\%$), gelijk supportbudget en strikt namespacebeleid?*

### Afzonderlijke Causale Deelclaims (Ablaties)
1. **Causale werking van Dual-Gating (C1)**:
   Dual-gating elimineert zowel syntactisch/technisch ongeldige voorstellen als plausibele semantische hallucinaties, wat leidt tot een statistisch significante verlaging van de poisoning rate ten opzichte van `NoGate` en `TechnicalOnly`, terwijl `TechnicalOnly` faalt tegen semantische fouten en `SemanticOnly` faalt tegen technisch onuitvoerbare acties.
2. **Causale werking van Supportselectie (C2)**:
   Actieve onzekerheidsgestuurde selectie (laagste top-1/top-2 softmax-marge) levert bij een identiek supportbudget een grotere toename in correcte autonome dekking op dan uniforme willekeurige selectie.
3. **Causale werking van Experience Replay (C3)**:
   Het mengen van een gebalanceerde replaybuffer van legacy-voorbeelden tijdens online gradient updates voorkomt catastrofaal vergeten (legacyverlies $\le 2.0$ procentpunt), terwijl online finetuning zonder replay leidt tot ernstige degradatie van oude vaardigheden.
4. **Parameteradaptatie versus Tenant-Scoped k-NN (C4)**:
   Een incrementeel aangepaste kleine MLP-head behaalt bij gelijk selectief risico ($\text{FAR} \le 2\%$) een hogere correcte autonome dekking en lagere inferentielatency dan een niet-parametrische tenant-geïsoleerde k-NN exemplar baseline.

---

## 2. Prequential Chronologisch Replay Protocol (Predict-then-Observe-then-Update)

Voor elke stream-gebeurtenis $t = 1, \dots, T$:
1. **Predict ($t$)**:
   - Het model ontvangt query $x_t$ en tenant-ID $\text{tenant}_t$.
   - Het model gebruikt *uitsluitend* parameters en geheugentoestand getraind op $\mathcal{H}_{<t}$.
   - Bereken voorspelling $\hat{y}_t$ en gekalibreerde betrouwbaarheid $c_t$.
   - **Beslisregel**: Als $c_t \ge \tau$ (waarbij $\tau$ is gekalibreerd voor $\text{Risk} \le 2\%$), accepteert het model de actie autonoom ($\text{accept}_t = 1$). Anders escaleert het ($\text{accept}_t = 0$).
2. **Observe ($t_{\text{obs}}$)**:
   - De docent levert een actievoorstel met argumenten.
   - De actieve gate beoordeelt het voorstel:
     - `TechnicalGate`: candidate whitelist, argumentenschema, dry-run executie.
     - `SemanticGate`: onafhankelijke semantische audit / grondwaarheid.
     - `DualGate`: vereist $V_{\text{tech}} = 1 \land Y_{\text{sem}} = 1$.
3. **Update ($t_{\text{upd}}$)**:
   - Als het voorstel wordt geaccepteerd en binnen het actieve supportbudget past, wordt het model incrementeel bijgewerkt voor gebeurtenissen $t+1, \dots, T$.
   - *Strikte scheiding*: Er is geen retrospectieve steekproefselectie uit toekomstige gebeurtenissen.

---

## 3. Foutentaxonomie en Gecontroleerde Stressproeven

Om te garanderen dat de gates niet per toeval identieke supportsets selecteren (zoals in v1 geconstateerd), construeert de datasetgenerator vier expliciet gescheiden klassen van docentgedrag:
1. **Klasse A (Clean)**: $V_{\text{tech}} = 1, Y_{\text{sem}} = 1$.
2. **Klasse B (Plausible Hallucination)**: $V_{\text{tech}} = 1, Y_{\text{sem}} = 0$ (technisch geldige actie, argumenten compleet, maar onjuiste intentie).
3. **Klasse C (Semantically Correct but Technically Unexecutable)**: $V_{\text{tech}} = 0, Y_{\text{sem}} = 1$ (inhoudelijk de juiste intentie, maar ongeldig schema, ontbrekend verplicht argument of falende dry-run). *Hierdoor accepteert SemanticOnly items die DualGate terecht verwerpt!*
4. **Klasse D (Total Failure)**: $V_{\text{tech}} = 0, Y_{\text{sem}} = 0$.

### Stressproef: Semantische Validatorruis
In een aparte stressproef wordt 5% labelruis toegevoegd aan de semantische audit om de gevoeligheid voor menselijke reviewfouten te kwantificeren.

---

## 4. Tenant Namespace Isolatie & Conflicterende Labels

Om te bewijzen of er sprake is van datalekken over tenantgrenzen:
- We introduceren identieke queryteksten (bijv. *"Handle standard dispute request #101"*) die in `tenant_retail` mappen op `order_lookup` maar in `tenant_logistics` mappen op `dispute_evidence`.
- `TenantScopedKNN` gebruikt een harde tenantfilter op opgeslagen vectoren.
- `IncrementalHead` gebruikt een expliciete one-hot tenantconditionering.
- We meten de accuraatheid op deze identieke query's bij beide tenants.

---

## 5. Splits en Groepering

- **Gegroepeerde Sessies**:
  - `legacy_base_sessions` (100 voorbeelden): standaard ACRE-taken (4 klassen).
  - `prequential_stream` (160 opeenvolgende gebeurtenissen): drift, edge cases en nieuwe capability-klassen verdeeld over sessies.
  - `holdout_legacy` (50 voorbeelden): testbehoud van oude taken (catastrofaal vergeten).
  - `holdout_escalated` (50 voorbeelden): test autonoom bereik op nieuwe geëscaleerde domeinen.
  - `holdout_poison_probe` (50 voorbeelden): test of specifieke docenthallucinaties zijn overgenomen.
  - `holdout_tenant_conflict` (40 voorbeelden): test identieke query's met tegengestelde tenant-grondwaarheid.

---

## 6. Gepaarde Seeds en Statistische Verantwoording

- **Seeds**: Vijf vaste trainingsseeds: `[42, 1337, 2026, 777, 9999]`.
- **Statistische Toets**:
  - Primaire metriek: Gepaard verschil in Correcte Autonome Dekking bij $\text{FAR} \le 2\%$.
  - 95% Betrouwbaarheidsinterval via Student's t-verdeling over de 5 gepaarde runs.
  - Selectief risico wordt begrensd met een 95% Wilson-score interval.

---

## 7. Succescriteria & Stop/Go Regels

| Criterium | Drempelwaarde | Betekenis |
|---|---|---|
| **Selectief Risico** | $\text{FAR} \le 2.0\%$ | Foutpercentage op autonoom geaccepteerde taken. |
| **Dekkingswinst** | $\Delta \text{Coverage} \ge +5.0\%$ | Winst t.o.v. beste baseline (k-NN of statisch). |
| **Gepaard 95% CI** | Ondergrens $> 0$ | Statistische significantie van het effect. |
| **Legacy Retentieverlies** | $\Delta \text{Legacy} \le 2.0\%$ | Maximaal toegestaan verlies op legacy-taken. |
| **Poisoning Reductie** | DualGate $<$ TechnicalOnly | Aantoonbare causale bescherming tegen hallucinaties. |

*Stop/Go regel voor verdict*:
- Indien een van de criteria niet wordt gehaald, of indien een synthetische simulator wordt gebruikt bij ontbreken van echte productieteachers: `PARTIAL` / `INCONCLUSIVE`.
