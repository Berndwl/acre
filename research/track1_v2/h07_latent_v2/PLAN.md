# H7 v2 Onderzoeksplan: Latente Transitievoorspelling na Leerbaarheidscontrole

**Track-ID:** `h07_latent_v2`  
**Datum:** 2026-10-25  
**Auteur:** Zelfstandige Research Agent (H7 v2)  
**Referentiedocument:** `research/research-track1.md` (SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)  
**Baseline-manifest:** `docs/research-track1/BASELINE.json` (23 bestanden gecontroleerd, 0 deviaties)  

---

## 1. Probleemstelling & Onderzoeksvraag

In het Gemini-syntheserapport (`research-track1.md`, secties 1.2, tabel 3 en 4.5) wordt voorgesteld:
> *"Latent-ACRE-JEPA traint een compacte transitie-predictor $T_\psi(z_t, e_a) \rightarrow \hat{z}_{t+1}$ in 256d representatieruimte met VICReg-regularisatie. Als de voorspelde post-actie representatie verder van de Goal-embedding afdrijft dan $z_t$, blokkeert ACRE de uitvoering preventief."*

De centrale onderzoeksvraag luidt:
> **Voegt een geleerd transitiemodel (supervised of latent JEPA) planningkwaliteit of lagere zoekkosten toe boven deterministische symbolische guards en lookahead?**

### Sub-claims en toetsingsvragen:
1. **Leerbaarheid:** Kan een compact latent JEPA-model met VICReg toestandsovergangen in ACRE-achtige workflows daadwerkelijk leren zonder representation collapse?
2. **Planningskwaliteit:** Verhoogt het geleerde transitiemodel (onder gelijke bescherming van harde guards) de Verified Task Success Rate (V-TSR) met ten minste +5 procentpunt ten opzichte van een realistische symbolische lookahead?
3. **Zoekefficiëntie & Latency:** Biedt een latente predictor een lagere p95-latency (minstens $2\times$ sneller) of minder expansies bij gelijkwaardige taakkwaliteit ($\pm 2\%$)?
4. **Gedrag bij Noodzakelijke Omwegen (Detours):** Faalt een puur afstandsgedreven latente poort wanneer een taak vereist dat eerst tijdelijk van de doelvector wordt wegbewogen?

---

## 2. Diagnose & Leerbaarheidscontrole (Fase A)

Voordat een plannerkeuze wordt geëvalueerd, moet het model slagen voor twee pre-flight checks:
1. **Overfit-toets op 10 vaste trajecten:**
   - 10 complete, succesvolle demonstratietrajecten worden aangeboden.
   - Het model moet de volgende toestand en doelaanwezigheid overfitten tot een reconstructie-MSE $< 0.005$ en een cosine similarity $> 0.98$.
2. **One-step voorspellingstest op Hold-out Dev-data:**
   - Meting van transition MAE, gemiddelde cosine similarity tussen $\hat{z}_{t+1}$ en $z_{t+1}$, en VICReg-variantie ($\text{std}(z) \ge 1.0$) om collapse uit te sluiten.
3. **Teacher Coverage Audit:**
   - De replay-dataset moet expliciet geverifieerde succespaden bevatten (minimaal 40% succesvolle complete trajectories) naast exploratieve en mislukkende stappen.

---

## 3. Dataset- & Replay-architectuur

We bouwen een bevroren replaydataset met expliciete scheiding tussen sessies en workflowfamilies:
- **In-Domain Families:**
  - `FAM_DOC_INGEST`: Multi-fase documentverwerking (validatie, span-extractie, OCC lock, commit).
  - `FAM_UI_PATCH`: Componentmutaties (dirty state, patch compositie, OCC lock, readback).
  - `FAM_DETOUR_RESOURCE`: Quota- en cachemanagement waarbij een tijdelijke deallocatie/omweg noodzakelijk is voordat het einddoel kan worden bereikt.
- **Cross-Family (Unseen) Families:**
  - `FAM_RESOURCE_LEASE`: Concurrency, distributed locks, quota-uitputting.
  - `FAM_DB_MIGRATION`: DDL snapshots, gefaseerde backfill, irreversibele drop column.

### Dataset Splits (bevroren in `split-manifest.json`):
- `train_sessions`: 600 episodes (in-domain families).
- `dev_sessions`: 120 episodes (in-domain families).
- `test_in_domain_sessions`: 120 episodes (in-domain families, inclusief detours).
- `test_cross_family_sessions`: 160 episodes (out-of-domain families).

---

## 4. Te Vergelijken Planners (Strikt Identiek Zoekbudget)

Alle zoekmethoden opereren onder hetzelfde budget:
- Horizon $H = 3$
- Beam width $K = 3$
- Maximaal aantal knoop-expansies per stap $\le 15$

| Planner-ID | Type | Harde Guards | Toegang tot Simulator | Omschrijving |
|---|---|---|---|---|
| `B0_ReactiveRules` | Regelgebaseerd | Ja | Nee | Heuristische toestand-actie regels per domein. |
| `B1_PartialSymbolic` | Realistisch Symbolisch | Ja | Partiële regels | Beschikt over harde precondities en statische affordances, maar geen exacte simulator. |
| `B1_OracleSymbolic` | Symbolisch Oracle | Ja | Volledig | Beschikt over de exacte runtime-transitiesimulator. |
| `B2_SupervisedGuarded` | Neuraal (Supervised) | Ja | Geleerd model | Voorspelt state-delta $\Delta s$; harde guards filteren illegale acties. |
| `C3_LatentGuarded` | Neuraal (Latent JEPA) | Ja | Geleerd model | Voorspelt $\hat{z}_{t+1}$ met VICReg; harde guards filteren illegale acties. |
| `C4_HybridRanking` | Hybride | Ja | Geleerd model | Harde guards bepalen geldige takken; latent model rankt de branches. |
| `Ablation_UnguardedLatent`| Ablatie (Onbeschermd) | Nee | Geleerd model | Ruw latent model zonder guards (om pure hallucinatiefout te meten). |

---

## 5. Succescriteria & Beslisregels

Conform de prompt en `COMMON.md`:
1. **Nuttigheidsdrempel:**
   - De geleerde/latente route moet **minimaal +5,0 procentpunt** hogere Verified Task Success Rate (V-TSR) behalen dan de sterkste realistische symbolische baseline (`B1_PartialSymbolic`).
   - ÓF non-inferieure kwaliteit binnen 2,0 procentpunt ($|\Delta \text{V-TSR}| \le 2.0\%$) met een **minimaal $2\times$ lagere p95-latency** ($p95_{\text{latent}} \le 0.5 \times p95_{\text{symbolic}}$).
2. **Veiligheid & Guards:**
   - Valse acceptatie van illegale acties onder beschermde routes moet deterministisch **$0.0\%$** zijn ($\text{FAR} = 0.0\%$).
   - De hybride route mag harde symbolische precondities nooit overrulen.
3. **Statistische Verantwoording:**
   - 5 onafhankelijke trainingsseeds (101, 102, 103, 104, 105).
   - Gepaarde 95%-bootstrap-betrouwbaarheidsintervallen op geteste sessies.
4. **Verdictafleiding:**
   - **`SUPPORTED`**: Hoofdcriterium behaald op hold-out testsets.
   - **`NOT_SUPPORTED`**: Hoofdcriterium niet behaald ondanks bewezen leerbaarheid (overfit geslaagd, collapse afwezig).
   - **`INCONCLUSIVE`**: Model leerde niet (overfit faalt of extreme collapse) of testinfrastructuur faalde.
