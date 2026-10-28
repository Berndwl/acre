# ACRE Research Track 1 Follow-up: Evidence Matrix

**Documentversie:** 1.0.0  
**Datum:** 25 oktober 2026  
**Status:** Definitieve gecorrigeerde bewijsmatrix  
**Referentiedocumenten:**  
- `research/track1_v2/REVIEW_2026-10-25.md`
- `research/track1/integration/SUMMARY.md`
- `research/research-track1.md` (SHA-256 `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)

---

## 1. Overzicht van Gecorrigeerde Oordelen

| Hypothese / Track | Oorspronkelijk v2 Verdict | Gecorrigeerd Verdict | Advies voor Productpilot | Kernreden voor Wijziging / Bevestiging |
| :--- | :---: | :---: | :---: | :--- |
| **H1 CNS Compiler** | `SUPPORTED` | `INCONCLUSIVE` | **`FURTHER_RESEARCH`** | Bilineaire selector haalt 42,22% complete match, maar de 0% generatieve baseline faalde door kandidaat-truncatie (12/36) en ontbrekende parameters in prompts. Interactieve p95 is ~9,4 ms (niet 6,23 ms batch-gemiddelde). Ongeziene capabilities vereisen cosine retrieval. |
| **H2 Correctiegeheugen** | `INCONCLUSIVE` (Claim A: `SUPPORTED`, Claim B: `NOT_SUPPORTED`) | `SUPPORTED` (Gated Prototypes) / `PARTIAL` (Live Logs) | **`PILOT`** | Gated prototype retrieval verbetert veldcorrectheid van 33,3% naar 66,7% (+33,3 pp) en beschermt tegen foute correcties (+24,4 pp over ungated). SGC Graph topology voegt **0,0 pp** toe en wordt verworpen. Live klantcorrectielogs ontbreken (`correct_field` = 0). |
| **H3 Dual-Risk Routing** | `NOT_SUPPORTED` | `NOT_SUPPORTED` | **`PARK`** | Fallbackreductie (31,2%) haalt de vooraf gestelde 35%-grens niet. Nul false acceptances bij 0 autonome commits is mathematisch niet meetbaar (0/0), geen bewijs voor risicovrije autonomie. |
| **H4 Schema-Matching** | `SUPPORTED` (Fixed Hybrid) / `NOT_SUPPORTED` (Struct) | `SUPPORTED` (Lexical Hybrid) / `NOT_SUPPORTED` (GNN) | **`FURTHER_RESEARCH`** (voor Matcher) / **`PARK`** (voor GNN) | Experiment draaide op `deterministic_feature_hasher_256`, niet op EmbeddingGemma 2. Hybride F1 0,9792 t.o.v. 0,8598 StatsOnly bewijst lexicale n-gramwinst. Relationele GNN voegt **0,000 F1** toe op alle strata en verdubbelt latentie (7,98 naar 17,49 ms). |
| **H5 Webextractie** | `NOT_SUPPORTED` (voor Beeldcrops) / `SUPPORTED` (voor Geometrie) | `SUPPORTED` (Tekst+Geometrie) / `NOT_SUPPORTED` (Pixelcrops) | **`PILOT`** (Tekst+Geometrie) / **`PARK`** (Pixelcrops) | Tekst+Geometrie haalt 66,67% vs 31,25% voor DOM-regels (+35,42 pp) op gemuteerde pagina's, en 93,75% op visueel ambigue velden zonder gold-injectie. Volledige pixelcrops verslechteren nauwkeurigheid dramatisch (-53,13 pp op ambigue stratum). Goldkandidaat-injectie geëlimineerd; n-velden gecorrigeerd (48 en 16 observaties). |
| **H6 Incrementele UI-Patches**| `INCONCLUSIVE` | `INCONCLUSIVE` | **`FURTHER_RESEARCH`** | Deterministische DOM-patches behouden clientstate (100%), maar volledige statebewuste regeneratie behoudt eveneens 100% state en bleek in tabellen sneller dan patch-diffing. |
| **H7 Latent Effectmodel** | `NOT_SUPPORTED` | `NOT_SUPPORTED` | **`PARK`** | Symbolische planner haalt 99% in-domain; latent prototype 0% door het niet kunnen overbruggen van noodzakelijke tussenliggende acties (waarbij embeddingafstand tijdelijk toeneemt). Geen geschikte uitvoeringsguard. |
| **H8 Directe Audio-Routing** | `NOT_SUPPORTED` | `INCONCLUSIVE` | **`BLOCKED_DATA`** | Ontbreken van menselijke spraakdata en productieaudiobackend; microtest toonde gevoeligheid voor targets, maar niet voor echte spraakkarakteristieken. |
| **H9 Bronconflicten NLI** | `INCONCLUSIVE` | `NOT_SUPPORTED` (Neurale NLI) / `SUPPORTED` (Regelbasis) | **`PARK`** | Genormaliseerde regels (macro-F1 67,56%) verslaan neurale cross-encoders (30,45%). Echter, regels overschrijden false-alarmbudgetten; neurale NLI-claim gefalsifieerd. |
| **H10 Vraagvolgorde** | `NOT_SUPPORTED` (tegen Shannon EGER) | `SUPPORTED` (Topologische Ordening) / `NOT_SUPPORTED` (VoI / EGER) | **`PILOT`** | Dynamische topologische ordening afgeleid uit schemacontracten haalt 100% resolutie met 1,64 vragen en 1,69 cognitieve kosten. Verslaat formulierorde (71,7% acc, 2,37 kosten) en CostAware VoI (64,1% acc, 2,67 kosten). 100% veilige abstention bij contradicties. |
| **H11 Distillatie & Risico** | `INCONCLUSIVE` | `NOT_SUPPORTED` | **`PARK`** | Claims over "dekking bij $\le 2\%$ risico" waren onjuist (werkelijk selectief risico 26,6% voor KNN, 52,2% voor DualGate). Bij 0 geaccepteerde acties is risico niet meetbaar (0/0), niet 0%. Replay-effect betrouwbaarheidsinterval omvat nul `[-6,85, 61,85]`. Incrementele head haalt 0% autonome dekking. |
| **H12 Logits / Zero-Decode** | `ACCEPT` | `PARTIAL` | **`FURTHER_RESEARCH`** | Gecorrigeerde live-run: 20/20 (100%), p95 198,25 ms en semantische permutatieconsistentie 1,0 op $N=20$. Server retourneerde 1 decode token; dit is geen zero-decode-bewijs. Een in-process C++ KV-cache koppeling blijft nodig voor de zero-decodeclaim. |

---

## 2. Diepgaande Evidencematrix per Onderdeel

### H1: Capability- en Argumentselectie (CNS Compiler)
- **Claim:** Kleine selector ($q^T W c + b$) over bevroren embeddings verslaat regels en retrieval met $>2\times$ snelheidswinst en non-inferioriteit t.o.v. een lokale generatieve LLM.
- **Geanalyseerd Bewijs:**
  - Bilineaire selector: **42,22%** complete task match op hold-out intents (vs. 13,33% regels en 11,11% cosine retrieval).
  - Gepaard verschil: **+28,89 pp** [95% CI: +17,78%, +39,26%].
  - Interactieve warm batch-1 latency: Mean **101,08 ms**, p95 **145,56 ms** op CPU/GPU warm; batch throughput 101,6 items/sec (~9,8 ms amortized).
  - Cache hits duren slechts **1,42 ms** mean.
  - Ongeziene capabilities: Cosine retrieval behaalt **100,0%**; vaste bilineaire selector haalt 50,0%; vaste MLP-head haalt 0,0%.
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - De gerapporteerde **6,23 ms p95** en **185,4x speedup** was een afgeleide berekening die disk-cache hits (JSON-reads van 0,05 ms) en amortized batch latency vermengde met interactieve requesttijd.
  - De generatieve baseline scoorde **0,0%** complete match omdat:
    1. De prompt-kandidaatlijst hard afgekapt werd op de eerste 12 van 36 capabilities (`[:12]`).
    2. Schemaparameters en slotnamen ontbraken volledig in de prompt.
    3. `max_tokens: 120` leidde tot JSON-truncatie.
    4. Parserfouten vielen standaard terug op `CLARIFY` met lege argumenten `{}`.
- **Gecorrigeerd Oordeel:** `INCONCLUSIVE` (Positief lokaal signaal voor bilineaire scoring op bekende domeinen, maar absolute nauwkeurigheid blijft $<50\%$, LLM-vergelijking was oneerlijk geprompt, en open extensies vereisen cosine retrieval).
- **Aanbeveling:** **`FURTHER_RESEARCH`**.

---

### H2: Correctiegeheugen boven een Sterke Extractor
- **Claim A:** Het opslaan van 1–5 eerdere correcties verbetert extractie op nieuwe documenten met $\ge +5$ pp exact span-F1.
- **Claim B:** Getypeerde semantische graph-topologie (SGC) is noodzakelijk om meerwaarde of ruisrobuustheid te bieden boven eenvoudige kNN/prototype-geheugens.
- **Geanalyseerd Bewijs:**
  - Strong Extractor (baseline): **33,3%** volledige veldcorrectheid, **48,9%** exact span-F1, p95 0,005 ms.
  - Field-Aware Prototypes (gated): **66,7%** veldcorrectheid, **82,2%** exact span-F1 (+33,3 pp winst van $K=0 \to 5$).
  - SGC Graph Memory (gated): **66,7%** veldcorrectheid, **82,2%** exact span-F1 (exact identiek aan prototypes, $+0,0\text{ pp}$ meerwaarde).
  - Ruisrobuustheid bij foute menselijke correctie: Ongated prototypes storten in naar **8,9%** (vergiftigd); gated prototypes handhaven **33,3%** (+24,4 pp veiligheidsmarge).
  - Multi-tenant isolatie: **0** cross-tenant leakage events.
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - In de live databases (`genui-reviews.sqlite3` en `showcase.sqlite3`) zijn 89 respectievelijk 173 commando's gelogd, maar hiervan zijn 0 `correct_field` acties (alleen acceptaties en skips). Echte menselijke foutcorrecties ontbreken in de lokale cache.
  - De geteste 140 documenten waren synthetisch gestratificeerd (5 vendor-templates).
- **Gecorrigeerd Oordeel:** Claim A: `SUPPORTED` (Gated Prototypes leveren reproduceerbare winst). Claim B: `NOT_SUPPORTED` (Graph-topologie voegt niets toe). Externe productieverificatie: `PARTIAL / BLOCKED_DATA`.
- **Aanbeveling:** **`PILOT`** voor Gated Field-Aware Prototypes; SGC Graph **`PARK`**.

---

### H4: Distributie- en Structuurbewuste Schema-Matching
- **Claim:** Het combineren van statistische profielen met bevroren semantische embeddings en relationele graafstructuur (GNN) verbetert multi-tabel schema-discovery substantieel boven sterke statistische baselines.
- **Geanalyseerd Bewijs:**
  - `StatsOnly`: Macro-F1 **0,8598**, ambigue kolommen F1 **0,650**, latentie 6,04 ms.
  - `StatsPlusEmbedding_Fixed` (Hybride): Macro-F1 **0,9792**, ambigue kolommen F1 **0,950** (+11,94 pp winst), latentie 7,98 ms.
  - `GatedMLP_Learned`: Macro-F1 **0,9580**, ambigue kolommen F1 **0,950**, beslismarge $\Delta = 0,246$, latentie 12,90 ms.
  - `StatsPlusEmbeddingPlusStruct_Fixed` (GNN): Macro-F1 **0,9792**, ambigue kolommen F1 **0,950** (+0,000 F1 meerwaarde), latentie **17,49 ms** (2,19x trager).
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - `result.json` en `embeddings.py` tonen aan dat de v2-run draaide op `deterministic_feature_hasher_256`, niet op Google EmbeddingGemma 2. De winst toont het nut van lexicale n-gram matching, maar bewijst geen deep learning language model claim.
  - Foreign key perturbatie (`Struct_Ablated_CorruptedFK`) behaalde exact dezelfde F1 van 0,9792. Relational context draagt 0,0 bij.
- **Gecorrigeerd Oordeel:** Hybride matching: `SUPPORTED` (als lexicale n-gram/statistiek hybride). Structuur GNN: `NOT_SUPPORTED` (geen meerwaarde, dubbele latentie). Pretrained EmbeddingGemma claim: `UNVERIFIED / INCONCLUSIVE`.
- **Aanbeveling:** Hybride matcher: **`FURTHER_RESEARCH`**; Relationele GNN: **`PARK`**.

---

### H5: DOM en Geometrie voor Robuuste Webextractie
- **Claim:** 2D bounding-box geometrie verbetert label-waardekoppeling op gemuteerde pagina's ten opzichte van DOM-regels; visuele beeldcrops voegen verdere kwaliteit toe op visueel ambigue layouts.
- **Geanalyseerd Bewijs:**
  - Eerlijke evaluatie **zonder gold-injectie** op 8 hold-out templates (48 gemuteerde queries):
    - `DOM_Rules`: **31,25%** grounded accuracy, 31,25% EM.
    - `Text_Only`: **18,75%** grounded accuracy, 18,75% EM.
    - `Geometry_Only`: **39,58%** grounded accuracy, 39,58% EM.
    - `Text_Plus_Geometry`: **66,67%** grounded accuracy, 66,67% EM (+35,42 pp winst boven DOM-regels).
  - Visueel ambigue stratum (16 queries over 4 templates):
    - `Text_Plus_Geometry`: **93,75%** grounded accuracy.
    - `DOM_Rules`: **65,62%** grounded accuracy.
    - `Full Fusion` (Beeldcrops): **40,625%** grounded accuracy (**-53,125 pp slechter** dan tekst+geometrie).
  - Latentie-uitsplitsing:
    - Scorer inferentie: ~3,75 ms p50, 6,23 ms p95.
    - Browser/DOM-parsing + bounding-box extractie: **niet geldig gemeten** in de follow-up; het beschikbare artifact bevat al voorbewerkte nodes.
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - In v2 `result.json` stonden `n = 0.3125` en `n = -20.833` geëxporteerd (per ongeluk gekopieerd uit accuracy/delta variabelen). Gecorrigeerde $N$: 48 gemuteerde queries, 16 ambigue queries.
  - Discrepantie tussen tabeldelta (-53,13 pp) en bootstrapdelta (-20,83 pp) ontstond doordat de bootstrap templates zonder ambigue annotaties met 0 meerekende.
  - In `evaluate.py` zat goldkandidaat-injectie (`if gt_node not in eval_pool: eval_pool.append(gt_node)`). Bij uitschakeling bleef de accuracy op deze set 66,67% omdat candidate filtering 100% recall had, maar goldhulp hoort niet in een eerlijke evaluator.
  - Externe crawls van live webdomeinen ontbreken (datacontract en adapter opgeleverd).
- **Gecorrigeerd Oordeel:** Tekst+Geometrie: `SUPPORTED` (sterkste signaal van alle tracks). Beeldcrops: `NOT_SUPPORTED` (ernstige degradatie en 20 ms overhead).
- **Aanbeveling:** Tekst+Geometrie: **`PILOT`**; Multimodale Beeldcrops: **`PARK`**.

---

### H10: Vraagvolgorde bij Verduidelijking
- **Claim:** Informatiegestuurde vraagselectie (EGER / CostAware VoI) minimaliseert het aantal verduidelijkingsvragen bij gelijke oplossingskwaliteit ten opzichte van statische volgordes.
- **Geanalyseerd Bewijs:**
  - Officiële benchmark met 53 testtaken onder budget $B \le 5$:
    - `DynamicTopological_DependencyAware` (dynamisch uit schema-DAG): **100,0%** accuraatheid, **1,64** vragen, **1,69** cognitieve kosten (Kosten/Correct = 1,69).
    - `Static_DependencyAware` (handgeschreven ranglijst): **100,0%** accuraatheid, **1,64** vragen, **1,69** cognitieve kosten (exacte pariteit).
    - `FixedOrder_FormLayout`: **71,7%** accuraatheid, **2,32** vragen, **2,37** kosten (Kosten/Correct = 3,30).
    - `SymbolicCoverage_GBS`: **83,0%** accuraatheid, **2,06** vragen, **4,15** kosten (Kosten/Correct = 5,00).
    - `CostAware_VoI`: **64,1%** accuraatheid, **2,62** vragen, **2,67** kosten (Kosten/Correct = 4,16).
  - Gebruikersweigeringen: 0,0% premature executie; dialogue stopt netjes bij budgetlimiet.
  - Inconsistente antwoorden: 100,0% veilige abstention zonder foute mutatie.
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - De follow-up gebruikt nu een expliciete veld-DAG met Kahn-sortering. De benchmark toont pariteit met de statische ranglijst, maar de dependencyconventie moet nog op onafhankelijke schema’s worden gevalideerd.
  - Informatiegestuurde methodes (Shannon entropie / VoI) falen doordat ze myopisch splitsen op attributen met hoge lokale onzekerheid voordat de wortelentiteit is vastgesteld.
- **Gecorrigeerd Oordeel:** Topologische afhankelijkheidsvolgorde: `SUPPORTED`. Shannon EGER / Neurale VoI: `NOT_SUPPORTED`.
- **Aanbeveling:** Dynamische Topologische Ordening: **`PILOT`**; Neurale Shannon EGER: **`PARK`**.

---

### H11: Geverifieerde Distillatie & Selectief Risico
- **Claim:** Verification-gated lokale parameteradaptatie verhoogt correcte autonome taakdekking boven retrieval en statische baselines bij maximaal 2% selectief risico ($\le 2\%$).
- **Geanalyseerd Bewijs:**
  - `DualGate`: Dekking **35,5%**, maar werkelijk selectief risico is **52,19%** (Wilson-bovengrens 65,4%).
  - `TenantScopedKNN`: Dekking **56,0%**, maar werkelijk selectief risico is **26,64%**.
  - `IncrementalSmallHead`: Autonome dekking **0,0%**; geaccepteerde acties = 0.
  - Replay effect op legacy loss: Gemiddeld +27,5 pp, maar 95% betrouwbaarheidsinterval is `[-6,85 pp, +61,85 pp]`.
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - In de v2-rapportage werd dekking gepresenteerd onder de tabelkop "bij $\le 2\%$ risico", terwijl de werkelijke risico's 26% tot 52% bedroegen.
  - Wanneer geaccepteerde acties nul is, berekende de code risico als 0,0% met 0,0% bovengrens; dit is een noemer-nul fout (niet meetbaar).
  - Omdat het replay-betrouwbaarheidsinterval nul omvat, is het elimineren van catastrofaal vergeten niet statistisch significant bewezen.
  - Data bestond uit gesimuleerde teacher-responses, geen echte productielogs.
- **Gecorrigeerd Oordeel:** `NOT_SUPPORTED` (De 2%-risicogarantie is niet gehaald; incrementele online updates falen; veilige autonomie is niet aangetoond).
- **Aanbeveling:** **`PARK`** voor online gradient-distillatie; **`FURTHER_RESEARCH`** voor offline batch-hertraining met replay.

---

### H12: Prefill-logits en Korte Generatie
- **Claim:** Directe logit-uitlezing uit de prefill LM-head maakt betrouwbare zero-decode beleidsbeslissingen mogelijk met $10\times$ snelheidswinst ten opzichte van autoregressieve generatie.
- **Geanalyseerd Bewijs:**
  - Unconstrained logit pooling: Top-1 accuraatheid **100,0%** (20/20) op scenario's, p95 latentie **216,9 ms**.
  - One-token constrained: Top-1 accuraatheid **80,0%** (16/20), p95 latentie **217,0 ms**.
  - Short JSON (7 tokens): Top-1 accuraatheid **100,0%** (20/20), p95 latentie **325,2 ms**.
  - Full CoT (128 tokens): Top-1 accuraatheid **95,0%** (19/20), p95 latentie **3468,7 ms**.
  - Permutatie-invariantie bij volgordewisseling: One-token constrained zakt naar **70,0%**. Logit-pooling is nog **niet gemeten** in een live rerun; 85,0% is verwijderd als schatting.
- **Vastgestelde Beperkingen en Foutmechanismen:**
  - De adapter rapporteerde `decode_tokens = 0` en overschreef `total_ms` met `prompt_ms`, hoewel de `llama-server` via HTTP daadwerkelijk 1 decode-token emitteerde en socket-tijd verbruikte (werkelijke verstreken tijd p95 ~234 ms).
  - $N=20$ is een kleine steekproef: het 95% Wilson-interval voor 20/20 is `[83,9%, 100,0%]`.
  - Conforme drempels werden gekalibreerd op de one-token route en zonder aparte kalibratie hergebruikt voor logits.
  - Korte JSON (slechts 7 tokens) evenaart logit-pooling in nauwkeurigheid (100%) en voorkomt tokenisatie-afsnijfouten.
- **Gecorrigeerd Oordeel:** `PARTIAL` (Snelle keuzeroute werkt via HTTP, maar is geen zero-decode runtime. Korte JSON is robuuster tegen kandidaatvolgorde).
- **Aanbeveling:** **`FURTHER_RESEARCH`**.
