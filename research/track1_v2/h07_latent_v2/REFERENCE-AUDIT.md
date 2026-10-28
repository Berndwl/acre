# Reference Audit: H7 — Latente Transitievoorspelling (v2)

**Track-ID:** `h07_latent_v2`  
**Referentiedocument:** `research/research-track1.md`  
**Actuele SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Integration Audit:** `research/track1/integration/SUMMARY.md`  
**Datum:** 2026-10-25  

---

## 1. Relevante Passages uit `research/research-track1.md`

### Sectie 1.2: Architectuurvarianten & World Models
> *"De zevende familie betreft heterogene graph-netwerken en latente predictieve wereldmodellen... Waar het JEPA-principe wél aantoonbare meerwaarde biedt, is als Latent Execution World Model: een compacte predictor in de 256d EmbeddingGemma 2-ruimte die op basis van de huidige graph-embedding $h(G_t)$ en de voorgestelde capability-embedding $e(c)$ de volgende toestand $\hat{h}(G_{t+1})$ voorspelt."*

### Tabel Sectie 3: Hypothesenoverzicht
> *"H7: Latent-ACRE-JEPA — Self-supervised latente transitievoorspelling $T_{\psi}(z_t, e_a) \rightarrow \hat{z}_{t+1}$ met VICReg/InfoNCE regularisatie. Zelf-gesuperviseerd op (pre_state, action, verified_post_state) ACRE-runs. Baseline: Greedy stap-voor-stap selectie en tekstuele simulatie met Gemma-4-E4B-it. Falsificatiecriterium: Minder dan 15% reductie in benodigde ACRE-rollbacks op meerstaps workflows (3–5 stappen)."*

### Sectie 4.5: Gedetailleerde Hypothese-uitwerking H7
> *"H7 — Symbolisch-Latente Effectvoorspeller voor Pre-Executie Veiligheid (Latent-ACRE-JEPA): In meerstaps workflows voor procesbesturing of data-mutatie kan een lokaal optimaal lijkende capability leiden tot een globale deadlock of onbedoeld neveneffect... traint Latent-ACRE-JEPA een compacte transitie-predictor $T_{\psi}(z_t, e_a) \rightarrow \hat{z}_{t+1}$ (5M parameters) in de 256d EmbeddingGemma 2-ruimte. Als de voorspelde post-actie representatie $\hat{z}_{t+1}$ verder van de Goal-embedding afdrijft dan de huidige toestand $z_t$, blokkeert ACRE de uitvoering preventief."*

### Sectie 7.2 & 7.3: Wat NIET te bouwen & Ablatie-eisen
> *"Bouw geen op schermvideo gebaseerde UI-JEPA pretraining-pijplijn met een tekstuele LLM-decoder... De ablatiestudies bewijzen dat het uitschakelen van óf de symbolische graph-constraints, óf de bilineaire keuzelaag, óf de ACRE-verificatielus onmiddellijk resulteert in een stijging van onbedoelde side-effects."*

---

## 2. Audit van de Integratiebevindingen (`research/track1/integration/SUMMARY.md`)

De integratiesynthese formuleerde een terechte, kritische audit op het v1 prototype:
1. **Toegang tot Exacte Simulator:** Het symbolische baseline-model had in v1 volledige toegang tot de exacte transitiesimulator, terwijl de geleerde modellen trainden op simulatortraces met beperkte teacher coverage. Dit maakte de symbolische baseline een "oracle".
2. **Representatie-integriteit:** Het v1 prototype noemde een random projectie van discrete features "EmbeddingGemma-ruimte". In v2 moet dit expliciet een aangeleerde representatie zijn of een expliciet gelabelde getrainde encoder met VICReg, en het doel $z_{\text{goal}}$ moet in exact dezelfde latente ruimte liggen.
3. **0% Taaksucces van Geleerde Planners:** In v1 behaalden `SupervisedLookahead`, `LatentJEPA` en `Hybrid` 0% taaksucces. De audit merkte terecht op dat een kapot of niet-convergerend prototype geen bewijs is dat latente effectmodellen in het algemeen ongeschikt zijn. Vóór een eindoordeel moeten eerst herstel- en leerbaarheidscontroles worden uitgevoerd (overfit op bekende trajecten, 1-step prediction error, collapse metrics).
4. **Latency-discrepantie:** In de tekstuele aanbeveling van v1 werd abusievelijk 0,1 vs 3,5 ms genoemd, terwijl de werkelijke p95-tabel 1,20 vs 12,44 ms toonde. In v2 worden alle cijfers consistent herberekend uit `metrics.json`.

