# Reference Audit — H3: Counterfactual Execution-Verified State Predictor & Escalation Router (CEV-Router)

**Track ID:** `h03_cev_v2`  
**Datum:** 2026-10-25  
**Referentiedocument:** `research/research-track1.md`  
**Actuele SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`

---

## 1. Doel en Referentiecontext

Dit document auditeert de wetenschappelijke en architecturale claims rond **Hypothese H3 (CEV-Router)** in het door de gebruiker aangeleverde rapport `research/research-track1.md` en verwerkt de bevindingen uit de eerdere H1–H12 integratie-audit (`research/track1/integration/SUMMARY.md` en `evidence-matrix.json`).

---

## 2. Tekstuele Citaten en Analyse uit het Referentierapport

### 2.1 Systeemkadering en Epistemische Scheiding (Sectie 1.3)
> *"Wanneer een ACRE-run een SQLite-write uitvoert en de bijbehorende verificatiecapability via een aparte readback bevestigt dat rij $r$ met versie $v+1$ exact de geschreven waarde bevat, bewijst dit uitsluitend contractuele uitvoeringsintegriteit ($V_{\text{exec}} = 1$). Het bewijst op geen enkele wijze dat de geschreven waarde ook de inhoudelijk juiste waarde uit het brondocument was ($Y_{\text{sem}} = 1$)... Een actie die faalt tijdens uitvoering of readback-verificatie ($V_{\text{exec}} = 0$, bijvoorbeeld door een versieconflict...) levert een volledig ruisvrij negatief label op voor effect prediction en preconditieschatting. Anderzijds ontstaat echte semantische supervisie ($Y_{\text{sem}}$) wanneer de centrale ACRE-beslisengine een review-interactie kiest en een gebruiker een kandidaat bevestigt (SELECTS) of overschrijft (CORRECTS)."*

**Audit-oordeel:**
Deze epistemische scheiding is fundamenteel en juist. Echter, in de praktijk kunnen readback-timeouts of tijdelijke partities optreden ($V_{\text{exec}} = \text{UNKNOWN}$). Het rapport veronderstelt stilzwijgend dat alle executies binair $\{0, 1\}$ zijn. In v2 wordt `UNKNOWN` expliciet behandeld als onbeslist en nooit verward met een semantische fout.

### 2.2 Formele Specificatie van de CEV-Router (Sectie 4.3)
> *"De CEV-Router ontvangt een voorgesteld actiepakket $\mathcal{A}_t = (c, \beta, G_t, \mathcal{M}_{\text{scores}})$... De router levert als uitvoer een beslistupel $(d_t, p_0(d_t \mid \mathcal{A}_t), \mathcal{R}_{\text{bound}})$, waarin $d_t \in \{\text{AUTO\_EXEC}, \text{ASK\_REVIEW}(q^*), \text{LLM\_FALLBACK}, \text{ABORT\_NO\_MODEL}\}$ de gekozen uitvoeringsroute is... De Execution Failure Head ($f_{\text{exec}}$) schat de kans op contractueel verificatiefalen... De Semantic Error Head ($f_{\text{sem}}$) schat daarentegen voor een technisch geldige actie de kans op een inhoudelijke fout... In de eerste poort wordt getoetst of $\hat{r}_{\text{exec}} > \hat{\lambda}_{\text{exec}}$: als het technische faalrisico te hoog is... triggert het eerst deterministisch de observatie-/read-capability om de lokale graph-toestand te verversen. Pas wanneer $\hat{r}_{\text{exec}} \le \hat{\lambda}_{\text{exec}}$ is, evalueert de tweede poort $\hat{r}_{\text{sem}}$."*

**Audit-oordeel:**
De voorgestelde tweetrapspoort (Gate 1 technical risk $\to$ `REOBSERVE`, Gate 2 semantic risk $\to$ `AUTO_EXEC` / `ASK_REVIEW` / `LLM_FALLBACK`) is theoretisch elegant. Echter:
1. **Event-level routekosten:** In de eerdere H3-v1 run werd ten onrechte aangenomen dat de initiële classificatie `REOBSERVE` voldoende was voor kostenberekening. Als een taak na `REOBSERVE` alsnog geëscaleerd wordt naar `ASK_REVIEW` of `LLM_FALLBACK`, moeten die vervolgkosten expliciet worden opgeteld. Een initiële routeclassificatie is geen telling van LLM-calls!
2. **Nul-dekking vs. Risico:** In de integratie-audit (`evidence-matrix.json`) werd geconstateerd dat B2/B3 in de gereviseerde v1 run soms 0 autonome commits uitvoerden. Als de noemer 0 is, is $\text{FAR} = \text{null}$, niet $0.0\%$. Een veilige abstention die niets autonoom uitvoert mag niet worden beloond als 'positieve veiligheid'. De v2-opdracht stelt daarom een harde dekkingseis van minimaal 20% autonome taakacceptatie ($\ge 0.20$).

### 2.3 De MVP 3 Falsificatiecriteria (Sectie 6.2)
> *"GO voor CEV-Router: Als de scheiding van $\hat{r}_{\text{exec}}$ en $\hat{r}_{\text{sem}}$ het aantal onterechte LLM-escalaties bij louter technische/versie-conflicten met $\ge 80\%$ verlaagt en het totale LLM-fallbackpercentage onder de 15% brengt bij $\le 1\%$ stille fouten."*

**Audit-oordeel:**
De eerdere v1-audit toonde aan dat de claim van $<15\%$ totale LLM-fallback onrealistisch was wanneer de dataset ~10% out-of-distribution (OOD) invoer en ~15% reële semantische ambiguïteit bevat. De v2-opdracht herformuleert de vraag scherper:
*Verlaagt gescheiden technische en semantische risicoschatting de totale escalatielast (gewogen som van LLM- en reviewlast) met minimaal 35% tegenover de beste eenvoudige veilige baseline bij aantoonbaar gelijk semantisch risico ($\text{FAR} \le 2\%$) én niet-triviale dekking ($\ge 20\%$)?*

---

## 3. Causale Identificeerbaarheid en Overlap-audit

Conform Sectie 1.3 van het referentierapport en Sectie 21 van `v2/COMMON.md`:
1. **Positiviteit / Overlap:**  
   In een deterministisch gelogde dataset is $p_0(a \mid x) \in \{0, 1\}$. Voor acties die nooit zijn gekozen, is de potentiële uitkomst niet geobserveerd. Off-policy policy evaluation (OPE) over alle 4 routes tegelijk is daarom wiskundig niet identificeerbaar vanuit deterministische logs.
2. **Wat wél identificeerbaar is:**  
   Onder een logging policy met gerandomiseerde audit-sampling ($p_0(\text{audit} \mid \text{AUTO\_EXEC}, x) \ge \epsilon > 0$) is de selectieve semantische foutkans op autonoom uitgevoerde acties identificeerbaar via Doubly Robust / Inverse Propensity Scoring (DR/IPS).
3. **Rol van de Simulator:**  
   Om counterfactuals voor niet-gekozen acties (zoals hypothetische commits van afgewezen kandidaten) exact door te rekenen, is een gecontroleerde simulator vereist. In dit v2-onderzoek worden chronologisch gegroepeerde sessiefamilies gebruikt met expliciete data-drift in de testfase.
