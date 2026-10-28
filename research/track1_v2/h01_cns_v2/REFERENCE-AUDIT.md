# Reference Audit H1 v2: Capability- en Argumentselectie (CNS Compiler)

**Track-ID**: `h01_cns_v2`  
**Datum**: 2026-10-25  
**Referentiedocument**: `research/research-track1.md`  
**Geverifieerde SHA-256**: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Vorige resultaatstatus**: `research/track1/h01_cns/result.json` (PARTIAL / INCONCLUSIVE)  

---

## 1. Referentiecitaat en Oorspronkelijke Hypothese (H1)

In `research/research-track1.md` (Sectie 1.1 en Sectie 7.3) wordt de centrale stelling als volgt geformuleerd:

> *"Het inzetten van een generatief taalmodel met miljarden parameters voor gestructureerde software-aansturing berust op een fundamentele mismatch in toestandsruimte... In geverifieerde software-uitvoering zoals binnen ACRE is de doeldomeinruimte daarentegen vrijwel altijd eindig, sterk getypeerd en algebraïsch begrensd."*
>
> *"Tool Selection & Intent Routing [is een wiskundige probleemklasse van] Gekalibreerde Ranking & Set Prediction $\mathcal{C}_{\lambda}(x) \subseteq \mathcal{Y}$ over eindige capability-set $\mathcal{Y} = \{c_1, \dots, c_K\} \cup \{\text{NO\_MODEL}\}$. De lijst met geregistreerde capabilities in ACRE staat vast vóór runtime."*
>
> *"Richt de technische ontwikkeling op het trainen van de Bilinear Graph Pointer Head (H1) bovenop bevroren 256d EmbeddingGemma 2 representaties in bfloat16... bewaakt door een formele Inductive Conformal Prediction / Conformal Risk Control poort in de centrale ACRE-beslisengine. Deze route... vereist minder dan 15 MB aan nieuwe modelgewichten, traint in enkele minuten... en draait tijdens productie volledig lokaal op gewone consumenten-CPU's."*

### Beloofde Cijfers en Falsificatiecriteria uit het Rapport
- **Latency**: Volledige beurtlatency $< 40$ ms op RTX GPU en $< 150$ ms op CPU (ten minste 15x sneller dan een generatieve 4B–12B LLM-agentloop).
- **Betrouwbaarheid**: False Acceptance Rate (FAR) $\le 1.0\%$ onder een conformele risicogrens.
- **Kwaliteit**: Geen degradatie in Verified Task Success Rate ten opzichte van zware generatieve routes.

---

## 2. Audit van de Eerste Proef (`research/track1/h01_cns/`)

De integratie-audit (`research/track1/integration/SUMMARY.md` en `evidence-matrix.json`) signaleerde terechte fundamentele tekortkomingen in de v1-proef:

1. **Query-Overlap tussen Train en Test (36/71)**:
   - *Auditbevinding*: "36/71 testqueryteksten staan ook in train; templates niet gegroepeerd."
   - *Verificatie*: De reproductietest bevestigt dat exact 36 van de 71 testvoorbeelden in v1 een identieke querytekst hadden als een voorbeeld in de trainingset. Dit kwam doordat querygeneratie willekeurig sampelde uit een kleine set templates (bijv. missing-slot vragen of categorische waarden) waarna de dataset willekeurig werd gesplitst zonder groepering op intent-template.
2. **Latentiemeting Geïsoleerd van Pipeline**:
   - *Auditbevinding*: "Latentie sluit embeddings uit; slotmatch is geen volledige schema-validatie."
   - *Verificatie*: In v1 werd alleen de inferentietijd van de lichte sklearn-kop geklokt (0.17 ms), terwijl het berekenen van de query-embedding via `EmbeddingGemma 2` (10–25 ms) buiten de meting werd gehouden. Dit gaf een onrealistisch beeld van de daadwerkelijke end-to-end latency.
3. **Beperkte Complete-Match Evaluatie**:
   - In v1 controleerde de evaluator enkel of de capability klopte en of de aangetroffen entity-value gelijk was aan het gold-label, zonder schema-validatie op enums, ongeldige extra parameters of entiteitsherkomst.
4. **Naamgeving "Bilinear"**:
   - De v1-code bevatte een klasse `MLPBilinearSelector`, maar implementeerde een gewone feedforward `MLPClassifier(hidden_layer_sizes=(64, 32))` die classes voorspelde via een vaste softmax, in plaats van een daadwerkelijke bilineaire query-kandidaat tensorinteractie ($q^T W c$).

---

## 3. Corrigerende Maatregelen voor v2

1. **Strikte Groepssplits (0% Overlap)**:
   - Groepering op basis van `(intent_template, tool_family, session_id)`. Alle afgeleide parafrases en entiteitsvarianten van een template blijven strikt binnen één partitie.
   - Gegarandeerd 0 exact en 0 genormaliseerd overlappende queryteksten tussen train, calibration en test.
2. **Echte Query-Kandidaat Bilineaire Selector**:
   - Implementatie van een authentieke bilineaire scorer: $s(q, c) = q^T W e_c + b$, waarin de gewichtsmatrix $W \in \mathbb{R}^{d \times d}$ query-vector $q$ direct projecteert op kandidaat-vector $e_c$.
   - Hierdoor kan de bilineaire selector wél scoren over dynamische en ongeziene kandidaten (in tegenstelling tot vaste classificatiekoppen).
3. **Productie-Context & Echte Complete-Match Evaluator**:
   - Context bevat realistische afleiders (entiteiten van hetzelfde type, eerdere runs, ruis).
   - Evaluator valideert tegen het formele JSON-schema van de capability: vereiste velden, typeconformiteit, enums, geen ongeldige extra velden, correcte beslisstatus (`EXECUTE`, `CLARIFY`, `ESCALATE`).
4. **Lokale Generatieve Baseline als Referentie**:
   - De actieve lokale LLM-server op poort 1237 (`genui-gemma-e4b`) wordt als geautoriseerde generatieve referentie meegenomen onder dezelfde context- en schema-eisen.
5. **Afzonderlijke Latentie-uitsplitsing**:
   - Volledige trace: Embedding-kosten + Selector/Head-kosten + Binder/Guard-kosten = End-to-end p50/p95. Toetsing van de 75 ms brongrens als hard criterium.
