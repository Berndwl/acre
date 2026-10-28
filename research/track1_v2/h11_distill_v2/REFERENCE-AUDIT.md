# Reference Audit — H11: Geselecteerde escalaties benutten voor lokale distillatie (Verification-Gated Distillation v2)

**Track ID:** `h11_distill_v2`  
**Datum:** 2026-10-25  
**Referentiedocument:** `research/research-track1.md`  
**Actuele SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Eerdere Track Resultaten:** `research/track1/h11_distill/`  
**Integratie Audit:** `research/track1/integration/SUMMARY.md` en `evidence-matrix.json`

---

## 1. Doel en Referentiecontext

Dit document auditeert de claims rond **Hypothese H11 (Verification-Gated Distillation)** in het door de gebruiker aangeleverde rapport `research/research-track1.md` en analyseert de tekortkomingen en bevindingen uit de eerdere H1–H12 integratie-audit.

---

## 2. Tekstuele Citaten en Analyse uit het Referentierapport

### 2.1 Epistemische Scheiding tussen Executie en Betekenis (Sectie 1.3 & 7.3)
> *"Wanneer een ACRE-run een SQLite-write uitvoert en de bijbehorende verificatiecapability via een aparte readback bevestigt dat rij $r$ met versie $v+1$ exact de geschreven waarde bevat, bewijst dit uitsluitend contractuele uitvoeringsintegriteit ($V_{\text{exec}} = 1$). Het bewijst op geen enkele wijze dat de geschreven waarde ook de inhoudelijk juiste waarde uit het brondocument was ($Y_{\text{sem}} = 1$)..."*
> *"Ten vierde: gebruik een geslaagde SQLite readback-verificatie nooit als direct positief trainingslabel voor semantische extractie- of bindingskwaliteit, maar houd technische uitvoeringsverificatie ($V_{\text{exec}}$) en inhoudelijke juistheid ($Y_{\text{sem}}$) in alle leerdoelen strikt gescheiden."*

**Audit-oordeel:**
Deze scheiding is theoretisch fundamenteel. Als een docent-LLM voor een query *"Download factuur 999"* een actie `order_lookup(order_id="999")` voorstelt, is deze actie technisch perfect uitvoerbaar (geldige identifier, argumenten aanwezig, idempotente dry-run slaagt: $V_{\text{exec}}=1$), maar semantisch volkomen fout ($Y_{\text{sem}}=0$). Een puur technische gate faalt hier onvermijdelijk.

### 2.2 Valkuilen van Finetuning en Catastrofaal Vergeten (Sectie 7.3)
> *"Vermijd vier kostbare dwaalsporen. Ten eerste: start geen volledige finetuning of eigen pretraining van de 740M EmbeddingGemma 2 backbone voordat de route met bevroren 256d-vectoren en bilineaire graph-heads volledig is uitgeput, aangezien het wijzigen van de encodergewichten de gedeelde namespace-cache ongeldig maakt en tot catastrophic forgetting op de 140+ ondersteunde talen en modaliteiten leidt."*

**Audit-oordeel:**
Het referentierapport waarschuwt terecht tegen het finetunen van de encoderbackbone. Voor adaptatie van een kleine downstream head (bijvoorbeeld een lineaire laag of MLP bovenop bevroren 256d EmbeddingGemma-vectoren) geldt eveneens een vergetingsrisico: wanneer een model continu online leert van nieuwe escalaties, overschrijft het de beslisgrenzen van eerder beheerste taken tenzij een experience replay buffer of conservatieve regularisatie actief is.

---

## 3. Evaluatie van de v1 Integratie-Audit (`evidence-matrix.json` & `SUMMARY.md`)

De integratie-audit van v1 legde acht specifieke methodologische gebreken bloot:
1. **Identieke Support Sets**: In v1 accepteerden `SemanticOnly` en `DualGate` exact dezelfde 63 items. Omdat er geen semantisch correcte maar technisch invalide acties waren opgenomen, kon geen enkel verschil causale winst van de dual-gate aantonen.
2. **Hardcoded Positief Verdict**: In v1 schreef `export_result_json` statisch `COMPLETE` en `SUPPORTED`, zelfs bij mock smoke tests.
3. **Ontbreken van Prequential Replay**: In v1 kregen items wel timestamps, maar de supportvoorbeelden werden retrospectief uit de hele stroom gekozen en in één batch getraind (geen echte *predict-then-observe-then-update*).
4. **Ongecontroleerde Randomness**: Trainingsrandomness van Torch/Python was niet vastgezet over herhaalbare gepaarde seeds.
5. **Ongelijke Cache-Condities**: De statische head werd gemeten onder koude embeddings, terwijl latere routes profiteerden van een warme cache, wat latencymetingen vertekende.
6. **Definitie van Taakdekking**: Ruwe overall accuracy werd verward met autonome dekking bij gecontroleerd selectief risico ($\le 2\%$).
7. **Onbewezen Tenant-Kruisbesmetting**: Beweringen over tenantlekken waren niet empirisch onderbouwd met identieke queries met conflicterende tenantlabels.
8. **Inconsistente Poisoning-Claims**: De v1 SUMMARY claimde "0% poisoning", terwijl `result.json` een foutpropagatie van 2.94% bevatte.

---

## 4. Verbeteringen en Eisen voor H11 v2

1. **Vier Gescheiden Foutklassen**:
   - Klasse A: Schoon voorstel ($V_{\text{tech}}=1, Y_{\text{sem}}=1$).
   - Klasse B: Plausibele hallucinatie ($V_{\text{tech}}=1, Y_{\text{sem}}=0$).
   - Klasse C: Semantisch correct maar technisch onuitvoerbaar ($V_{\text{tech}}=0, Y_{\text{sem}}=1$, bijv. ontbrekend verplicht veld of gefaalde dry-run). Dit zorgt ervoor dat `SemanticOnly` en `DualGate` daadwerkelijk verschillende supportsets ontvangen!
   - Klasse D: Volledige fout ($V_{\text{tech}}=0, Y_{\text{sem}}=0$).
2. **Prequential Replay Protocol**:
   - Gebeurtenis per gebeurtenis: $t \in [1, \dots, T]$.
   - $t$: student voorspelt op basis van uitsluitend het verleden $\mathcal{H}_{<t}$.
   - Besluit over autonome uitvoering vs. abstention op basis van selectief risico ($\le 2\%$).
   - Pas daarna arriveert het docentvoorstel en de audit ($t_{\text{obs}}$).
   - Gate filtert voorstel; bij acceptatie updatet het model voor $t+1$.
3. **Causale Ablaties**:
   - Gating: `NoGate` vs `TechnicalOnly` vs `SemanticOnly` vs `DualGate`.
   - Support-selectie: `Random` vs `Uncertainty` (Margin / Entropy) met gelijke seeds en budgetten.
   - Replay: `WithReplay` vs `NoReplay` (meting van catastrofaal vergeten op legacy-taken).
   - Model: `StaticHead` vs `StaticRetrained` vs `TenantScopedKNN` vs `IncrementalHead`.
4. **Tenant Namespace Isolatie**:
   - Identieke queryteksten met tegengestelde ground-truth acties per tenant (Tenant A vs Tenant B).
5. **Exact Vereist Teacher-Log Contract**:
   - Omdat er in de repository geen echte productie-logs van cloud-LLMs met onafhankelijke menselijke audits beschikbaar zijn, is dit experiment een expliciete mechanisme-evaluatie. De status moet programmatisch `PARTIAL` zijn en het verdict `INCONCLUSIVE`.