---

## 3. Diagnose van de Oorzaken van het 0% Falen in v1

Onze pre-flight code- en trace-inspectie toont vier concrete mechanismen die het 0% falen in v1 veroorzaakten:
1. **Onbeschermde Executie bij Geleerde Planners:** Zowel `SupervisedLookaheadPlanner` als `LatentJEPALookaheadPlanner` genereerden acties zonder harde preconditie-filtering bij de root. Een kleine voorspellingsruis leidde onmiddellijk tot het voorstellen van acties die in de huidige toestand illegaal waren (bijv. `DROP_DEPRECATED` of `VERIFY_READBACK` aan het begin van de sessie), resulterend in directe runtimefouten of fatale dead-ends.
2. **Niet-monotone Goal-afstand & Valse Gating:** De regel *"als voorspelde afstand tot het doel toeneemt, blokkeer"* verwierp alle nuttige voorbereidende acties (`VALIDATE_SCHEMA`, `SNAPSHOT_STATE`, `ACQUIRE_LOCK`), omdat deze acties in vectorruimte niet onmiddellijk dichter bij het einddoel liggen dan de starttoestand. Als gevolg daarvan verwierp het latente model álle acties en viel het terug op `ROLLBACK_TRANSACTION`.
3. **Idempotente Looping in Hybride Route:** In de hybride planner werd alleen 1-staps latent doelafstand gemeten. Zonder progressie-straf of diepte-integratie herhaalde de planner oneindig de veilige actie `VALIDATE_SCHEMA` totdat de budgethorizon verstreken was.
4. **Gebrekkige Teacher Coverage:** De trainingsdata werd gegenereerd met 30% random acties en 70% willekeurige legale acties. Hierdoor bevatte de dataset relatief weinig voltooide succesvolle trajecten en juist veel mislukte of incomplete fragmenten.

---

## 4. Oplossingsrichting voor v2

In v2 lossen we deze tekortkomingen methodologisch op:
1. **Leerbaarheidscontrole (Fase A):** Vóór de hoofdevaluatie voeren we een overfit-toets (kan het model 10 vaste workflows foutloos leren reproduceren?) en een one-step predictietoets uit, met inzichtelijke collapse-statistieken (variance $\ge 1.0$).
2. **Eerlijke Baselines:** We splitsen de symbolische baseline in:
   - `B1_OracleSymbolic`: Volledige toegang tot de exacte simulator (oracle).
   - `B1_PartialSymbolic`: Realistische baseline met harde guards en partiële heuristische transitiekennis.
   - `B0_ReactiveRules`: Deterministische reactieve beslisregels.
3. **Eerlijke Guards voor Geleerde Planners:** Alle geleerde planners in de hoofdvergelijking gebruiken **dezelfde harde symbolische guards** om illegale acties te filteren. De pure onbeschermde variant wordt uitsluitend als aparte ablatie gerapporteerd.
4. **Detour-scenario:** We voegen expliciet een workflow-scenario toe waarin een tussenstap tijdelijk verder van de doelvector moet bewegen om een deadlock op te lossen.
5. **Gepaarde 95%-betrouwbaarheidsintervallen & 5 Trainingsseeds:** Statistische robuustheid conform `COMMON.md`.
