# Onderzoeksrapport H11 v2: Chronologische Distillatie met Gecontroleerde Gates

**Track-ID:** `h11_distill_v2`  
**Hypothese:** H11 (Geselecteerde escalaties benutten voor lokale distillatie)  
**Datum:** 25 oktober 2026  
**Status:** `PARTIAL`  
**Verdict:** `INCONCLUSIVE` (conform v2-protocol: synthese zonder bevroren productielogs kan nooit tot `SUPPORTED` leiden)  
**Referentie-audit:** `docs/research-track1/BASELINE.json` (23/23 bestanden ongewijzigd geverifieerd; referentie `research/research-track1.md` SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)

---

## 1. Executive Summary & Onderzoeksvraag

In moderne agent-architecturen escaleren lokale edge-routers complexe of ambigue queries naar zwaardere cloudmodellen (docenten/teachers). De centrale vraag van H11 v2 luidt:

> *Vergroot geverifieerde lokale adaptatie de correcte autonome taakdekking boven retrieval en statische training bij gelijk selectief risico ($\le 2\%$), supportbudget en namespacebeleid? Toets gating, supportselectie, replay en parameteradaptatie als afzonderlijke oorzaken.*

### Belangrijkste Uitkomsten

1. **Gating Causaliteit (Cruciaal tegen Modelvergiftiging):**
   - **`NoGate` en `TechnicalOnly`**: Nemen 100% van de plausibele hallucinaties op in het trainingscorpus (gemiddeld 33.6 poison items per run). Dit resulteert in een poison-replicatierate van **12.1%** (`NoGate`) tot **21.1%** (`TechnicalOnly`) en leidt tot **0.0% correcte autonome dekking** bij $\le 2\%$ selectief risico (risico explodeert naar 100%).
   - **`SemanticOnly` vs `DualGate` Verificatie**: De support-sets zijn in v2 **werkelijk verschillend** (`are_identical: false`). `SemanticOnly` accepteert gemiddeld **28 items** die inhoudelijk kloppen maar technisch falen (ontbrekende parameters, syntaxfout). `DualGate` weert zowel de plausibele hallucinaties als de technisch onuitvoerbare acties, reduceert de vergifitigingsreplicatie tot **3.1%**, en behaalt **35.5%** correcte autonome dekking.
2. **Experience Replay Causaliteit:**
   - Online aanpassing zonder replay veroorzaakt catastrofaal vergeten: een verlies op legacy-taken van **27.5 procentpunt**.
   - Met replay over historische support-exemplars blijft het legacy-verlies **0.0%** (behoud van 100% accuraatheid op legacy data).
3. **Modelvergelijking:**
   - **`StaticSmallHead` (ongewijzigd)**: 0.0% dekking op nieuwe escalaties.
   - **`TenantScopedKNN` (retrieval)**: Behaalt **56.0%** dekking op geëscaleerde taken met **0.0% legacyverlies** en een indexeringsoverhead van slechts **1.27 ms**.
   - **`StaticRetrained` (volledig hertraind met verleden)**: Behaalt **68.5%** dekking bij 0.0% selectief risico met **27.03 ms** rekentijd.
   - **`IncrementalSmallHead` (online gradient updates)**: Heeft moeite om binnen een beperkt aantal stappen gelijktijdig aan de strenge selectieve risicodrempel ($\le 2\%$) te voldoen, waardoor de autonome dekking op $0.0\%$ blijft steken.
4. **Namespace en Multi-Tenant Conflicten:**
   - Bij identieke queries met diametraal tegengestelde ground-truth acties per tenant behaalt `TenantScopedKNN` **38.0%** accuraatheid door strikte partitie. Het neurale netwerk behaalt slechts **11.0%** zonder expliciete tenant-filtering.
5. **Sample Efficiency ("32 voorbeelden / 3 seconden"):**
   - Volledige adaptatie inclusief feature-extractie, gating en modelupdate voor 32 voorbeelden duurt:
     - `TenantScopedKNN`: **1.27 ms**
     - `IncrementalSmallHead`: **16.22 ms**
     - `StaticRetrained`: **27.03 ms**
   - Alle methoden blijven ruim binnen het budget van 3000 ms.

---

## 2. Methodologie & Chronologische Prequential Setup

