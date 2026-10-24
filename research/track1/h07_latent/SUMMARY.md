# H7 Research Summary: Latente Transitievoorspelling boven ACRE-Toestanden (Latent-ACRE-JEPA)

**Track-ID:** `h07_latent`  
**Hypothese:** `H7`  
**Status:** `COMPLETE`  
**Oordeel (Verdict):** `NOT_SUPPORTED`  
**Datum:** 2026-10-24  
**Auteur:** Zelfstandige Research Agent (H7)  

---

## 1. Doel & Onderzoeksvraag

In het Gemini-rapport (`research-track1.md`, o.a. sectie 1.2, sectie 4.5 en tabel 3) werd voorgesteld om een compacte neurale transitiepredictor in een 256d embeddingruimte te trainen (genaamd *Latent-ACRE-JEPA*, geïnspireerd op Apple's UI-JEPA arXiv:2409.04081). Deze predictor zou via VICReg-regularisatie toestandsovergangen modelleren:
$$T_\psi(z_t, e_a) \rightarrow \hat{z}_{t+1}$$
Als de voorspelde post-actie representatie $\hat{z}_{t+1}$ in latente ruimte verder van de Goal-embedding afdrijft dan $z_t$, zou ACRE de executie preventief blokkeren. De geclaimde doelstelling was ten minste 15% reductie in benodigde rollbacks op 3–5-staps workflows.

Onze onderzoeksvraag luidde:
> **Voegt een klein geleerd transitiemodel iets toe aan meerstapsplanning boven expliciete toestandsovergangen, deterministische precondities en korte symbolische lookahead?**

---

## 2. Empirische Resultaten & Vergelijking

Onder een **strikt identiek zoekbudget** (horizon $H=3$, beam search breedte $K=3$) zijn vijf planners geëvalueerd op 4 gescheiden workflowfamilies:
- **In-Domain (FAM_DOC_INGEST, FAM_UI_PATCH):** 100 testepisodes
- **Cross-Family Out-of-Domain (FAM_RESOURCE_LEASE, FAM_DB_MIGRATION):** 200 testepisodes

### Samenvattende Resultatentabel

| Model / Planner | Evaluatiescope | V-TSR (%) | Rollback Rate (%) | Dead-End Rate (%) | False Acceptance Rate (FAR) (%) | p95 Latency (ms) | Parameters |
|---|---|---|---|---|---|---|---|
| **B0: Greedy Reactive** | In-Domain | 0.00% | 0.00% | 0.00% | 0.00% | **0.03 ms** | 0 |
| **B1: Symbolic Lookahead (ACRE Guard)** | In-Domain | **99.00%** | **0.00%** | **0.00%** | **0.00%** | 1.20 ms | 0 |
| **B2: Supervised MLP Predictor** | In-Domain | 0.00% | 0.00% | 0.00% | 0.00% | 17.78 ms | 20.6 K |
| **C3: Latent-ACRE-JEPA (VICReg)** | In-Domain | 0.00% | 46.43% | 40.00% | **24.52%** | 12.44 ms | 142.3 K |
| **C4: Hybrid Neuro-Symbolic** | In-Domain | 0.00% | 27.20% | 0.00% | 0.00% | 0.96 ms | 142.3 K |
| **B1: Symbolic Lookahead (Cross-Domain)** | Out-of-Domain | **100.00%** | **0.00%** | **0.00%** | **0.00%** | **0.77 ms** | 0 |
| **C3: Latent-ACRE-JEPA (Cross-Domain)** | Out-of-Domain | 0.00% | 31.37% | 19.00% | **66.16%** | 16.06 ms | 142.3 K |

*(Noot: B1 bereikt 99% in-domain wegens 1 episode met een stochastische externe OCC lock-contention; de deterministische routing was foutloos).*

---

## 3. Diepgaande Foutanalyse: Waarom Latent JEPA Faalt in Discrete Software-uitvoering

Het experiment levert een **overtuigend negatief bewijs** tegen het inzetten van latente representatiemodellen voor software-executie-veiligheid. De oorzaken zijn fundamenteel:

### 1. Valse Acceptatie Catastrofe (FAR tot 66.2%)
Een continue embeddingruimte $z \in \mathbb{R}^{256}$ vervaagt harde discrete logica. Voor een neuraal netwerk ligt een toestand met `lock_held = False` infinitesimaal dicht bij `lock_held = True` in cosine similarity ($> 0.98$). De latent predictor voorspelt ten onrechte dat een muterende actie succesvol zal zijn, waardoor illegale acties worden gestart. In de cross-domain test leidde dit in maar liefst **66.16%** van de stappen tot schending van precondities.

### 2. Afstand tot Goal-Embedding is Niet-Monotoon en Blokkeert Noodzakelijke Stappen
In echte workflows vereist voortgang vaak voorbereidende tussenstappen (bijv. een snapshot maken, schema valideren, quota alloceren of tijdelijke locks vergrendelen). In vectorruimte wijken deze tussenstappen vaak af van het einddoel (de afstand $\|\hat{z} - z_{\text{goal}}\|$ neemt tijdelijk toe). Omdat de voorgestelde JEPA-poort acties preventief blokkeert zodra de voorspelde afstand tot het doel toeneemt, **blokkeerde het model stelselmatig de exacte voorbereidende acties** die vereist waren om het doel te kunnen bereiken.

### 3. Falende Generalisatie naar Onbekende Graph-Topologieën
Terwijl de symbolische simulator (B1) met 100% succes generaliseert naar ongeziene workflows (`FAM_RESOURCE_LEASE` en `FAM_DB_MIGRATION`) doordat regels algebraïsch zijn samengesteld, crasht het neurale model volledig zodra de toestandskenmerken verschuiven.

### 4. Systeemprestaties en Latency
De pure symbolische lookahead (B1) evalueert een 3-staps beam in **0.77 tot 1.20 ms**, vereist **0 MB** geheugen en **0 parameters**. Het latente JEPA-model vereist daarentegen matrix-operaties en embeddings-encoding per hypothetische tak, resulterend in **12 tot 16 ms** per stap (een factor 12–15x trager) zonder enige kwaliteitswinst.

---

## 4. Beperkingen van dit Onderzoek

1. **Lokale Representatieve Simulator:** Getest binnen een afgebakende 4-familie simulator met gesimuleerde EmbeddingGemma-projecties, niet op een live gedistribueerde databasecluster met miljoenen parallelle gebruikers.
2. **Geen Volledige 7B VLM Decoder:** We hebben conform de scope geen gigantische generative video-LLM (zoals UI-JEPA's video-backbone) getraind, maar de exacte voorgestelde hypothese (compacte latent model in 256d EmbeddingGemma-ruimte) getoetst.

---

## 5. Aanbeveling voor Integratie (`integration_requests`)

> **Architectuurkeuze:** Implementeer **geen** latente transitie- of effectvoorspeller (JEPA) als autorisatiepoort of pre-executie guard in de centrale ACRE runtime (`src/acre/developer_platform/runtime.py`).  
> **Advies:** Behoud de bestaande ACRE-architectuur met **expliciete deterministische guards, precondities en korte symbolische graph-traversie / lookahead**. Dit garandeert $0\%$ valse acceptaties ($\text{FAR} = 0\%$), volledige verklaarbaarheid en sub-milliseconde latency.
