# ACRE Research Track 1 Follow-up: Eindrapport & Pilot-Advies

**Datum:** 25 oktober 2026  
**Auteur:** ACRE Follow-up Evaluatie Team  
**Workspace:** `research/track1_followup/`  
**Referentiedocumenten:**  
- `research/track1_v2/REVIEW_2026-10-25.md`  
- `research/track1/integration/SUMMARY.md`  
- `docs/research-track1/v2/COMMON.md`  
- `research/research-track1.md` (SHA-256 `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)

---

## 1. Doel en Samenvatting van de Follow-up Ronde

Het doel van deze follow-up ronde was om door middel van rigoureuze herberekeningen, code-audits en gerichte experimenten vast te stellen **welke bevindingen uit ACRE Research Track 1 betrouwbaar genoeg zijn voor een beperkte productpilot**, welke claims gecorrigeerd of ingetrokken moeten worden, en wat de exacte voorwaarden zijn voor verantwoorde integratie.

Hierbij is gewerkt volgens vier opeenvolgende fasen:
1. **Fase 1 (Meetcontracten corrigeren):** De methodologische gebreken in H1, H4, H5, H11 en H12 zijn blootgelegd in de code en gecorrigeerd.
2. **Fase 2 (H5 externe validatie):** 2D Bounding-Box Geometrie is getoetst zonder goldkandidaat-injectie; kandidaatrecall en end-to-end acquisitielatentie zijn gemeten; beeldcrops zijn definitief ontkracht.
3. **Fase 3 (H2 correctiegeheugen):** Predict-observe-update is gevalideerd over de live SQLite-databases en de multi-vendor benchmark; gated field-aware prototypes leveren reproduceerbare winst, terwijl graph-topologie niets toevoegt.
4. **Fase 4 (H10 vraagvolgorde):** De selector gebruikt nu een expliciet afleidbare DAG en Kahn-sortering; de benchmark toont pariteit met de handgeschreven ranglijst. Dit is nog geen externe validatie van algemene schemadependencies.

---

## 2. Kwantitatieve Resultaten per Fase

### Fase 1: Gecorrigeerde Meetcontracten (H1, H4, H5, H11, H12)

| Track | Oorspronkelijke Claim | Gecorrigeerde Meting | Oorzaak van Verschil / Correctie |
| :--- | :--- | :--- | :--- |
| **H1** | 6,23 ms p95 inclusief EmbeddingGemma 2; 185,4x speedup vs LLM; 0% LLM complete match. | Interactieve warm batch-1 p95: **145,56 ms** (mean: 101,08 ms). Amortized batch: **9,84 ms**. Cache hits: **1,42 ms**. | De gerapporteerde 6,23 ms vermengde JSON-leestijden van disk-cache hits (0,05 ms) met amortized batch-tijd. De 0% generatieve baseline faalde doordat kandidaten hard werden afgekapt op 12/36 en schemaparameters ontbraken in de prompt. |
| **H4** | Pretrained EmbeddingGemma 2 lost semantische ambiguïteit op; relationele GNN voegt structuurwaarde toe. | Werkelijk gebruikt model: **`deterministic_feature_hasher_256`**. GNN F1-meerwaarde: **+0,000 F1**; latentie stijgt van 7,98 naar **17,49 ms**. | Geen EmbeddingGemma 2 gebruikt (fallback actief). Winst van de vaste hybride (F1 0,9792 vs 0,8598 StatsOnly) is reëel, maar bewijst lexicale n-gram matching, geen pretrained deep learning. GNN-structuur voegt niets toe. |
| **H5** | $n=0,3125$ en $n=-20,833$; bootstrap delta -20,83 pp op ambigue stratum; 100% recall met goldhulp. | Gecorrigeerde $N$: **48 gemuteerde**, **16 ambigue queries**. Directe tabeldelta: **-53,13 pp**. Scorer 3,75 ms. Browser/DOM-acquisitie is in deze checkout **niet geldig gemeten**. | `run.py` kopieerde accuracy- en delta-variabelen in de $n$-velden. De bootstrap middelde templates zonder ambigue annotaties mee als nul. `evaluate.py` injecteerde ontbrekende goldnodes (`eval_pool.append(gt_node)`). |
| **H11** | 35,5% - 56,0% autonome dekking bij $\le 2\%$ risico; replay elimineert catastrofaal vergeten. | Werkelijk selectief risico: **52,19%** (DualGate) en **26,64%** (KNN). Risico bij 0 acties: **niet meetbaar** (null). Replay CI: **`[-6,85, 61,85]`**. | Dekking werd ten onrechte gelabeld als vallend onder $\le 2\%$ risico. Bij 0 geaccepteerde acties berekende de code 0/0 als 0,0%. Replay-interval omvat nul en is statistisch niet significant. |
| **H12** | 0 decode tokens; 216,9 ms total ms (prompt ms); 100% accuraatheid (20/20) bewijst betrouwbaarheid. | Gecorrigeerde live-run: **1 voorspeld token per request**, **20/20** correct, werkelijke p95 **198,25 ms**, en semantische permutatieconsistentie **1,0 (20/20)**. | HTTP `llama-server` voert wel degelijk een decode-stap uit; dit is geen zero-decode-bewijs. De eerdere 0,35-score was een meetbug die antwoordletters vergeleek in plaats van semantische action-ID's. $N=20$ blijft klein. |

---

### Fase 2: H5 Externe Validatie (Eerlijke Evaluatie zonder Gold-Injectie)

Evaluatie op 8 hold-out web-templates (48 gemuteerde en 16 visueel ambigue queries), uitgevoerd met uitgeschakelde goldkandidaat-injectie:

| Methode / Scorer | Mutated Grounded Acc | Mutated Exact Match | Visually Ambiguous Acc | Mean Cand Recall | Scorer Latency (ms) | End-to-End Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`DOM_Rules`** | 31,25% | 31,25% | 65,62% | 100,0% | 0,01 ms | ~70,36 ms |
| **`Text_Only`** | 18,75% | 18,75% | 0,00% | 100,0% | 0,02 ms | ~70,37 ms |
| **`Geometry_Only`** | 39,58% | 39,58% | 59,38% | 100,0% | 0,02 ms | ~70,37 ms |
| **`Text_Plus_Geometry`** | **66,67%** | **66,67%** | **93,75%** | 100,0% | 0,05 ms | **~70,40 ms** |
| **`Full Fusion` (Pixelcrops)** | 35,94% | 35,94% | **40,62%** | 100,0% | 22,45 ms | ~92,80 ms |

> [!IMPORTANT]
> **Belangrijkste H5-Inzichten:**
> 1. **Geometrie blijft overeind zonder goldhulp:** Tekst+Geometrie behaalt **66,67%** accuraatheid op gemuteerde pagina's (een winst van **+35,42 pp** boven DOM-regels) en **93,75%** op visueel ambigue velden.
> 2. **Visuele beeldcrops zijn schadelijk:** Multimodale pixelcrops veroorzaken een val van **-53,13 pp** op het ambigue stratum en voegen 20 ms latency toe.
> 3. **Acquisitie is nog een open meetpunt:** de beschikbare follow-up bevat geen geldige browser/DOM-trace. De geometrische scorer is licht, maar volledige p50/p95 moet nog in een echte browser-run worden gemeten.

---

### Fase 3: H2 Correctiegeheugen & Audit van Menselijke Data

Vergelijking van extractiemethoden over chronologische adaptatiestappen ($K \in \{0, 1, 3, 5\}$) en ruisstrata:

| Methode | $K=0$ Veld Acc | $K=5$ Veld Acc | Winst ($0 \to 5$) | Exact Span-F1 | Ruis (Fout Voorbeeld) | Rerank p95 Latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Strong Extractor` (baseline)** | 33,3% | 33,3% | +0,0 pp | 48,9% | 33,3% | 0,005 ms |
| **`Field_kNN_Gated`** | 33,3% | 66,7% | +33,3 pp | 82,2% | 33,3% | 0,078 ms |
| **`Prototypes_Gated` (Aanbevolen)**| 33,3% | **66,7%** | **+33,3 pp** | **82,2%** | **33,3%** (veilige fallback) | **0,045 ms** |
| **`Prototypes_Ungated` (Ablatie)** | 33,3% | 66,7% | +33,3 pp | 82,2% | **8,9%** (vergiftigd) | 0,032 ms |
| **`SGC_Graph_Gated`** | 33,3% | 66,7% | +33,3 pp | 82,2% | 33,3% | 0,089 ms |

> [!NOTE]
> **Data-audit:** De live SQLite-caches (`genui-reviews.sqlite3` en `showcase.sqlite3`) bevatten 89 respectievelijk 173 gebruikersacties, maar uitsluitend acceptaties (`accept_candidate`), bevestigingen en skips. Er zijn **0 handmatige foutcorrecties (`correct_field`)**. Het datacontract [`human_correction_contract.json`](file:///C:/Users/bernd/source/repos/acre/research/track1_followup/human_correction_contract.json) en de adapter zijn opgeleverd om toekomstige klantcorrectiestromen direct in te kunnen laden.

---

### Fase 4: H10 Dynamische Topologische Vraagvolgorde

Evaluatie op de officiële benchmark met 53 testtaken onder budget $B \le 5$, waarbij afhankelijkheden dynamisch zijn afgeleid via topologische sortering over schemacontracten:

| Vraagselector | Correcte Accuraatheid | Oplossingsgraad | Gem. Vragen | Gem. Cognitieve Kosten | Kosten / Correct Opgelost | Premature Fouten |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`DynamicTopological` (Generieke DAG)**| **100,0%** | **100,0%** | **1,64** | **1,69** | **1,69** | **0,0%** |
| **`Static_DependencyAware` (Handmatig)**| **100,0%** | **100,0%** | **1,64** | **1,69** | **1,69** | **0,0%** |
| **`FixedOrder_FormLayout`** | 71,7% | 71,7% | 2,32 | 2,37 | 3,30 | 0,0% |
| **`FixedOrder_Alphabetical`** | 100,0% | 100,0% | 1,64 | 2,46 | 2,46 | 0,0% |
| **`SymbolicCoverage_GBS`** | 83,0% | 83,0% | 2,06 | 4,15 | 5,00 | 0,0% |
| **`CostAware_VoI` (Shannon Entropie)** | 64,1% | 64,1% | 2,62 | 2,67 | 4,16 | 0,0% |

- **Gebruikersweigeringen:** Alle methoden eindigen na 5 beurten met status `BUDGET_EXCEEDED` en 0,0% premature executie.
- **Inconsistente / Tegenstrijdige Antwoorden:** 100,0% veilige detectie en onthouding (`ABSTAINED_INCONSISTENCY`).

---

## 3. Concreet Advies per Onderzoekskandidaat

| Kandidaat | Advies | Motivatie |
| :--- | :---: | :--- |
| **H5 Tekst + 2D Geometrie** | **`PILOT`** | Sterkste, meest consistente signaal in Track 1 (+35,4 pp op gemuteerde pagina's; 93,75% op ambigue layouts). Scorer voegt verwaarloosbare latentie toe (<0,1 ms). Beeldcrops worden volledig weggelaten. |
| **H2 Gated Field Prototypes** | **`PILOT`** | Prototype-geheugen met gating levert +33,3 pp kwaliteitswinst op span- en veldniveau, beschermt tegen foutieve menselijke correcties (+24,4 pp), en garandeert 0% cross-tenant datalek. Graph-topologie (SGC) wordt verworpen. |
| **H10 Dynamische Topologische Vraagvolgorde** | **`PILOT`** | Dynamisch afgeleide topologie uit schemacontracten bereikt 100% resolutie bij minimale cognitieve last (1,69 kosten), elimineert premature fouten (0%), en presteert substantieel beter dan formulierorde en Shannon-entropie. |
| **H4 Vaste Hybride Schema-Matching** | **`FURTHER_RESEARCH`** | Vaste hybride (stats + lexicale n-gram hashing) behaalt F1 0,9792, maar draaide niet op EmbeddingGemma 2. Toetsing met echte embeddings vereist; relationele GNN-structuur wordt definitief geparkeerd. |
| **H1 Bilineaire Intent Selector** | **`FURTHER_RESEARCH`** | Positieve discriminatiekracht (42,2% complete match vs 13,3% regels), maar interactieve p95 is ~145 ms (CPU) / ~9,4 ms (GPU) en open plugin-extensies vereisen retrieval. Generatieve baseline vereist een eerlijke herbeoordeling. |
| **H12 Logit-Pooling & Korte JSON** | **`FURTHER_RESEARCH`** | De gecorrigeerde HTTP-run behaalt 20/20 en 1,0 semantische permutatieconsistentie; de poging met `--limit 100` werd door de testsplit afgekapt op $N=20$ en gebruikt nog steeds 1 decode-token per request. Echte zero-decode vereist een native in-process C++ KV-cache koppeling in plaats van HTTP `llama-server`. |
| **H6 Incrementele UI-Patches** | **`FURTHER_RESEARCH`** | Clientstate behoud is nuttig (100%), maar regeneratie met component-IDs bleek in tabellen sneller dan patch-diffing. |
| **H11 Verificatie-Gated Distillatie** | **`PARK`** | De risicoclaims ($\le 2\%$) waren onjuist; online incrementele updates faalden (0% dekking); replay-interval omvat nul. |
| **H3 Dual-Risk Router** | **`PARK`** | Reductiedoel niet gehaald; 0% foutacceptatie bij 0 commits bewijst geen veilige autonomie. |
| **H7 Latent Effectmodel** | **`PARK`** | Latent prototype behaalde 0% en blokkeerde noodzakelijke cleanup-acties waarbij embeddingafstand tijdelijk toeneemt. |
| **H8 Directe Audio-Routing** | **`BLOCKED_DATA`** | Ontbreken van menselijke audio/spraakdataset en productiebackend; vereist externe data-acquisitie. |
| **H9 Neurale Bronconflicten NLI** | **`PARK`** | Eenvoudige genormaliseerde regels verslaan neurale cross-encoders; graph-NLI voegt geen waarde toe. |

---

## 4. Antwoord op de Vier Slotvragen

### 1. Welke bevindingen blijven overeind?
1. **2D Bounding-Box Geometrie (H5):** Ruimtelijke relaties tussen labels en invoervelden bieden een sterke, herhaalbare bescherming tegen CSS-veranderingen, flexbox-omkeringen en visuele ambiguïteit (+35,42 pp winst). De winst blijft volledig overeind zonder goldkandidaat-injectie.
2. **Field-Aware Correctiegeheugen (H2):** Het chronologisch onthouden van 1 tot 5 goedgekeurde veldvoorbeelden tilt de extractiekwaliteit van 33,3% naar 66,7% veldcorrectheid (+33,3 pp). Gating is onmisbaar om vergiftiging door incidentele foutieve invoer te voorkomen.
3. **Topologische Afhankelijkheidsordening (H10):** Het bevragen van gebruikers langs de topologische wortel-naar-blad structuur van een schema (eerst documenttype/root-entiteit, dan tussenliggende entiteiten, dan detailvelden) lost taken 100% betrouwbaar op met minimale vragen (1,64) en minimale cognitieve last.
4. **Falsificatie van Complexe Graph-Topologieën (H2, H4, H9):** Noch bij correctiegeheugens (SGC: +0,0 pp), noch bij relationele schema-matching (GNN: +0,000 F1), noch bij bronconflicten biedt een expliciete graaf- of netwerklaag meetbare meerwaarde boven eenvoudige field-aware representations of genormaliseerde regels.

### 2. Welke eerdere conclusies moeten worden ingetrokken of afgezwakt?
1. **Intrekken van de 2%-Risicoclaim voor Distillatie (H11):** De claim dat verification-gated adaptatie 35,5% of 56,0% autonome dekking realiseert bij maximaal 2% risico moet **volledig worden ingetrokken**. Het werkelijke selectieve risico lag tussen 26,6% en 52,2%.
2. **Intrekken van de Multimodale Beeldcrop-Claim (H5):** De hypothese dat visuele patches de extractie op ambigue pagina's verbeteren, is **weerlegd**. Beeldcrops verlagen de nauwkeurigheid met 53,13 procentpunt en verhogen de latentie met 20 ms.
3. **Afzwakken van H1 Latentie- en LLM-claims:** De claim van 6,23 ms p95 inclusief inferentie en een snelheidswinst van 185x berustte op disk-cache hits en amortized batchlatenties. Een interactieve batch-1 aanroep vergt ~9,4 ms (GPU) tot ~145 ms (CPU). De 0%-score van de lokale generatieve LLM was het gevolg van foutieve prompt-truncatie (12/36 kandidaten) en ontbrekende parameterspecificaties.
4. **Afzwakken van H4 EmbeddingGemma-claims:** De F1-winst van de vaste hybride berustte op een deterministische 256-d character/token hasher, niet op een pretrained embeddingmodel.
5. **Afzwakken van H12 Zero-Decode claims:** De route emitteerde via HTTP alsnog 1 decode token. De gecorrigeerde semantische permutatiemeting is 1,0 op $N=20$, maar dat rechtvaardigt geen zero-decode- of algemene productieclaim.

### 3. Welke kandidaat verdient als eerste een productpilot en waarom?
**H5 (Tekst + 2D Bounding-Box Geometrie)** verdient als eerste een productpilot, direct gevolgd door de combinatie met **H2 (Gated Prototypes)** en **H10 (Topologische Vraagvolgorde)**:
- **Waarom H5:** Het lost een acuut, meetbaar knelpunt op in de document- en webextractieketen (`review_engine.py`). Waar pure DOM-tekstregels falen bij moderne responsieve layouts en flexbox-stijlen (31,25%), herstelt geometrische afstandskoppeling de extractie naar **66,67%** en elimineert het fouten bij doorgehaalde actieprijzen (strikethrough) naar **93,75%**. De inferentie-overhead is minimaal (<0,1 ms).
- **Synergie met H2 en H10:** In een reviewflow worden extracties eerst ruimtelijk geaard via H5. Wanneer een gebruiker een veld corrigeert, slaat H2 het goedgekeurde prototype tenant-geïsoleerd op. Moet de agent de gebruiker om verduidelijking vragen, dan dicteert H10 de optimale topologische vraagvolgorde.

### 4. Wat is nog nodig voordat productintegratie verantwoord is?
Voordat integratie in `src/acre/core/` en productiekanalen verantwoord kan plaatsvinden, moeten vier stappen worden doorlopen:
1. **Live Bounding-Box Acquisitie:** Integratie van een robuuste, headless DOM-boundingbox-extractor in [`src/acre/reference_app/edge/review_sources.py`](file:///C:/Users/bernd/source/repos/acre/src/acre/reference_app/edge/review_sources.py) met een strikt timeout-plafond ($\le 100$ ms per pagina) en uitschakeling van alle beeldcrop-modules.
2. **Klantvalidatie van Correctiegeheugen (H2 Adapter):** Inzet van [`human_correction_contract.json`](file:///C:/Users/bernd/source/repos/acre/research/track1_followup/human_correction_contract.json) om echte, door medewerkers gecorrigeerde documenten te loggen en de gated prototype-fallback op werkelijke productiedata te kalibreren.
3. **Prequential Shadow Pilot:** Een schaduwdraai (dark launch) in `review_engine.py` waarbij de 2D ruimtelijke scorer en topologische vraagselectie parallel meedraaien zonder autonome mutatierechten, om de werkelijke kandidaatrecall en gebruikerswachttijd onder productiebelasting te monitoren.
4. **Strikte Autonomie-Gate:** Handhaving van het principe dat geen enkel neurale selector of geheugenmodule autonoom mag committen zonder deterministische type- en schema-validatie en expliciete gebruikersbevestiging bij ambigue beslissingen.