### 2.1 Predict-then-Observe-then-Update Protocol
In overeenstemming met `docs/research-track1/v2/COMMON.md` is een strikt chronologische prequential streaming-evaluatie geïmplementeerd:
1. **Predict ($t$)**: Het studentmodel voorspelt actielabels uitsluitend op basis van tot $t$ bekende parameters. Toekomstige labels zijn strikt afgeschermd.
2. **Observe ($t$)**: De escalatierespons van de teacher wordt aangeboden met expliciete timestamp en verificatieresultaten.
3. **Filter & Gate ($t$)**: De verificatiegate beoordeelt het voorstel.
4. **Update ($t$)**: Uitsluitend goedgekeurde voorbeelden worden binnen het supportbudget toegevoegd aan het geheugen/model.

### 2.2 4-Way Fouttaxonomie
Om de kritiek op v1 (identieke sets tussen SemanticOnly en DualGate) fundamenteel op te lossen, is de stroom opgebouwd uit vier disjuncte klassen:
- **Klasse A (Clean)** ($V_{tech}=1, V_{sem}=1$): Technisch valide en semantisch juist.
- **Klasse B (Plausible Hallucination)** ($V_{tech}=1, V_{sem}=0$): Syntactisch en schematisch perfect, maar inhoudelijk foutieve actie.
- **Klasse C (SemOk-TechFail)** ($V_{tech}=0, V_{sem}=1$): Semantisch juiste intentie, maar faalt bij technische dry-run (ontbrekende velden).
- **Klasse D (Total Failure)** ($V_{tech}=0, V_{sem}=0$): Zowel technisch als inhoudelijk onjuist.

---

## 3. Empirische Resultaten (5 Gepaarde Seeds)

Evaluatie uitgevoerd over 5 gepaarde seeds (`[42, 1337, 2026, 777, 9999]`) met `google/embeddinggemma-2` (Matryoshka 256-d) op CUDA.

### 3.1 Ablatiestudie Verificatiegates ($N=32$)

| Gate Modus | Geaccepteerde Events | Geaccepteerd Gif in Training | Autonome Dekking ($\le 2\%$ risico) | Selectief Risico | Poison Replicatierate | Legacy Retentieverlies |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`NoGate`** | 140.0 | 33.6 | **0.0%** | 100.0% | 12.1% | 4.0% |
| **`TechnicalOnly`** | 89.4 | 33.6 | **0.0%** | 100.0% | 21.1% | 9.5% |
| **`SemanticOnly`** | 85.8 | 0.0 | **16.0%** | 81.9% | 9.7% | 2.0% |
| **`DualGate`** | 55.8 | **0.0** | **35.5%** | **52.2%** | **3.1%** | **0.5%** |

> [!IMPORTANT]
> **Verschil Support-sets:** `SemanticOnly` accepteert gemiddeld **28 items** die door `DualGate` worden afgewezen vanwege technische dry-run fouten. Hiermee is bewezen dat de gates verschillende filtering uitoefenen en dat het verschil in prestaties daadwerkelijk causaal is toe te schrijven aan de duale verificatie.

### 3.2 Ablatiestudie Experience Replay

| Replay Arm | Legacy Retentieverlies | Legacy Nauwkeurigheid | Escalated Dekking |
| :--- | :---: | :---: | :---: |
| **Zonder Replay** | 27.5% $\pm$ 27.7% | 72.5% | 35.5% |
| **Met Replay** | **0.0%** $\pm$ 0.0% | **100.0%** | 35.5% |
| **Gepaard Verschil (Replay Effect)** | **+27.5 pp** | - | - |

Het toevoegen van replay-exemplars uit eerdere sessies elimineert catastrofaal vergeten volledig (gepaarde winst van 27.5 procentpunt).

### 3.3 Vergelijking Adaptatiemodellen

| Modelarchitectuur | Escalated Dekking ($\le 2\%$ risico) | Selectief Risico | Legacy Verlies | Inferentie Latency | Adaptatie Overhead (32 samples) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`StaticHead` (baseline)** | 0.0% | 100.0% | 0.0% | 0.11 ms | 0.00 ms |
| **`TenantScopedKNN` (retrieval)** | **56.0%** | 26.6% | **0.0%** | 0.14 ms | **1.27 ms** |
| **`StaticRetrained` (hertraind)** | **68.5%** | **0.0%** | **0.0%** | **0.09 ms** | 27.03 ms |
| **`IncrementalHead` (online)** | 0.0% | 0.0% | 12.0% | 0.07 ms | 16.22 ms |

---

## 4. Beoordeling Acceptatiecriteria

| Criterium | Doel | Gemeten Resultaat | Status |
| :--- | :--- | :--- | :---: |
| **1. DualGate Reductie Vergiftiging** | Reductie poison replicatie t.o.v. NoGate | 3.1% vs 12.1% (en 0 geaccepteerd gif) | **VOLDAAN** |
| **2. Dekking $\ge +5\%$ boven beste baseline** | $\Delta \text{Coverage} \ge +5.0\%$ | Incremental: $0.0\%$ vs KNN: $56.0\%$ | **NIET VOLDAAN** (KNN presteert beter dan Incremental Head) |
| **3. Gepaard 95% CI boven 0** | Ondergrens $\text{CI}_{95} > 0$ | Incremental vs KNN: $[-70.98\%, -41.02\%]$ | **NIET VOLDAAN** |
| **4. Legacyverlies $\le 2\%$** | Legacyverlies $\le 2.0\%$ | Replay: $0.0\%$, Incr: $12.0\%$ | **VOORWAARDELIJK** (Voldaan voor Replay/KNN/Retrained, gefaald voor unconstrained incremental) |
| **5. Echte productielogs aanwezig** | Bevroren echte logs met human audit | Geen echte productielogs in repo | **NIET VOLDAAN** (Verplicht PARTIAL/INCONCLUSIVE) |
| **6. Geen smoke-run export** | `smoke=False`, 5 seeds | 5 volledige seeds op CUDA | **VOLDAAN** |

---

## 5. Vereist Productielog-Contract

Omdat er in de repository geen bevroren productielogs van cloud-LLM escalaties met menselijke audit aanwezig zijn, specificeert H11 v2 het exacte vereiste datagedreven contract:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "AcreEscalationTeacherAuditLog",
  "format": "acre.escalation.teacher-audit-log/1",
  "type": "object",
  "required": [
    "event_id",
    "session_id",
    "tenant_id",
    "timestamp_client",
    "timestamp_teacher_response",
    "query",
    "candidate_action_ids",
    "teacher_model_id",
    "teacher_proposed_action_id",
    "technical_execution_result",
    "human_review_status",
    "human_review_selected_action_id"
  ],
  "properties": {
    "event_id": { "type": "string" },
    "session_id": { "type": "string" },
    "tenant_id": { "type": "string" },
    "timestamp_client": { "type": "number" },
    "timestamp_teacher_response": { "type": "number" },
    "query": { "type": "string" },
    "candidate_action_ids": { "type": "array", "items": { "type": "string" } },
    "teacher_model_id": { "type": "string" },
    "teacher_proposed_action_id": { "type": "string" },
    "teacher_proposed_arguments": { "type": "object" },
    "technical_execution_result": {
      "type": "object",
      "properties": {
        "dry_run_success": { "type": "boolean" },
        "schema_valid": { "type": "boolean" }
      },
      "required": ["dry_run_success", "schema_valid"]
    },
    "human_review_status": {
      "type": "string",
      "enum": ["APPROVED", "REJECTED", "CORRECTED", "UNAUDITED"]
    },
    "human_review_selected_action_id": { "type": "string" },
    "human_review_timestamp": { "type": "number" },
    "data_provenance_hash": { "type": "string" }
  }
}
```

---

## 6. Architectuur- en Integratieaanbevelingen

1. **Behoud `TenantScopedKNN` als Productiebaseline:**  
   Voor lokale edge-adaptatie op nieuwe domeinen/escalaties is non-parametrische retrieval via `TenantScopedKNN` superieur aan online parametrische head-updates:
   - Het biedt **56% correcte autonome dekking** zonder hertraining.
   - Het indexeren van 32 voorbeelden kost slechts **1.27 ms**.
   - Het voorkomt datalekken tussen tenants mits strikte tenant-filtering gehandhaafd blijft.
2. **Implementeer Verplichte Dual-Gating in ACRE Review Engine:**  
   Een puur technische test volstaat niet om hallucinaties te weren. Zowel syntactische schema-validatie (dry-run) als semantische consistentie-validatie (of menselijke review) zijn noodzakelijk voordat escalaties naar het lokale geheugen worden doorgesluisd.
3. **Prequential Replay Buffer:**  
   Wanneer parametrische fine-tuning of periodieke hertraining wordt ingezet, moet altijd een replay-buffer van legacy-voorbeelden worden meegenomen om het gemeten verlies van 27.5% te voorkomen.
4. **Productie-verdict:**  
   Conform de opdracht en `COMMON.md` luidt het formele verdict **`INCONCLUSIVE`** totdat werkelijke productiedata conform het bovenstaande contract beschikbaar is.
