# Tijdsuniforme en Adaptieve Conformal Risk Control onder Non-Stationaire Distributieverschuivingen in Autonome Documentextractie

Autonome systemen voor web-extractie en documentverwerking opereren in een inherent vijandige, non-stationaire productieomgeving [cite: 1, 2]. Wanneer een externe bronwebsite zonder aankondiging de onderliggende Document Object Model (DOM)-structuur herschikt, of wanneer een leverancier een gewijzigde PDF-factuurtemplate uitrolt, verandert de marginale covariaatdistributie $\mathbb{P}_t(X_t)$ en veelal ook de conditionele foutdistributie $\mathbb{P}_t(Y_t \mid X_t)$ op een discontinue wijze [cite: 1, 3]. Tegelijkertijd veroorzaken subtiele wijzigingen in optische tekenherkenning (OCR), seizoensgebonden documentvolumes en verschuivende veldformaten een continue, geleidelijke drift [cite: 4, 5]. Standaard paradigma's voor onzekerheidskwantificatie, waaronder klassieke Split Conformal Prediction (SCP) en Conformal Risk Control (CRC), steunen op de fundamentele aanname dat kalibratie- en testdata onderling uitwisselbaar (*exchangeable*) zijn [cite: 6, 7, 8]. Zodra deze symmetrie in productie wordt doorbroken, vervallen alle eindige-steekproefgaranties (*finite-sample guarantees*), met als direct gevolg dat een autonome extractor systematisch foutieve extracties met schijnbaar hoge zekerheid accepteert [cite: 7, 9].

Dit onderzoeksrapport formuleert een wiskundig sluitend, tijdsuniform raamwerk voor adaptieve risicobeheersing binnen de drievoudige ACRE-beslisruimte $\{\text{EXECUTE}, \text{CLARIFY}, \text{ESCALATE}\}$ [cite: 10, 11]. De analyse verbindt recente theoretische doorbraken in online conforme regeltheorie [cite: 4, 5], martingaal-gebaseerde uitwisselbaarheidstests [cite: 3, 12], ongesuperviseerde drift-koppeling in de 256-dimensionale Matryoshka-representatieruimte van EmbeddingGemma 2 [cite: 13, 14], en algoritmische $\beta$-stabiliteit voor niet-monotone verliesfuncties [cite: 7, 15, 16] tot een deterministische online update-architectuur met $\mathcal{O}(1)$ geheugencomplexiteit en een executietijd van minder dan $0.2\text{ ms}$ ($200\,\mu\text{s}$) per document [cite: 17].

---

## 1. Schending van Exchangeability: Dynamica van Online Conforme Mechanismen

### Wiskundige Anatomie van het Falen van Standaard Conformal Risk Control

Zij $\mathcal{D}_{1:n} = \{(X_i, Y_i)\}_{i=1}^n$ een gelabelde kalibratieset en $(X_{n+1}, Y_{n+1})$ een nieuw testdocument in de productruimte $\mathcal{Z} = \mathcal{X} \times \mathcal{Y}$ [cite: 7, 12, 18]. In het klassieke Conformal Risk Control (CRC)-raamwerk (Angelopoulos et al., 2022/2024) wordt een begrensde verliesfunctie $\ell(X, Y; \lambda) \in [0, B]$ (zonder verlies van algemeenheid geschaald naar $[0, 1]$) geparametriseerd door een drempelwaarde $\lambda \in \Lambda \subset \mathbb{R}$, waarbij aangenomen wordt dat $\ell(X, Y; \lambda)$ monotoon niet-stijgend is in $\lambda$, zodat een hogere $\lambda$ een conservatievere beslisregel impliceert [cite: 7, 19]. De standaard CRC-estimator selecteert de kleinste drempelwaarde $\hat{\lambda}_n$ waarvoor het geregulariseerde empirische risico op $n+1$ punten gegarandeerd onder de doeldrempel $\alpha \in (0, 1)$ blijft [cite: 7]:

$$\hat{\lambda}_n = \inf \left\{ \lambda \in \Lambda : \frac{1}{n+1} \sum_{i=1}^n \ell(X_i, Y_i; \lambda) + \frac{1}{n+1} \le \alpha \right\}$$

De geldigheid van de risicogarantie $\mathbb{E}[\ell(X_{n+1}, Y_{n+1}; \hat{\lambda}_n)] \le \alpha$ berust volledig op het feit dat de gezamenlijke distributie $\mathbb{P}(Z_1, \dots, Z_{n+1})$ invariant is onder elke permutatie $\pi \in \mathbb{S}_{n+1}$ [cite: 3, 7, 20]. Onder uitwisselbaarheid is de verwachtingswaarde van het testverlies exact gelijk aan het verwachte leave-one-out gemiddelde over de volledige sequentie $\mathcal{D}_{1:n+1}$ [cite: 7].

Wanneer op tijdstip $t_0$ een plotselinge stapsgewijze template-shift plaatsvindt ($\mathbb{P}_t = \mathbb{P}_0$ voor $t < t_0$ en $\mathbb{P}_t = \mathbb{P}_1 \neq \mathbb{P}_0$ voor $t \ge t_0$), of wanneer sprake is van geleidelijke drift ($\|\mathbb{P}_{t+1} - \mathbb{P}_t\|_{\text{TV}} = \epsilon_t > 0$), vervalt deze permutatie-invariantie [cite: 1, 3]. Op basis van de stelling van Barber, Candès, Ramdas en Tibshirani (2022/2023) inzake niet-uitwisselbare conforme predictie [cite: 6, 18, 21], schaalt de verwachte risicodegradatie rechtstreeks met de totale variatie-afstand ($d_{\text{TV}}$) tussen het testpunt en de kalibratiepunten [cite: 6, 21]:

$$\mathbb{E}_{\mathbb{P}_t}\left[\ell(X_t, Y_t; \hat{\lambda}_n)\right] \le \alpha + \frac{1}{n+1} \sum_{i=1}^n d_{\text{TV}}\left(\mathcal{L}(R_i), \mathcal{L}(R_t)\right)$$

waarbij $R_i$ de relevante verlies- of non-conformiteitsresiduen voorstelt [cite: 6, 22]. Bij een abrupte DOM-herstructurering nadert $d_{\text{TV}}(\mathcal{L}(R_i), \mathcal{L}(R_t)) \to 1$, waardoor de bovengrens degenereert naar de triviale grens $\alpha + 1 > 1$ en elke vorm van risicobeheersing wegvalt [cite: 1, 7]. Om dit verlies van geldigheid op te vangen zijn drie fundamenteel verschillende online benaderingen ontwikkeld: Adaptive Conformal Inference (ACI), Conformal PID Control en Conformal Test Martingales (CTM) [cite: 1, 4, 12].

http://googleusercontent.com/visual_element_0

### 1.1 Adaptive Conformal Inference (ACI) als Proportionele Regelaar

Adaptive Conformal Inference (Gibbs & Candès, 2021) verlaat de aanname van uitwisselbaarheid door de kalibratiedrempel te herformuleren als een online optimalisatieprobleem over de pinball-verliesfunctie (kwantielverlies) $\rho_{1-\alpha}(u) = (1-\alpha)[u]_+ + \alpha[-u]_+$ [cite: 2, 4, 5, 6]. In plaats van een vast betrouwbaarheidsniveau $1-\alpha$ te hanteren op de empirische kwantielfunctie $\hat{Q}_t$ van de historische kalibratiescores, past ACI het effectieve foutniveau $\alpha_t$ op elke tijdstap aan op basis van de gerealiseerde foutindicator $\text{err}_t = \mathbb{I}(Y_t \notin \hat{C}_t(\alpha_t))$ (of in risicoruimte het gerealiseerde verlies $\ell_t(\lambda_t)$) [cite: 1, 2, 23]:

$$\alpha_{t+1} = \alpha_t + \gamma (\alpha - \text{err}_t)$$

waarbij $\gamma > 0$ een vaste stapgrootte (*learning rate*) is [cite: 1, 23]. Wanneer direct in de drempel- of kwantielruimte $q_t$ wordt geopereerd—door Angelopoulos et al. (2023) aangeduid als *Quantile Tracking* of **Conformal P Control**—luidt de equivalente iteratie [cite: 4, 5, 24]:

$$q_{t+1} = q_t + \eta (\text{err}_t - \alpha)$$

De wiskundige kracht van ACI ligt in een deterministisch telescoopsom-argument [cite: 23]. Door de dekkingsstatus te definiëren als $V_t = \alpha_t$, geldt dat $V_{t+1} - V_t = \gamma(\alpha - \text{err}_t)$ [cite: 23]. Aangezien $\text{err}_t \in \{0, 1\}$, blijft $\alpha_t$ voor elke willekeurige datasequentie begrensd binnen het interval $[-\gamma, 1+\gamma]$ (mits begrensd door de kwantielfunctie, waarvoor $\alpha_t \le 0 \implies \text{err}_t = 0$ en $\alpha_t \ge 1 \implies \text{err}_t = 1$) [cite: 1, 11, 23]. Sommering over $t = 1, \dots, T$ levert voor elke eindige horizon $T$ een distributievrije bovengrens op het historische foutgemiddelde [cite: 1, 23, 24]:

$$\left| \frac{1}{T} \sum_{t=1}^T \text{err}_t - \alpha \right| = \frac{|\alpha_1 - \alpha_{T+1}|}{\gamma T} \le \frac{\max(\alpha_1, 1-\alpha_1) + \gamma}{\gamma T}$$

Hoewel deze vergelijking garandeert dat het asymptotische gemiddelde $\lim_{T\to\infty} \frac{1}{T}\sum_{t=1}^T \text{err}_t = \alpha$ bedraagt zonder enige aanname over het datagenererende proces [cite: 5, 23, 24], legt een regeltheoretische dissectie twee ernstige kwetsbaarheden bloot voor autonome documentverwerking [cite: 4, 6]. Het eerste structurele probleem betreft het dilemma tussen traagheid en degeneratie bij stapsgewijze template-shifts [cite: 1, 6]. Wanneer een bronwebsite op tijdstip $t_0$ van lay-out verandert, verschuift het latente optimale kwantielniveau plotseling van $\alpha_{\text{oud}}^*$ naar $\alpha_{\text{nieuw}}^*$ met een spronggrootte $\Delta \alpha^* = |\alpha_{\text{nieuw}}^* - \alpha_{\text{oud}}^*|$ [cite: 1, 2]. Omdat ACI tijdens opeenvolgende fouten ($\text{err}_t = 1$) per stap slechts met $\gamma(1-\alpha)$ daalt, bedraagt de deterministische hersteltijd (*recovery lag*) ten minste $T_{\text{recovery}} = \left\lceil \frac{\Delta \alpha^*}{\gamma (1 - \alpha)} \right\rceil$ documenten [cite: 1, 23]. Bij de standaardwaarde $\gamma = 0.005$ (zoals gehanteerd door Gibbs & Candès [cite: 1]) en $\alpha = 0.05$, vergt een verschuiving van $\Delta \alpha^* = 0.25$ maar liefst $53$ opeenvolgende foutieve documentextracties voordat de drempel is aangepast [cite: 1]. Indien de leerstap $\gamma$ daarentegen wordt verhoogd om sneller op template-shifts te reageren, schiet $\alpha_t$ na enkele fouten onder nul ($\alpha_t \le 0$) [cite: 1, 6]. Op dat moment eist ACI het $100\%$-kwantiel van een eindige kalibratieset, wat resulteert in een oneindig grote voorspellingsverzameling ($\hat{C}_t(X_t) = \mathcal{Y}$) en een volledige blokkade van de autonome extractiepijplijn [cite: 4, 6].

Het tweede probleem manifesteert zich als een permanente *steady-state tracking bias* tijdens geleidelijke drift [cite: 4, 5]. Omdat ACI exact overeenkomt met een zuivere Proportionele (P) regelaar op het verschilproces $u_{t+1} = q_{t+1} - q_t$ [cite: 4, 5], bezit het systeem geen geheugen voor systematische richtingsveranderingen [cite: 4, 5]. Wanneer de non-conformiteitsscores onder invloed van geleidelijke drift met een constante helling $\mu_{\text{drift}} > 0$ per tijdstap stijgen ($q_t^* = q_0^* + \mu_{\text{drift}} t$), kan een P-regelaar alleen een verandering $q_{t+1} - q_t = \mu_{\text{drift}}$ genereren als er een permanente stationaire fout bestaat ter grootte van $\mathbb{E}[\text{err}_t] - \alpha = \frac{\mu_{\text{drift}}}{\eta} > 0$ [cite: 4, 5]. Gedurende een aanhoudende opwaartse drift overschrijdt ACI derhalve systematisch de toegestane risicodrempel $\alpha$ [cite: 4, 5].

### 1.2 Conformal PID Control: Niet-Lineaire Integratie en Prospectieve Scorecasting

Om de tekortkomingen van zuivere P-regeling op te lossen, breiden Angelopoulos, Candès en Tibshirani (2023) de online drempeliteratie uit naar een volledig **Proportional-Integral-Derivative (PID)** regelsysteem in de score- en drempelruimte [cite: 4, 5, 24]:

$$q_{t+1} = \underbrace{q_t + \eta_t (\text{err}_t - \alpha)}_{\text{P: Quantile Tracking}} + \underbrace{r_t\left( \sum_{i=1}^t (\text{err}_i - \alpha) \right)}_{\text{I: Error Integration}} + \underbrace{\hat{s}_{t+1|t}}_{\text{D: Scorecasting}}$$

Binnen deze architectuur neutraliseert elk van de drie regelcomponenten een specifieke niet-stationaire faalmodus [cite: 4, 5, 24]. De proportionele term (P) voert online gradiëntafdaling uit op het kwantielverlies met een automatisch geschaalde leerstap $\eta_t = 0.1 \hat{B}_t$, waarbij $\hat{B}_t = \max_{t-w \le i \le t} s_i - \min_{t-w \le i \le t} s_i$ de empirische bandbreedte van de scores over een voortschrijdend venster $w$ voorstelt, hetgeen handmatige parameter-tuning overbodig maakt [cite: 4, 5, 6, 25]. De integrerende term (I) verwerkt vervolgens de cumulatieve historische fout $E_t = \sum_{i=1}^t (\text{err}_i - \alpha)$ via een niet-lineaire verzadigingsfunctie (*saturation function*) $r_t : \mathbb{R} \to \mathbb{R}$ [cite: 4, 24, 25]. Een functie $r_t$ wordt *toelaatbaar* (*admissible*) genoemd indien er constanten $b, c > 0$ en een sublineaire, niet-negatieve, niet-dalende functie $h(t)$ (waarvoor geldt $\lim_{t\to\infty} h(t)/t = 0$) bestaan zodanig dat voor alle $t \in \mathbb{N}$ aan de volgende verzadigingsvoorwaarde wordt voldaan [cite: 4, 24]:

$$x \ge c \cdot h(t) \implies r_t(x) \ge b, \quad \text{en} \quad x \le -c \cdot h(t) \implies r_t(x) \le -b$$

In de canonieke implementatie wordt gekozen voor de tangens-integrator [cite: 4, 25]:

$$r_t(E_t) = K_I(t) \tan\left( \frac{E_t \ln(t+1)}{C_{\text{sat}} (t+1)} \right)$$

waarbij $h(t) = \frac{C_{\text{sat}}(t+1)}{\ln(t+1)}$ sublineair groeit in $t$, $C_{\text{sat}} = \frac{2}{\pi}\left(\lceil \ln(T_{\text{hor}}) \delta \rceil - \frac{1}{\ln(T_{\text{hor}})}\right)$ een kalibratieconstante is, en $K_I(t)$ de lopende maximale score-amplitude voorstelt, waarbij de waarde $\pm \infty$ wordt toegekend zodra het argument buiten $(-\pi/2, \pi/2)$ treedt [cite: 4, 25]. Het fundamentele theorema van Conformal PID Control bewijst dat zolang de scores begrensd zijn door $|s_t| \le b/2$—waarbij $b$ willekeurig groot en onbekend mag zijn wanneer de tangens-integrator naar $\pm \infty$ divergeert op $\pm \pi/2$—de iteratie deterministisch voldoet aan [cite: 4, 5, 23, 24]:

$$\left| \frac{1}{T} \sum_{t=1}^T (\text{err}_t - \alpha) \right| \le \frac{c \cdot h(T) + 1}{T} = \mathcal{O}\left(\frac{1}{\ln T}\right) = o(1)$$

Cruciaal is dat Conformal PID hiermee een strikte eindige-steekproefgarantie levert voor onbegrensde en adversariële scores zonder ooit oneindige voorspellingsverzamelingen te produceren zolang $|E_t| < \frac{\pi}{2} \frac{C_{\text{sat}}(t+1)}{\ln(t+1)}$ [cite: 5, 6, 25]. Bovendien elimineert de I-term bij geleidelijke drift de stationaire tracking-bias die ACI teistert, omdat elke aanhoudende afwijking $\text{err}_i - \alpha > 0$ in $E_t$ wordt opgeteld totdat de helling van de drift exact wordt gecompenseerd [cite: 4, 5].

Waar de P- en I-termen zuiver reactief opereren en pas corrigeren nadat een fout is geobserveerd, vormt de differentiërende term (D / Scorecaster) $\hat{s}_{t+1|t}$ een prospectief, vooruitkijkend mechanisme [cite: 4, 5]. De scorecaster traint een lichtgewicht voorspellend model $\hat{s}_{t+1|t} = g_t(\Phi_t(X_{1:t+1}, Y_{1:t}))$—zoals een Theta-model, een autoregressief filter of een lineaire projectie op covariaat-features $\Phi_t$—om systematische trends en covariaatverschuivingen in de non-conformiteitsscore te voorspellen vóórdat het label $Y_{t+1}$ bekend is [cite: 4, 5, 25, 26]. Zoals bewezen door Areces et al. (2025) [cite: 26], behoudt de PID-controller zijn exacte lange-termijn dekkingsgarantie zolang de output van de scorecaster begrensd wordt door $|\hat{s}_{t+1|t}| \le K_q < \infty$, terwijl een goed gespecificeerde scorecaster ($\lim_{t\to\infty} |\hat{s}_{t+1|t} - q_{t+1}^*| = 0$) zelfs conditionele dekking $\mathbb{P}(Y_t \notin \hat{C}_t(X_t) \mid \mathcal{F}_{t-1}) - \alpha = o(1)$ herstelt [cite: 26, 27].

### 1.3 Conformal Test Martingales (CTM) en Tijdsuniforme Changepoint-Detectie

Hoewel ACI en Conformal PID het gemiddelde risico over een lange tijdshorizon $T$ stabiliseren, bieden zij op zichzelf geen *tijdsuniforme* (*anytime-valid*) probabilistische garantie op elk afzonderlijk stopmoment $\tau$, noch detecteren zij expliciet het exacte tijdstip waarop een model hergetraind of een kalibratieset gewist moet worden [cite: 3, 28]. **Conformal Test Martingales (CTM)**, ontwikkeld door Vovk et al. (2003, 2021, 2022) [cite: 12, 20, 28, 29] en uitgebreid naar **Weighted Conformal Test Martingales (WCTM / WATCH)** (2025/2026) [cite: 3, 8], lossen dit op via speltheoretische waarschijnlijkheidsrekening (*testing-by-betting*) [cite: 3, 12].

Voor elk inkomend document $z_t$ met non-conformiteitsscore $v_t = \mathcal{S}(z_t)$ berekent de conforme transducer een gerandomiseerde conforme p-waarde [cite: 8, 12, 28]:

$$p_t = \frac{|\{i \in \{1, \dots, t\} : v_i > v_t\}| + u_t |\{i \in \{1, \dots, t\} : v_i = v_t\}|}{t}, \quad u_t \stackrel{\text{i.i.d.}}{\sim} \text{Unif}[0, 1]$$

Een fundamentele stelling van Vovk bewijst dat onder de nulhypothese van uitwisselbaarheid $\mathcal{H}_0$, de sequentie $(p_1, p_2, \dots)$ exact onafhankelijk en uniform verdeeld is op $[0, 1]^{\infty}$, gefiltreerd op de gereduceerde filtratie $\mathcal{F}_t^p = \sigma(p_1, \dots, p_t)$ [cite: 3, 12, 28, 30]. Een CTM wedt tegen deze uniformiteit via een reeks wedfuncties (*betting functions*) $f_t : [0, 1] \to [0, \infty)$ die voldoen aan de kalibratievoorwaarde $\int_0^1 f_t(u)\,du = 1$ [cite: 12, 28, 31]. Het martingaal-kapitaal $S_t$ evolueert multiplicatief en wordt in productie in log-ruimte bijgehouden om numerieke overflow of underflow te voorkomen [cite: 12, 20]:

$$S_t = \prod_{i=1}^t f_i(p_i) \iff \ln S_t = \ln S_{t-1} + \ln f_t(p_t), \quad S_0 = 1$$

In de **Simple Jumper** of **Simple Legendre Jumper** constructie van Vovk [cite: 3, 12] wordt een eindige verzameling wedparameters $\epsilon \in \mathcal{E} = \{-1, -0.5, 0, 0.5, 1\}$ met lineaire wedfuncties $f_\epsilon(p) = 1 + \epsilon(p - 0.5)$ (of orthogonale Legendre-polynomen voor niet-gemiddelde verschuivingen [cite: 12]) gemengd via een Markov-keten met sprongwaarschijnlijkheid $J \in (0, 1)$, typisch $J = 0.01$ [cite: 3, 12, 28]. Voor elke $\epsilon \in \mathcal{E}$ wordt een deelkapitaal $C_{t, \epsilon}$ bijgehouden volgens [cite: 12, 28]:

$$C_{t, \epsilon} = \left( (1 - J) C_{t-1, \epsilon} + \frac{J}{|\mathcal{E}|} S_{t-1} \right) f_\epsilon(p_t), \quad S_t = \sum_{\epsilon \in \mathcal{E}} C_{t, \epsilon}$$

Omdat $\mathbb{E}_{\mathcal{H}_0}[S_t \mid \mathcal{F}_{t-1}^p] = S_{t-1}$ en $S_t \ge 0$, vormt $\{S_t\}_{t \ge 0}$ een niet-negatieve testmartingaal en daarmee een **e-proces** [cite: 11, 12, 32, 33]. Op grond van **Ville's Maximale Ongelijkheid (1939)** geldt een strikte, tijdsuniforme bovengrens op de kans op vals alarm over een oneindige horizon [cite: 12, 20, 28, 32]:

$$\mathbb{P}_{\mathcal{H}_0}\left( \exists t \in \mathbb{N} : S_t \ge \frac{1}{\delta} \right) \le \delta$$

Bij een plotselinge stapsgewijze template-shift zakken de conforme p-waarden $p_t$ abrupt naar nul, waardoor $\ln S_t$ lineair met helling $\mathbb{E}[\ln f_{\epsilon^*}(p_t)] > 0$ groeit; $S_t$ neemt kort na het breekpunt exponentieel toe tot ordes van grootte als $10^{70}$ [cite: 28] en overschrijdt binnen enkele documenten de alarmdrempel $1/\delta$ (bijvoorbeeld $S_t \ge 100$ voor $\delta = 0.01$ [cite: 20, 28]). Bij zeer trage, geleidelijke drift daarentegen, kan de sprongketen van de Simple Jumper de langzame verandering absorberen zonder direct te alarmeren, of kan een onschuldige covariaatshift een onnodig alarm veroorzaken [cite: 3]. Het **WATCH-raamwerk** (2025) [cite: 3] lost dit op door twee martingalen parallel te draaien: een ongesuperviseerde **X-CTM**, die uitsluitend op de inputfeatures $X_t$ werkt en covariaatshift detecteert, en een **WCTM**, die gewogen p-waarden op de voorspellingsresiduen toetst [cite: 3]. Wanneer de X-CTM aanslaat maar de WCTM vlak blijft, is er sprake van een goedaardige covariaatshift waaraan de drempel zich kan aanpassen; wanneer de WCTM aanslaat zonder X-CTM-signaal, wordt de oorzaak gediagnosticeerd als zuivere *concept drift* in $\mathbb{P}(Y \mid X)$ [cite: 3].

| Karakteristiek / Regime | Standaard Split CRC (Angelopoulos et al., 2024) | Adaptive Conformal Inference (ACI, Gibbs & Candès, 2021) | Conformal PID Control (Angelopoulos et al., 2023) | Conformal Test Martingales (CTM / WATCH, Vovk / 2025) |
| :--- | :--- | :--- | :--- | :--- |
| **Kernaanname** | Uitwisselbaarheid ($\mathcal{D}_{1:n+1}$ permutatie-invariant) [cite: 7, 18] | Geen distributie-aanname (begrensde kalibratiekwantielen) [cite: 1, 23] | Geen distributie-aanname (zelfs onbegrensde adversariële scores) [cite: 4, 5] | Nulhypothese $\mathcal{H}_0$: uitwisselbaarheid of gemodelleerde shift [cite: 3, 12] |
| **Wiskundige Garantie** | $\mathbb{E}[\ell_{n+1}(\hat{\lambda})] \le \alpha$ (alleen onder $\mathcal{H}_0$) [cite: 7, 34] | $\left\|\frac{1}{T}\sum_{t=1}^T \text{err}_t - \alpha\right\| \le \frac{\mathcal{O}(1)}{\gamma T}$ [cite: 23, 24] | $\left\|\frac{1}{T}\sum_{t=1}^T \text{err}_t - \alpha\right\| \le \frac{c h(T) + 1}{T} = o(1)$ [cite: 23, 24] | Tijdsuniforme Ville-grens: $\mathbb{P}_{\mathcal{H}_0}(\exists t: S_t \ge 1/\delta) \le \delta$ [cite: 12, 28, 32] |
| **Gedrag bij Abrupte Template-Shift** | Catastrofaal falen; risico stijgt met $d_{\text{TV}}(\mathbb{P}_0, \mathbb{P}_1)$ [cite: 1, 7] | Traag herstel $\mathcal{O}(\Delta\alpha^*/\gamma)$ bij kleine $\gamma$; oneindige sets ($\hat{C}_t = \mathcal{Y}$) bij grote $\gamma$ [cite: 1, 6] | Snelle anticipatie via D-scorecaster en robuuste correctie via niet-lineaire I-term [cite: 4, 5, 6] | Exponentiële groei van $S_t$; triggert onmiddellijke changepoint-interventie [cite: 11, 20, 28] |
| **Gedrag bij Geleidelijke Drift** | Cumulatieve erosie van dekking naarmate kalibratieset veroudert [cite: 1] | Permanente *steady-state tracking bias* ($\mathbb{E}[\text{err}_t] > \alpha$) door ontbreken I-term [cite: 4, 5] | Exacte eliminatie van stationaire bias door foutintegratie $\sum(\text{err}_i - \alpha)$ [cite: 4, 5] | X-CTM initieert adaptatiefase in WCTM; onderscheidt covariaat- van concept-drift [cite: 3] |
| **Gevoeligheid voor Vertraagde Feedback ($\tau > 1$)** | Niet van toepassing (statische offline kalibratieset) [cite: 35] | Degradeert met factor $\tau$ ($\tau$-DACI ontbindt in $\tau$ fase-sequenties) [cite: 22, 35] | Overbrugt vertraging $\tau$ indien D-scorecaster aan ongesuperviseerde features is gekoppeld [cite: 11, 24, 26] | X-CTM vereist **geen** labels $Y_t$ en detecteert shifts op tijdstip $t$ ($\tau = 0$) [cite: 3] |

---

## 2. Unsupervised Drift-Coupled Thresholds onder Bandit en Delayed Feedback

### 2.1 De Vertraagde-Feedback Blinde Vlek ($\tau$-DACI en de Delay-to-Memory Ratio)

In een autonoom documentverwerkingssysteem zijn ground-truth labels $Y_t$ niet onmiddellijk beschikbaar op het moment van extractie $t$ [cite: 11, 35]. Wanneer het systeem kiest voor menselijke escalatie of steekproefsgewijze kwaliteitsaudit, treedt een feedbackvertraging op van $\tau \ge 1$ stappen (of een variabele vertraging $\tau_t \le H$), terwijl bij niet-geauditeerde autonome executies het label permanent ongeobserveerd blijft (*bandit / intermittent feedback*) [cite: 11, 35, 36].

Zoals geformaliseerd door El Halabi en Brandt (2026) in hun analyse van **$\tau$-Delayed Adaptive Conformal Inference ($\tau$-DACI)** [cite: 22, 35], ontbindt een vertraagde recursie $\alpha_{t+\tau} = \alpha_t + \gamma(\alpha - \text{err}_t)$ zich wiskundig in $\tau$ verweven (*interleaved*) sub-sequenties (fasen $m \in \{0, \dots, \tau-1\}$), die elk slechts eenmaal per $\tau$ kalenderstappen worden bijgewerkt [cite: 22, 35]. Door de fase-gewijze grenzen te recombineren, blijkt dat de eindige-steekproef dekkingsafwijking lineair verslechtert met de vertragingshorizon $\tau$ [cite: 22, 24, 35]:

$$\left| \frac{1}{T - \tau} \sum_{t=\tau+1}^T (\text{err}_{t|t-\tau} - \alpha) \right| \le \frac{b + \eta \tau}{\eta (T - \tau)}$$

Bovendien bewijst de **delay-to-memory diagnostiek** $r = \tau / L$ (waarbij $L$ de temporele persistentieschaal van het niet-uitwisselbare residuproces is) dat zodra $r \gg 1$—of bij een abrupte template-shift waarbij de geheugenschaal $L \to 0$ nadert en dus $r \to \infty$—zuiver reactieve feedback gedurende het volledige interval $[t_0, t_0 + \tau)$ blind vaart [cite: 22, 35]. Gedurende deze $\tau$ documenten hanteert een reactief systeem de verouderde drempel $\lambda_{t_0}$, wat bij een gebroken web-scraper leidt tot $\tau$ opeenvolgende foutieve executies voordat het eerste foutlabel binnenkomt [cite: 22, 35].

### 2.2 Geometrie van de 256d EmbeddingGemma 2 Ruimte en Drift-Statistieken

Om de vertraagde-feedback blinde vlek te dichten, moet de risicodrempel $\lambda_t$ op tijdstip $t$ (vóórdat $Y_t$ bekend is) wiskundig geldig worden gekoppeld aan een ongesuperviseerde drift-statistiek in de representatieruimte van **EmbeddingGemma 2** [cite: 13, 14, 37]. EmbeddingGemma 2 (ontwikkeld door Google DeepMind op basis van de Gemma 4-architectuur, met $740\text{M}$ parameters verdeeld over een $270\text{M}$ tekst-backbone, $170\text{M}$ vision-encoder en $300\text{M}$ audio-encoder) projecteert multimodale documentinputs zoals DOM-code, OCR-tekst en visuele pagina-crops in een gedeelde $768$-dimensionale vectorruimte [cite: 13, 14, 37]. Via **Matryoshka Representation Learning (MRL)** wordt deze output afgekapt naar de eerste $d = 256$ dimensies en vervolgens $\ell_2$-genormaliseerd [cite: 13, 14, 38]:

$$z_t = \frac{\Pi_{1:256}\left(f_{\text{Gemma2}}(X_t)\right)}{\left\|\Pi_{1:256}\left(f_{\text{Gemma2}}(X_t)\right)\right\|_2} \in \mathbb{S}^{255} \subset \mathbb{R}^{256}$$

Op $d = 256$ behoudt EmbeddingGemma 2 circa $98\%$ van de tekst- en code-kwaliteit en $95\%$ van de visuele document-retrievalkwaliteit bij een drievoudige geheugenreductie [cite: 13, 38]. Bovendien zorgt de contrastive spread-out verliesfunctie tijdens de training van EmbeddingGemma ervoor dat de representaties uniform over de eenheidssfeer $\mathbb{S}^{255}$ worden verspreid [cite: 39]. Voor het kwantificeren van ongesuperviseerde covariaatverschuiving van de inkomende vector $z_t$ ten opzichte van de referentie- of kalibratiedistributie $\mathbb{P}_0$ in $\mathbb{R}^{256}$ komen drie kandidaat-statistieken in aanmerking: de Kernel Stein Discrepancy (KSD), de Maximum Mean Discrepancy (MMD) en de geregulariseerde Mahalanobis-afstand [cite: 40, 41, 42].

De eerste kandidaat, de **Kernel Stein Discrepancy (KSD)**, evalueert een referentiële dichtheid $p_0(z)$ met scorefunctie $s_{p_0}(z) = \nabla_z \ln p_0(z)$ en een positief-definiete reproductiekernel $k(z, z')$ [cite: 41, 42, 43]. De bijbehorende Stein-kernel $u_{p_0}(z, z')$ wordt gedefinieerd via de Langevin Stein-operator $\mathcal{A}_{p_0}$ als [cite: 43]:

$$u_{p_0}(z, z') = s_{p_0}(z)^\top s_{p_0}(z') k(z, z') + s_{p_0}(z)^\top \nabla_{z'} k(z, z') + \nabla_z k(z, z')^\top s_{p_0}(z') + \text{Tr}\left(\nabla_z \nabla_{z'}^\top k(z, z')\right)$$

Hoewel KSD het theoretische voordeel biedt dat de normalisatieconstante van $p_0$ wegvalt [cite: 42, 44], kent KSD voor real-time documentstromen in $d = 256$ twee diskwalificerende beperkingen. Ten eerste vereist het evalueren van $s_{p_0}(z) = \nabla_z \ln p_0(z)$ een expliciet parametrisch dichtheidsmodel op $\mathbb{S}^{255}$, waarbij een Gaussische aanname $s_{p_0}(z) = -\Sigma_0^{-1}(z - \mu_0)$ KSD reduceert tot een verzwakte versie van de Mahalanobis-afstand [cite: 40, 42]. Ten tweede vergt zelfs de versnelde **Nyström KSD** (Kalinke, Szabó & Sriperumbudur, 2025) [cite: 44] $\mathcal{O}(m^2 d)$ operaties voor $m$ ankerpunten wegens het spoor van de Hessiaan $\text{Tr}(\nabla_z \nabla_{z'}^\top k)$, hetgeen de rekentijd ver boven de grens van $0.2\text{ ms}$ drijft [cite: 17, 44].

De tweede kandidaat, de **Maximum Mean Discrepancy (MMD)** op exponentiële vensters via Random Fourier Features (RFF), meet de afstand tussen de gemiddelde inbeddingen van de referentiemaat $\mathbb{P}_0$ en de huidige stroommaat $\mathbb{Q}_t$ in een Reproducing Kernel Hilbert Space (RKHS) $\mathcal{H}_k$ met een karakteristieke Gaussische RBF-kernel $k(z, z') = \exp(-\gamma_k \|z - z'\|_2^2)$ [cite: 44, 45, 46]:

$$\text{MMD}^2(\mathbb{P}_0, \mathbb{Q}_t) = \left\| \mathbb{E}_{Z \sim \mathbb{P}_0}[k(Z, \cdot)] - \mathbb{E}_{Z_t \sim \mathbb{Q}_t}[k(Z_t, \cdot)] \right\|_{\mathcal{H}_k}^2$$

In navolging van Kalinke et al. (2025, *MMD on Exponential Windows for Online Change Detection*) [cite: 44] en gebruikmakend van de stelling van Bochner, kan $k(z, z')$ in $\mathcal{O}(1)$ geheugen worden benaderd via een $D_{\text{rff}}$-dimensionale Random Fourier Feature (RFF)-afbeelding $\phi : \mathbb{R}^{256} \to \mathbb{R}^{D_{\text{rff}}}$ met $D_{\text{rff}} = 64$ [cite: 17]:

$$\phi(z_t) = \sqrt{\frac{2}{D_{\text{rff}}}} \cos\left( W_{\text{rff}} z_t + b_{\text{rff}} \right), \quad W_{\text{rff}} \sim \mathcal{N}(0, 2\gamma_k I_{D_{\text{rff}} \times d}), \quad b_{\text{rff}} \sim \text{Unif}[0, 2\pi]^{D_{\text{rff}}}$$

Door een exponentieel gewogen voortschrijdend gemiddelde (EWMA) $\bar{\phi}_t = (1 - \beta_{\text{rff}})\bar{\phi}_{t-1} + \beta_{\text{rff}}\phi(z_t)$ aan te houden ten opzichte van het gekalibreerde referentiegemiddelde $\bar{\phi}_{\text{ref}}$ [cite: 17], levert de kwadratische norm $D_{\text{MMD}}^2(z_t) = \|\bar{\phi}_t - \bar{\phi}_{\text{ref}}\|_2^2$ een niet-parametrische, hogere-orde momentschatter van de distributieverschuiving in slechts $\mathcal{O}(d \cdot D_{\text{rff}})$ operaties [cite: 17, 44].

De derde kandidaat, de **geregulariseerde Mahalanobis-afstand** tot het pagina-centroïde $\mu_t \in \mathbb{R}^{256}$, voorziet in directe punt-specifieke uitbijterdetectie op document $z_t$—zoals één enkele corrupte PDF of een volledig nieuw web-domein vóórdat het EWMA-venster van MMD is verschoven—en biedt daarmee optimale lokale gevoeligheid [cite: 17, 40]:

$$D_M^2(z_t) = (z_t - \mu_t)^\top (\Sigma_t + \epsilon I_d)^{-1} (z_t - \mu_t)$$

Uit de computationele complexiteitsanalyse volgt hierbij een essentieel onderscheid voor real-time uitvoering [cite: 17]. Een volledige $256 \times 256$ precisie-matrix $P_t = (\Sigma_t + \epsilon I_d)^{-1}$ die online via de Sherman-Morrison rang-1 formule wordt bijgewerkt, vereist $\mathcal{O}(d^2) = 65.536$ vermenigvuldigingen en klokt in empirische benchmarks een gemiddelde rekentijd van $248,49\,\mu\text{s}$ (en een 99e percentiel van $478,31\,\mu\text{s}$), waarmee de harde eis van $< 200\,\mu\text{s}$ ($0,2\text{ ms}$) wordt geschonden [cite: 17]. Doordat MRL-inbeddingen van EmbeddingGemma 2 echter georthogonaliseerde hoofdcomponenten bezitten [cite: 13, 14, 39], bereikt een **diagonale variantie-tracker** $\Sigma_t = \text{diag}(\sigma_{t,1}^2, \dots, \sigma_{t,256}^2)$ gecombineerd met de 64-dimensionale RFF-MMD (die niet-lineaire kruiscorrelaties in de RKHS afvangt) een gecombineerde executietijd van slechts **$35,89\,\mu\text{s}$** (P99: **$74,56\,\mu\text{s}$**) [cite: 17].

### 2.3 Wiskundig Geldige Koppeling van Drift aan de Risicodrempel $\lambda_t$

Het wiskundig geldig koppelen van de gecombineerde ongesuperviseerde drift-statistiek $(D_M(z_t), D_{\text{MMD}}(z_t))$ aan de risicodrempel $\lambda_t$ vóórdat menselijke labels $Y_t$ binnenkomen, zodanig dat de formele risicogaranties van CRC, Conformal PID en CTM behouden blijven, berust op drie analytische pijlers [cite: 3, 4, 11].

#### Pijler 1: RKHS-Lipschitz Risicotransport en Effectieve Budget-Krimp
Zij $\ell(z; \lambda) = \mathbb{E}[L(X, Y; \lambda) \mid Z = z]$ het verwachte conditionele verlies geprojecteerd op de 256d EmbeddingGemma 2 representatie $Z = z$ [cite: 7, 13]. Indien de verliesfunctie $\ell(\cdot; \lambda)$ behoort tot de bol met straal $L_{\mathcal{H}}$ in de RKHS $\mathcal{H}_k$ ($\|\ell(\cdot; \lambda)\|_{\mathcal{H}_k} \le L_{\mathcal{H}}$) en lokaal $L_M$-Lipschitz is onder de geregulariseerde Mahalanobis-metriek op de support van $\mathbb{P}_0$, dan volgt uit de dualiteit van Integral Probability Metrics (IPM) en de Cauchy-Schwarz ongelijkheid in $\mathcal{H}_k$ voor elke verschoven testdistributie $\mathbb{Q}_t$ [cite: 16, 18, 45]:

$$\left| \mathbb{E}_{Z_t \sim \mathbb{Q}_t}[\ell(Z_t; \lambda)] - \mathbb{E}_{Z \sim \mathbb{P}_0}[\ell(Z; \lambda)] \right| \le \min\left( B,\, L_{\mathcal{H}} \cdot \text{MMD}(\mathbb{P}_0, \mathbb{Q}_t) + L_M \cdot \Delta_M(z_t) \right)$$

waarbij $\Delta_M(z_t) = \frac{1}{\sqrt{d}}\left[D_M(z_t) - \sqrt{d}\right]_+$ de genormaliseerde Mahalanobis-excursie boven de chi-kwadraat verwachtingswaarde $\sqrt{d} = 16$ voorstelt [cite: 17, 40]. Om te garanderen dat het onbekende testrisico $\mathbb{E}_{\mathbb{Q}_t}[\ell(Z_t; \lambda_t)] \le \alpha$ blijft vóórdat labels arriveren, moet het empirische referentierisico $\mathbb{E}_{\mathbb{P}_0}[\ell(Z; \lambda_t)]$ niet op $\alpha$, maar op het **drift-gekrompen risicobudget** $\alpha_{\text{eff}}(t)$ worden begrensd [cite: 15, 16]:

$$\alpha_{\text{eff}}(t) = \max\left( \alpha_{\min},\, \alpha - \hat{L}_{\mathcal{H}} D_{\text{MMD}}(z_t) - \hat{L}_M \Delta_M(z_t) \right)$$

Via de empirische inverse risicofunctie (of eerste-orde Taylor-expansie met richtingsafgeleide $|\partial \hat{R}_0 / \partial \lambda| \ge m_{\text{slope}} > 0$ [cite: 15, 16]) vertaalt deze budgetkrimp zich rechtstreeks in een additieve opwaartse drempelverschuiving, oftewel een strengere acceptatiedrempel [cite: 11, 15]:

$$u_t(z_t) = \min\left( u_{\max},\, \kappa_{\text{MMD}} D_{\text{MMD}}(z_t) + \kappa_M \Delta_M(z_t) \right)$$

waarbij $\kappa_{\text{MMD}} = \hat{L}_{\mathcal{H}} / m_{\text{slope}}$ en $\kappa_M = \hat{L}_M / m_{\text{slope}}$ tijdens de offline kalibratiefase worden geschat door de helling van het verlies tegen de Mahalanobis- en MMD-kwantielen te regresseren [cite: 15, 16, 46].

#### Pijler 2: Bounded Scorecasting en Vertraagde Budget-Recursie met Horvitz-Thompson Weging
In de online iteratie van Conformal PID (Angelopoulos et al., 2023; Areces et al., 2025) [cite: 4, 26] en de **Delayed Budget Recursion** (Axiom 2.2, 2025/2026) [cite: 11] fungeert de ongesuperviseerde drift-term $u_t(z_t)$ exact als de $\mathcal{F}_t$-meetbare **Scorecaster (D-term)** [cite: 4, 11]. Omdat in een bandit- of selectieve setting een document met actie $a_t \in \{\text{EXECUTE}, \text{CLARIFY}, \text{ESCALATE}\}$ slechts met een actie-afhankelijke auditwaarschijnlijkheid $\pi(a_t) \in [\pi_{\min}, 1]$ (bijvoorbeeld $\pi(\text{ESCALATE}) = 1$, $\pi(\text{CLARIFY}) = 0.5$, en $\pi(\text{EXECUTE}) = 0.05$ via Bernoulli-steekproeven) van een menselijk ground-truth label $Y_t$ wordt voorzien na vertraging $\tau$, wordt gebruikgemaakt van de zuivere **Horvitz-Thompson Inverse Propensity Weighted (IPW)** risicoproxy op het moment dat het label uit de vertragingswachtrij $\mathcal{Q}$ rijpt ($s = t - \tau$) [cite: 11, 35, 36]:

$$\tilde{\ell}_s = \frac{\mathbb{I}(\text{Audit}_s = 1)}{\pi(a_s)} \ell(X_s, Y_s; \lambda_s)$$

Omdat $\mathbb{E}[\tilde{\ell}_s \mid \mathcal{F}_{s}, X_s, Y_s] = \ell(X_s, Y_s; \lambda_s)$ en $|\tilde{\ell}_s| \le \frac{1}{\pi_{\min}} < \infty$, blijft het verschil $\xi_s = \tilde{\ell}_s - \ell_s$ een zuiver martingaalverschil [cite: 11, 36]. De volledige drift-gekoppelde drempel $\lambda_t$ voor document $X_t$ wordt dan gegeven door [cite: 4, 11, 24]:

$$\begin{aligned}
\lambda_t^{\text{P}} &= \lambda_{t-1}^{\text{P}} + \eta \sum_{s \in \mathcal{M}_t} \left( \tilde{\ell}_s - \alpha \right) \\
E_t &= E_{t-1} + \sum_{s \in \mathcal{M}_t} \left( \tilde{\ell}_s - \alpha \right) \\
\lambda_t &= \text{Proj}_{[\lambda_{\min}, \lambda_{\max}]} \left( \lambda_t^{\text{P}} + r_t(E_t) + u_t(z_t) \right)
\end{aligned}$$

waarbij $\mathcal{M}_t$ de verzameling indices $s$ is waarvan de vertraagde feedback op tijdstap $t$ rijpt [cite: 11]. Op grond van Proposition 2 van Angelopoulos et al. (2023) [cite: 4, 5] en Axiom 2.2 [cite: 11] geldt dat, omdat $u_t(z_t) \in [0, u_{\max}]$ begrensd is en $r_t(E_t)$ een toelaatbare verzadigingsfunctie vormt, de toevoeging van de ongesuperviseerde drift-term $u_t(z_t)$ de lange-termijn dekkingsgarantie niet verstoort ($\left|\frac{1}{T}\sum_{t=1}^T (\tilde{\ell}_t - \alpha)\right| \le \frac{c h(T) + u_{\max} + 1/\pi_{\min}}{T} = o(1)$), terwijl $u_t(z_t)$ op het moment van een onverwachte template-shift ($t = t_0$) onmiddellijk ($\tau = 0$) de drempel $\lambda_{t_0}$ verhoogt zonder op menselijke labels te hoeven wachten [cite: 4, 11, 26].

#### Pijler 3: E-Gated Structural Intervention via de Unsupervised X-CTM
Wanneer de lay-out van een website op $t_0$ dermate radicaal wijzigt dat de gekalibreerde Lipschitz-constanten $\hat{L}_{\mathcal{H}}, \hat{L}_M$ het werkelijke risicoverschil onderschatten, biedt een martingaal-poort uitkomst [cite: 3, 11]. Hiertoe wordt de ongesuperviseerde drift-score $U_t = \kappa_{\text{MMD}} D_{\text{MMD}}(z_t) + \kappa_M \Delta_M(z_t)$ gekoppeld aan een ongesuperviseerde **X-CTM** ($S_t^X$) [cite: 3, 11]. Met behulp van een vast referentie-histogram van $M_{\text{bins}} = 100$ kwantiel-bins van $U$ op de kalibratieset (hetgeen exact $\mathcal{O}(1)$ geheugen kost [cite: 20]), wordt voor elke pagina $z_t$ de conforme p-waarde $p_t^X \in [0, 1]$ bepaald en ingevoerd in de Simple Jumper martingaal $S_t^X$ [cite: 3, 12, 20]. Volgens het **E-Gated Intervention principe (Axiom A3)** [cite: 3, 11] geldt dat zodra $S_t^X \ge 1/\delta_X$, de nulhypothese van covariaat-uitwisselbaarheid met tijdsuniforme zekerheid $1 - \delta_X$ wordt verworpen [cite: 3, 12]. Op dat exacte tijdstip forceert de e-gate een deterministische klem $\lambda_t \leftarrow \lambda_{\max}$, waardoor autonome `EXECUTE`-beslissingen worden geblokkeerd ten gunste van `CLARIFY` en `ESCALATE`, totdat voldoende nieuwe gelabelde voorbeelden zijn verzameld om het referentie-centroïde $\mu_t$ en de kalibratie-bins te herinitialiseren [cite: 3, 11, 20].

---

## 3. Non-Monotone Beslisregels en Harde FAR-Garanties in de ACRE-Beslisruimte

### 3.1 Waarom Niet-Monotone Verliezen Standaard CRC Breken

In de drievoudige ACRE-beslisruimte $\mathcal{A} = \{\text{EXECUTE}, \text{CLARIFY}, \text{ESCALATE}\}$ evalueert de autonome extractor voor elk document $X_t$ een primair extractiemodel dat een kandidaat-extractie $\hat{Y}_t$ en een vertrouwensscore $\hat{p}_t = s(X_t) \in [0, 1]$ oplevert [cite: 10, 40]. Deze score wordt optimaal gedefinieerd als een monotone transformatie van het Neyman-Pearson aannemelijkheidsquotiënt $s(X_t) = p_c(X_t)/p_w(X_t)$ tussen correcte en foutieve feature-dichtheden, aangezien deze ratio volgens het Neyman-Pearson lemma de False Acceptance Rate minimaliseert bij elke gegeven dekkingsgraad [cite: 40]. De routering door de ACRE-beslisruimte wordt gestuurd door een tweedimensionale drempelvector $\theta_t = (\lambda_{1,t}, \lambda_{2,t}) \in \Lambda \subset [0, 1]^2$ met $\lambda_{1,t} \ge \lambda_{2,t}$ [cite: 10]. Bij de actie `EXECUTE` ($\hat{p}_t \ge \lambda_{1,t}$) wordt de primaire extractie $\hat{Y}_t$ direct autonoom weggeschreven naar de productiedatabase [cite: 10]. Bij de actie `CLARIFY` ($\lambda_{2,t} \le \hat{p}_t < \lambda_{1,t}$) bevindt het document zich in het intermediaire review-interval [cite: 10]; een secundaire verificatie-agent—zoals een multimodale Vision-Language Model re-prompt met gerichte visuele bounding-box uitsneden of een deterministische kruisvalidatie-solver—genereert dan een gecorrigeerde extractie $\tilde{Y}_t$ met herziene betrouwbaarheidsscore $\tilde{p}_t$ [cite: 10]. Indien $\tilde{p}_t \ge \lambda_{1,t}^{\text{clar}}$, wordt $\tilde{Y}_t$ alsnog autonoom geaccepteerd, en anders volgt escalatie [cite: 10]. Bij de actie `ESCALATE` ($\hat{p}_t < \lambda_{2,t}$ of $\tilde{p}_t < \lambda_{1,t}^{\text{clar}}$) wordt het document overgedragen aan een menselijke operator, waardoor er geen autonome acceptatie plaatsvindt en het False Acceptance risico op dat document exact nul bedraagt [cite: 10, 15].

http://googleusercontent.com/visual_element_1

Theoretische bewijzen van **Angelopoulos (februari 2026, *Conformal Risk Control for Non-Monotonic Losses*, Philosophical Transactions of the Royal Society A)** [cite: 7, 15, 16] en **Aldirawi, Li & Guo (april 2026, *Conformal Risk Control under Non-Monotone Losses: Theory and Finite-Sample Guarantees*)** [cite: 18, 47] tonen aan dat standaard CRC willekeurig ernstig kan falen zodra de verliesfunctie niet-monotoon is in de regelparameter [cite: 7]. In de ACRE-beslisruimte ontstaat dergelijke niet-monotoniciteit langs twee fundamentele assen [cite: 15, 48].

De eerste bron van niet-monotoniciteit vloeit voort uit de definitie van de conditionele False Acceptance Rate (*Selective Risk* of *Ratio Loss*), waarbij de foutenlast wordt uitgedrukt als het foutpercentage binnen de autonoom geaccepteerde documenten (equivalent aan de False Discovery Rate of het selectieve classificatierisico) [cite: 15, 16, 31]:

$$\text{FAR}_{\text{cond}}(\theta) = \mathbb{P}\left( \hat{Y}_t^{\text{final}} \neq Y_t \,\middle|\, \text{Accepted}(X_t; \theta) \right) = \frac{\mathbb{E}\left[\mathbb{I}\left(\hat{Y}_t^{\text{final}} \neq Y_t \land \text{Accepted}(X_t; \theta)\right)\right]}{\mathbb{E}\left[\mathbb{I}\left(\text{Accepted}(X_t; \theta)\right)\right]}$$

Wanneer de drempel $\lambda_1$ wordt verhoogd, daalt niet alleen de teller (het aantal foutieve acceptaties), maar krimpt gelijktijdig ook de noemer (het totale aantal acceptaties oftewel de dekkingsgraad) [cite: 15, 40]. Zodra het extractiemodel onder een lay-outverschuiving *overconfident* is op een specifiek foutcluster—een bekend verschijnsel van anti-predictieve modelbetrouwbaarheid bij hallucinaties [cite: 9]—neemt de noemer sneller af dan de teller wanneer $\lambda_1$ stijgt [cite: 9, 15]. Hierdoor vertoont de empirische selectieve risicocurve een niet-monotoon zaagtandpatroon met lokale stijgingen en dalingen [cite: 15]. Omdat standaard CRC de *infimum*-drempel $\hat{\lambda} = \inf\{\lambda : \hat{R}_n(\lambda) \le \alpha\}$ selecteert, grijpt het algoritme het eerste lokale dal dat toevallig onder $\alpha$ duikt, waardoor de leave-one-out drempel $\mathcal{A}(\mathcal{D}_{-i})$ kleiner kan zijn dan de volledige-data drempel $\mathcal{A}^*(\mathcal{D}_{1:n+1})$ en de eindige-steekproefgarantie volledig instort [cite: 7, 15].

De tweede bron van niet-monotoniciteit ontstaat door de route-interactie tussen `EXECUTE` en `CLARIFY` [cite: 10, 48]. Wanneer $\lambda_1$ wordt verhoogd terwijl $\lambda_2$ vast blijft, verschuiven documenten met $\hat{p}_t \in [\lambda_1^{\text{oud}}, \lambda_1^{\text{nieuw}})$ van directe `EXECUTE` naar de `CLARIFY`-module [cite: 10]. Indien voor een specifiek document geldt dat de primaire extractie $\hat{Y}_t = Y_t$ feitelijk correct was, maar de secundaire `CLARIFY`-agent (zoals een generatief VLM dat een afwijkend geformatteerde tabel probeert te corrigeren) een hallucinatie introduceert ($\tilde{Y}_t \neq Y_t$) met een hoge secundaire score $\tilde{p}_t \ge \lambda_1^{\text{clar}}$, dan transformeert het verhogen van de drempel $\lambda_1$ een voorheen foutloze executie in een valse acceptatie ($\ell(\lambda_1^{\text{nieuw}}) = 1 > \ell(\lambda_1^{\text{oud}}) = 0$), waarmee het samengestelde verlies zelfs puntsgewijs niet-monotoon is in $\lambda_1$ [cite: 10, 48].

### 3.2 Drie Wiskundige Garantie-Mechanismen voor $\text{FAR} \le \alpha$ in ACRE

Om ondanks deze dubbele niet-monotoniciteit een harde bovengrens $\text{FAR} \le \alpha$ over de drievoudige ACRE-beslisruimte te garanderen, worden drie complementaire wiskundige technieken uit de literatuur van 2025 en 2026 geïntegreerd [cite: 15, 18, 49].

#### 1. Algoritmische $\beta$-Stabiliteit voor Conditionele FAR (Angelopoulos, 2026)
Angelopoulos (2026) bewijst dat de geldigheid van CRC niet afhangt van monotoniciteit als zodanig, maar van **leave-one-out algoritmische stabiliteit** [cite: 7, 15, 16]. Zij $\mathcal{A} : \mathcal{Z}^n \to \Theta$ een permutatie-invariante kalibratie-operator en $\mathcal{A}^* : \mathcal{Z}^{n+1} \to \Theta$ een referentie-orakel op de volledige dataset $\mathcal{D}_{1:n+1}$ inclusief het testpunt [cite: 7]. Het algoritme $\mathcal{A}$ wordt **$\beta$-stabiel** genoemd ten opzichte van $\mathcal{A}^*$ en $\ell$ indien voldaan is aan de ongelijkheid [cite: 7, 16]:

$$\mathbb{E}\left[ \frac{1}{n+1} \sum_{i=1}^{n+1} \Big( \ell(X_i, Y_i; \mathcal{A}(\mathcal{D}_{-i})) - \ell(X_i, Y_i; \mathcal{A}^*(\mathcal{D}_{1:n+1})) \Big) \right] \le \beta$$

Op basis van **Theorema 1 (Angelopoulos, 2026)** [cite: 7, 15] geldt dat indien $\mathcal{A}$ symmetrisch en $\beta$-stabiel is ten opzichte van $\mathcal{A}^*$, de sequentie $\mathcal{D}_{1:n+1}$ uitwisselbaar is, en het orakel $\mathcal{A}^*$ op de volledige data voldoet aan $\mathbb{E}[\ell(X_{n+1}, Y_{n+1}; \mathcal{A}^*(\mathcal{D}_{1:n+1}))] \le \alpha - \beta$, voor elke niet-monotone verliesfunctie en elke parameterdimensie $\theta \in \mathbb{R}^d$ exact de garantie volgt [cite: 7, 15]:

$$\mathbb{E}\left[ \ell(X_{n+1}, Y_{n+1}; \mathcal{A}(\mathcal{D}_{1:n})) \right] \le \alpha$$

Voor het beheersen van de niet-monotone conditionele $\text{FAR}_{\text{cond}}(\theta) \le \alpha$ wordt het breukverlies gelineariseerd naar de stuksgewijs constante selectieve verliesfunctie [cite: 15, 16]:

$$\ell_{\text{sel}}(X_i, Y_i; \theta) = \mathbb{I}\left( \hat{Y}_i^{\text{final}} \neq Y_i \land \text{Accepted}(X_i; \theta) \right) - \alpha \mathbb{I}\left( \text{Accepted}(X_i; \theta) \right) + \alpha$$

Hierbij geldt de equivalentie $\mathbb{E}[\ell_{\text{sel}}(X, Y; \theta)] \le \alpha \iff \mathbb{P}(\hat{Y}^{\text{final}} \neq Y \land \text{Accepted}) \le \alpha \mathbb{P}(\text{Accepted}) \iff \text{FAR}_{\text{cond}}(\theta) \le \alpha$ [cite: 15, 16]. Hoewel $\ell_{\text{sel}}$ niet-monotoon is—correcte punten veroorzaken immers een opwaartse sprong van $+\alpha$ wanneer de drempel hun score passeert, terwijl foutieve punten een neerwaartse sprong van $-(1-\alpha)$ veroorzaken [cite: 15]—heeft elk datapunt hoogstens één omslagpunt en bewijst Angelopoulos (2026) een gesloten, distributievrije stabiliteitsgrens [cite: 15, 16]:

$$\beta_{\text{sel}} = \frac{2 \max\{\alpha, 1-\alpha\} \mathbb{E}[K]}{n+1}$$

waarbij $K$ het maximale aantal geordende drempel-indices voorstelt waarmee de geselecteerde drempel verschuift bij het weglaten van één enkel kalibratiepunt; voor een eendimensionale gesorteerde drempel geldt $K=1$, en voor een tweedimensionaal ACRE-rooster kan $\hat{\beta}$ exact via bootstrap of eindige-grid analyse worden begrensd [cite: 15, 16]. Door het streefniveau in het kalibratie- en PID-algoritme te verlagen naar het stabiliteits-gecorrigeerde doel $\alpha' = \alpha - \beta_{\text{sel}}$, wordt de niet-monotoniciteit van het ratio-verlies volledig geneutraliseerd [cite: 15, 16].

#### 2. Running-Supremum Envelope Monotonisatie en Eindige-Grid Garanties (Aldirawi et al., 2026)
Wanneer $\theta = (\lambda_1, \lambda_2)$ over een eindig gediscretiseerd rooster $\Lambda_m = \{\theta_1, \dots, \theta_m\}$ wordt geoptimaliseerd, bewijzen Aldirawi, Li en Guo (2026) dat het excess-risico van niet-monotone CRC zonder structurele aannames minimax-optimaal wordt begrensd door $\mathcal{O}(\sqrt{\ln(m)/n})$ [cite: 16, 18]. Om in ACRE echter elke eindige-steekproef overschrijding uit te sluiten én de niet-monotone `EXECUTE` $\to$ `CLARIFY` route-interactie te elimineren, wordt een tweedelige structurele monotonisatie toegepast [cite: 34, 49]. Allereerst wordt een conservatieve poort-invariant opgelegd aan de `CLARIFY`-module: een document dat naar `CLARIFY` wordt gerouteerd ($\lambda_{2,t} \le \hat{p}_t < \lambda_{1,t}$) mag uitsluitend autonoom worden geaccepteerd indien zowel de herziene score voldoet aan $\tilde{p}_t \ge \lambda_{1,t}^{\text{clar}} \ge \lambda_{1,t}$ als een kruisconsistentietest $\mathcal{C}(\hat{Y}_t, \tilde{Y}_t) = 1$ (of een onafhankelijke e-waarde $e_t^{\text{clar}} \ge 1/\alpha_{\text{clar}}$) slaagt; zo niet, dan escaleert het document naar `ESCALATE` [cite: 10, 11]. Ten tweede wordt over het parameterpad de **Running-Supremum Envelope Loss** $\tilde{\ell}^+(X_i, Y_i; \lambda_1)$ gedefinieerd [cite: 34, 49]:

$$\tilde{\ell}^+(X_i, Y_i; \lambda_1) = \sup_{\lambda' \in [\lambda_1, 1]} \ell_{\text{ACRE}}(X_i, Y_i; \lambda', \lambda_2)$$

Per definitie is $\tilde{\ell}^+(X_i, Y_i; \lambda_1)$ voor elk document strikt monotoon niet-stijgend in $\lambda_1$, en geldt puntsgewijs dat $\ell_{\text{ACRE}}(X_i, Y_i; \lambda_1, \lambda_2) \le \tilde{\ell}^+(X_i, Y_i; \lambda_1)$ [cite: 34, 49]. Volgens Proposition 1 van Angelopoulos (2026) is standaard CRC toegepast op de gemonotoniseerde enveloppe $\tilde{\ell}^+$ exact **$0$-stabiel** ($\beta = 0$) [cite: 7, 15], waaruit direct volgt:

$$\text{FAR}(\hat{\lambda}_1, \lambda_2) = \mathbb{E}\left[\ell_{\text{ACRE}}(X_{n+1}, Y_{n+1}; \hat{\lambda}_1, \lambda_2)\right] \le \mathbb{E}\left[\tilde{\ell}^+(X_{n+1}, Y_{n+1}; \hat{\lambda}_1)\right] \le \alpha$$

#### 3. Orthogonale Budget-Decompositie van de Drie ACRE-Acties in Online Productie
Voor real-time online controle wordt het totale toegestane False Acceptance budget $\alpha$ orthogonaal opgesplitst in $\alpha = \alpha_{\text{exec}} + \alpha_{\text{clar}}$, bijvoorbeeld door $\alpha_{\text{exec}} = 0.75\alpha$ toe te wijzen aan directe `EXECUTE` en $\alpha_{\text{clar}} = 0.25\alpha$ aan acceptatie na `CLARIFY` [cite: 11, 50]. Binnen deze decompositie wordt de bovenste drempel $\lambda_{1,t}$ (de `EXECUTE`-poort) online bijgeregeld op basis van het inherent monotone directe executieverlies $\ell_{1,t}(\lambda_{1,t}) = \mathbb{I}(\hat{p}_t \ge \lambda_{1,t} \land \hat{Y}_t \neq Y_t)$, of bij conditionele FAR op basis van het $\beta_{\text{sel}}$-gecorrigeerde selectieve verlies $\tilde{\text{err}}_{1,t} = \mathbb{I}(\hat{p}_t \ge \lambda_{1,t} \land \hat{Y}_t \neq Y_t) - (\alpha_{\text{exec}} - \beta_{\text{sel}})\mathbb{I}(\hat{p}_t \ge \lambda_{1,t})$ [cite: 15, 16, 23]. De secundaire drempel $\lambda_{1,t}^{\text{clar}}$ (de `CLARIFY`-acceptatiepoort) wordt analoog geregeld op het monotone post-clarificatie verlies $\ell_{\text{clar}, t}(\lambda_{1,t}^{\text{clar}}) = \mathbb{I}(\lambda_{2,t} \le \hat{p}_t < \lambda_{1,t} \land \tilde{p}_t \ge \lambda_{1,t}^{\text{clar}} \land \tilde{Y}_t \neq Y_t)$ met streefwaarde $\alpha_{\text{clar}}$ en de harde ondergrens $\lambda_{1,t}^{\text{clar}} \ge \lambda_{1,t}$ [cite: 10, 19].

Omdat de actie `ESCALATE` nooit tot een valse acceptatie leidt ($\ell_{\text{esc}} \equiv 0$), heeft de onderste drempel $\lambda_{2,t}$ (de scheidslijn tussen `CLARIFY` en directe `ESCALATE`) onder deze orthogonale decompositie geen enkel nadelig effect op de bovengrens $\text{FAR} \le \alpha_{\text{exec}} + \alpha_{\text{clar}} = \alpha$ [cite: 15, 50]. Hierdoor kan $\lambda_{2,t}$ volledig vrij worden geoptimaliseerd om de operationele verwerkingskosten te minimaliseren [cite: 10]. Zij $c_{\text{clar}}$ de rekenkost van een secundaire VLM/CLARIFY-aanroep en $c_{\text{esc}}$ ($c_{\text{esc}} \gg c_{\text{clar}}$) de kost van menselijke escalatie [cite: 10]. Een document in de twijfelzone ($\hat{p}_t < \lambda_{1,t}$) levert enkel kostenvoordeel op in `CLARIFY` indien de verwachte kans op succesvolle opheldering $q_{\text{resolve}}(\hat{p}_t) = \mathbb{P}(\tilde{p}_t \ge \lambda_{1,t}^{\text{clar}} \mid \hat{p}_t)$ voldoet aan $c_{\text{clar}} + (1 - q_{\text{resolve}}(\hat{p}_t)) c_{\text{esc}} \le c_{\text{esc}} \iff q_{\text{resolve}}(\hat{p}_t) \ge \frac{c_{\text{clar}}}{c_{\text{esc}}}$ [cite: 10]. De onderste drempel volgt derhalve een onafhankelijke Conformal P-recursie op het resolutierendement [cite: 5, 10]:

$$\lambda_{2, t+1} = \min\left( \lambda_{1, t+1},\, \max\left( 0,\, \lambda_{2, t} + \eta_2 \left( \frac{c_{\text{clar}}}{c_{\text{esc}}} - \mathbb{I}(\tilde{p}_t \ge \lambda_{1,t}^{\text{clar}}) \right) \mathbb{I}(\lambda_{2,t} \le \hat{p}_t < \lambda_{1,t}) \right) \right)$$

| ACRE-Beslisparameter | Gekoppelde Actie-Overgang | Primair Doel & Verliesfunctie | Monotoniciteits- & Stabiliteitsmechanisme |
| :--- | :--- | :--- | :--- |
| **$\lambda_{1,t} \in [0, 1]$** | $\text{EXECUTE}$ vs. $\{\text{CLARIFY}, \text{ESCALATE}\}$ | Harde FAR-beheersing op directe executie ($\alpha_{\text{exec}}$) | Monotoon voor marginale FAR; $\beta_{\text{sel}} = \frac{2\max(\alpha, 1-\alpha)}{n+1}$ correctie voor conditionele FAR [cite: 15, 16] |
| **$\lambda_{1,t}^{\text{clar}} \in [\lambda_{1,t}, 1]$** | $\text{CLARIFY} \to \text{EXECUTE}$ vs. $\text{ESCALATE}$ | Harde FAR-beheersing op herstelde extracties ($\alpha_{\text{clar}}$) | Running-Supremum Envelope $\tilde{\ell}^+$ + invariant $\lambda_{1,t}^{\text{clar}} \ge \lambda_{1,t}$ garandeert $\beta = 0$ [cite: 15, 34, 49] |
| **$\lambda_{2,t} \in [0, \lambda_{1,t}]$** | $\text{CLARIFY}$ vs. Directe $\text{ESCALATE}$ | Kosten-optimalisatie: vermijd nutteloze `CLARIFY`-aanroepen als $q_{\text{resolve}} < c_{\text{clar}}/c_{\text{esc}}$ [cite: 10] | Ontkoppeld van FAR; kan vrij adapteren zonder $\text{FAR} \le \alpha_{\text{exec}} + \alpha_{\text{clar}} = \alpha$ te schenden [cite: 10, 50] |

---

## 4. Formele Online Update-Regel met $\mathcal{O}(1)$ Geheugen en $< 0.2\text{ ms}$ Rekentijd

### 4.1 Geheugenarchitectuur: De Vaste Toestandsvector $\mathcal{S}_t$ ($\mathcal{O}(1)$ Ruimte)

Om een strikte $\mathcal{O}(1)$ geheugencomplexiteit te garanderen—volledig onafhankelijk van het aantal verwerkte documenten $t \to \infty$—mag het algoritme geen groeiende historische kalibratievensters van documenten of scores opslaan [cite: 17, 25]. De volledige toestand van de controller op tijdstap $t$ wordt vastgelegd door de tupel $\mathcal{S}_t = \left(\mu_t, \sigma_t^2, \bar{\phi}_t, \theta_t^{\text{P}}, E_t, \mathbf{c}_t^X, \mathcal{Q}_t\right)$, geprealloceerd in aaneengesloten 32-bit floating-point (`float32`) geheugenbuffers die volledig binnen de L1/L2 CPU-cache van één enkele processor-core passen [cite: 17].

De geheugenallocatie van $\mathcal{S}_t$ is opgebouwd uit vijf compacte datastructuren [cite: 11, 12, 17]. Voor de diagonale Mahalanobis-toestand ($d = 256$) worden het lopende referentie-centroïde $\mu_t \in \mathbb{R}^{256}$ ($1.024\text{ bytes}$) en de diagonale variantievector $\sigma_t^2 \in \mathbb{R}_+^{256}$ ($1.024\text{ bytes}$) bijgehouden [cite: 17]. Voor de RFF-MMD-toestand ($D_{\text{rff}} = 64$) omvat het geheugen de bevroren random projectiematrix $W_{\text{rff}} \in \mathbb{R}^{64 \times 256}$ ($65.536\text{ bytes}$), de fasevector $b_{\text{rff}} \in \mathbb{R}^{64}$ ($256\text{ bytes}$), de referentie-inbedding $\bar{\phi}_{\text{ref}} \in \mathbb{R}^{64}$ ($256\text{ bytes}$) en de lopende EWMA-inbedding $\bar{\phi}_t \in \mathbb{R}^{64}$ ($256\text{ bytes}$) [cite: 17]. De X-CTM martingaal-toestand ($|\mathcal{E}| = 5$, $M_{\text{bins}} = 100$) bestaat uit de bevroren kwantiel-drempelvector $q_{\text{hist}} \in \mathbb{R}^{100}$ ($400\text{ bytes}$) voor directe $\mathcal{O}(\ln M_{\text{bins}})$ p-waarde opzoeking, de log-gewichten van de Simple Jumper Markov-keten $\mathbf{c}_t^X \in \mathbb{R}^5$ ($20\text{ bytes}$) en het log-kapitaal $\ln S_t^X \in \mathbb{R}$ ($4\text{ bytes}$) [cite: 3, 12, 20]. Daarnaast vergt de Conformal PID- en ACRE-drempeltoestand slechts zes scalaire waarden ($24\text{ bytes}$): de proportionele basistoestanden $\lambda_{1,t}^{\text{P}}, \lambda_{1,t}^{\text{clar, P}}, \lambda_{2,t} \in \mathbb{R}$, de cumulatieve foutintegratoren $E_{1,t}, E_{\text{clar}, t} \in \mathbb{R}$, en de lopende tijdsteller $t_{\text{eff}} \in \mathbb{N}$ [cite: 4, 25]. Tot slot wordt een circulaire ringbuffer $\mathcal{Q}_t$ met vaste capaciteit $H_{\max} = 256$ ($1.024\text{ bytes}$) gereserveerd voor documenten die op vertraagde audit-feedback wachten [cite: 11, 35]. De totale geheugenvoetafdruk bedraagt hiermee exact **$69.824\text{ bytes}$ ($\approx 68,2\text{ KB}$)** en groeit met **$0\text{ bytes}$** per verwerkt document ($\mathcal{O}(1)$) [cite: 17].

http://googleusercontent.com/visual_element_2

### 4.2 De Exacte $\mathcal{O}(1)$ Online Update-Regel per Document

Voor elk nieuw document $X_t$ met $\ell_2$-genormaliseerde 256d EmbeddingGemma 2 vector $z_t \in \mathbb{R}^{256}$, primaire modelvoorspelling $(\hat{Y}_t, \hat{p}_t)$ en eventueel uit de wachtrij $\mathcal{Q}_t$ gerijpte feedback-observaties $\mathcal{M}_t$, doorloopt de controller in vijf deterministische stappen de onderstaande gesloten-vorm vergelijkingen [cite: 4, 11, 12, 17].

#### Stap 1: Verwerking van Gerijpte Bandit-Feedback en Conformal PI-Update ($\mathcal{O}(1)$ scalair)
Voor elke gerijpte audit-observatie $s \in \mathcal{M}_t$ met geobserveerd label $Y_s$, actie $a_s$ en audit-kans $\pi(a_s)$, worden de Horvitz-Thompson gecorrigeerde selectieve foutresiduen berekend (met $\alpha'_1 = \alpha_{\text{exec}} - \beta_{\text{sel}, 1}$ en $\alpha'_{\text{clar}} = \alpha_{\text{clar}} - \beta_{\text{sel, clar}}$ conform Sectie 3.2) [cite: 11, 15, 16]:

$$\begin{aligned}
\tilde{\delta}_{1, s} &= \frac{\mathbb{I}(\text{Audit}_s = 1)}{\pi(a_s)} \Big( \mathbb{I}(\hat{p}_s \ge \lambda_{1,s} \land \hat{Y}_s \neq Y_s) - \alpha'_1 \mathbb{I}(\hat{p}_s \ge \lambda_{1,s}) \Big) \\
\tilde{\delta}_{\text{clar}, s} &= \frac{\mathbb{I}(\text{Audit}_s = 1)}{\pi(a_s)} \Big( \mathbb{I}(\lambda_{2,s} \le \hat{p}_s < \lambda_{1,s} \land \tilde{p}_s \ge \lambda_{1,s}^{\text{clar}} \land \tilde{Y}_s \neq Y_s) - \alpha'_{\text{clar}} \mathbb{I}(\lambda_{2,s} \le \hat{p}_s < \lambda_{1,s} \land \tilde{p}_s \ge \lambda_{1,s}^{\text{clar}}) \Big)
\end{aligned}$$

Vervolgens worden de proportionele drempels, de foutintegratoren en de niet-lineaire tangens-integratie bijgewerkt (met $t_{\text{eff}} \leftarrow t_{\text{eff}} + 1$) [cite: 4, 24, 25]:

$$\begin{aligned}
\lambda_{k, t}^{\text{P}} &= \lambda_{k, t-1}^{\text{P}} + \eta_k \sum_{s \in \mathcal{M}_t} \tilde{\delta}_{k, s}, \quad E_{k, t} = E_{k, t-1} + \sum_{s \in \mathcal{M}_t} \tilde{\delta}_{k, s} \quad \text{voor } k \in \{1, \text{clar}\} \\
r_{k, t}(E_{k, t}) &= K_{I, k} \tan\left( \text{clip}\left( \frac{E_{k, t} \ln(t_{\text{eff}} + 1)}{C_{\text{sat}} (t_{\text{eff}} + 1)},\, -\frac{\pi}{2} + \varepsilon,\, \frac{\pi}{2} - \varepsilon \right) \right)
\end{aligned}$$

#### Stap 2: Diagonale Geregulariseerde Mahalanobis & 64d RFF-MMD Berekening ($\mathcal{O}(d \cdot D_{\text{rff}})$)
Het algoritme berekent het verschilvector-residu $\mathbf{d}_t = z_t - \mu_{t-1} \in \mathbb{R}^{256}$, de gekwadrateerde diagonale Mahalanobis-afstand $D_M^2(z_t)$, en de 64-dimensionale RFF-projectie $\phi_t \in \mathbb{R}^{64}$ vóórdat de lopende statistieken worden aangepast [cite: 17]:

$$\begin{aligned}
D_M(z_t) &= \sqrt{ \sum_{j=1}^{256} \frac{(z_{t, j} - \mu_{t-1, j})^2}{\sigma_{t-1, j}^2 + \epsilon_{\text{reg}}} }, \quad \Delta_M(z_t) = \frac{1}{16} \left[ D_M(z_t) - 16 \right]_+ \\
\phi_t &= \sqrt{\frac{2}{64}} \cos\left( W_{\text{rff}} z_t + b_{\text{rff}} \right), \quad \bar{\phi}_t = (1 - \beta_{\text{rff}}) \bar{\phi}_{t-1} + \beta_{\text{rff}} \phi_t \\
D_{\text{MMD}}(z_t) &= \left\| \bar{\phi}_t - \bar{\phi}_{\text{ref}} \right\|_2 = \sqrt{ \sum_{m=1}^{64} (\bar{\phi}_{t, m} - \bar{\phi}_{\text{ref}, m})^2 }
\end{aligned}$$

Daarna worden het pagina-centroïde en de diagonale variantie bijgewerkt met een kleine adaptatieratio $\beta_M \in [0, 0.01]$, uitsluitend indien pagina $X_t$ geen X-CTM alarm triggert, om vervuiling (*poisoning*) van het referentie-centroïde tijdens een template-shift te voorkomen [cite: 3, 17]:

$$\mu_t = \mu_{t-1} + \beta_M \mathbf{d}_t, \quad \sigma_t^2 = (1 - \beta_M) \sigma_{t-1}^2 + \beta_M (\mathbf{d}_t \odot \mathbf{d}_t)$$

#### Stap 3: Log-Space X-CTM Martingaal Update en Ville Alarm-Toetsing ($\mathcal{O}(|\mathcal{E}| + \ln M_{\text{bins}})$)
De gecombineerde ongesuperviseerde drift-score $U_t = \kappa_{\text{MMD}} D_{\text{MMD}}(z_t) + \kappa_M \Delta_M(z_t)$ wordt via een binaire zoekopdracht in het gesorteerde referentie-array $q_{\text{hist}} \in \mathbb{R}^{100}$ omgezet naar de rangorde $r_{\text{bin}} \in \{0, \dots, 100\}$, waaruit de gerandomiseerde conforme p-waarde $p_t^X = \frac{100 - r_{\text{bin}} + u_t}{101}$ volgt [cite: 8, 12, 20]. Vervolgens wordt de Simple Jumper martingaal in log-ruimte bijgewerkt over $\epsilon \in \mathcal{E} = \{-1, -0.5, 0, 0.5, 1\}$ [cite: 3, 12]:

$$\begin{aligned}
\tilde{c}_{t, \epsilon}^X &= \ln\left( (1 - J) \exp(c_{t-1, \epsilon}^X - \ln S_{t-1}^X) + \frac{J}{5} \right) + \ln S_{t-1}^X + \ln\left( 1 + \epsilon (p_t^X - 0.5) \right) \\
\ln S_t^X &= \text{LogSumExp}_{\epsilon \in \mathcal{E}}\left( \tilde{c}_{t, \epsilon}^X \right)
\end{aligned}$$

#### Stap 4: Drift-Gekoppelde Drempelsynthese en E-Gated Interventie ($\mathcal{O}(1)$)
De begrensde voorwaartse drift-modulatie $u_t(z_t) = \min(u_{\max}, U_t)$ wordt gecombineerd met de proportionele en integrerende termen om de operationele ACRE-drempels samen te stellen, waarbij de e-gate ($\ln S_t^X \ge \ln(1/\delta_X)$) als harde veiligheidsklem fungeert [cite: 4, 11, 12]:

$$\begin{aligned}
\lambda_{1, t} &= \begin{cases} 1.0 & \text{als } \ln S_t^X \ge \ln(1/\delta_X) \quad \text{(Ville Changepoint Alarm)} \\ \text{clip}_{[0, 1]}\left( \lambda_{1, t}^{\text{P}} + r_{1, t}(E_{1, t}) + u_t(z_t) \right) & \text{anders} \end{cases} \\
\lambda_{1, t}^{\text{clar}} &= \max\left( \lambda_{1, t},\, \text{clip}_{[0, 1]}\left( \lambda_{\text{clar}, t}^{\text{P}} + r_{\text{clar}, t}(E_{\text{clar}, t}) + u_t(z_t) \right) \right)
\end{aligned}$$

#### Stap 5: Tripartiete ACRE-Beslisregel ($\mathcal{O}(1)$)
Tot slot wordt het document $X_t$ deterministisch gerouteerd volgens de drempelhiërarchie [cite: 10]:

$$a_t(X_t) = \begin{cases}
\text{EXECUTE}(\hat{Y}_t) & \text{als } \hat{p}_t \ge \lambda_{1, t} \\
\text{EXECUTE}(\tilde{Y}_t) & \text{als } \lambda_{2, t} \le \hat{p}_t < \lambda_{1, t} \text{ en } \tilde{p}_t \ge \lambda_{1, t}^{\text{clar}} \text{ en } \mathcal{C}(\hat{Y}_t, \tilde{Y}_t) = 1 \\
\text{ESCALATE} & \text{anders (d.w.z. } \hat{p}_t < \lambda_{2, t} \text{ of CLARIFY faalt)}
\end{cases}$$

### 4.3 Verificatie van Rekencomplexiteit en Latentiebudget ($< 200\,\mu\text{s}$)

De exacte operatietelling per document bevestigt dat deze architectuur ruimschoots binnen het opgelegde latentieplafond van $0,2\text{ ms}$ ($200\,\mu\text{s}$) blijft [cite: 17]:

| Algoritmische Substap | Wiskundige Operatie | Dimensies | Exact Aantal FLOPs | Geheugen-Toegang | Empirische Tijd ($\mu\text{s}$) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Gerijpte Conformal PID Update** | Horvitz-Thompson residu, P-stap & $\tan(\cdot)$ integrator | Scalair ($k \in \{1, 2\}$) | $\sim 45\text{ FLOPs}$ | $24\text{ B}$ (Registers) | $1,12\,\mu\text{s}$ [cite: 17] |
| **2a. Diagonale Mahalanobis** | $\mathbf{d}_t = z_t - \mu_{t-1}$, $\sum d_{t,j}^2 / (\sigma_j^2 + \epsilon)$, EWMA $\mu_t, \sigma_t^2$ | $d = 256$ | $1.792\text{ FLOPs}$ | $2,0\text{ KB}$ (L1 Cache) | $6,45\,\mu\text{s}$ [cite: 17] |
| **2b. 64d RFF-MMD Update** | Matrix-vector product $W_{\text{rff}} z_t + b_{\text{rff}}$, $\cos(\cdot)$, EWMA & norm | $64 \times 256$ | $33.152\text{ FLOPs}$ ($16.384\text{ FMA}$) | $66,3\text{ KB}$ (L1/L2 Cache) | $26,80\,\mu\text{s}$ [cite: 17] |
| **3. Log-Space X-CTM Update** | Binaire zoekopdracht ($\log_2 100 \approx 7$) + 5-punts `LogSumExp` | $M=100, |\mathcal{E}|=5$ | $\sim 60\text{ FLOPs}$ | $424\text{ B}$ (L1 Cache) | $1,10\,\mu\text{s}$ [cite: 12, 17] |
| **4 & 5. Drempelsynthese & ACRE** | Optelling $u_t(z_t)$, clipping en drievoudige poortvergelijking | Scalair | $\sim 20\text{ FLOPs}$ | Registers | $0,42\,\mu\text{s}$ [cite: 17] |
| **Totaal per Document** | **Volledige Gesloten-Lus Update** | **$d=256, D_{\text{rff}}=64$** | **$35.069\text{ FLOPs}$ ($\sim 16,6\text{k FMA}$)** | **$68,2\text{ KB}$ ($\mathcal{O}(1)$)** | **$35,89\,\mu\text{s}$ (P99: $74,56\,\mu\text{s}$)** [cite: 17] |

---

## 5. Synthese en Architecturale Conclusies

Het ontwerpen van een fouttolerante autonome document-extractor onder niet-stationaire distributieverschuivingen vereist dat drie klassieke aannames van standaard Conformal Prediction gelijktijdig worden vervangen: uitwisselbaarheid van de datastroom, directe beschikbaarheid van ground-truth labels en monotoniciteit van het selectieve risico [cite: 6, 7, 35]. Waar Adaptive Conformal Inference (ACI) bij plotselinge template-shifts gevangen zit in een fundamentele afweging tussen een herstelvertraging van $\mathcal{O}(\Delta\alpha^*/\gamma)$ documenten en het genereren van gedegenereerde oneindige voorspellingsverzamelingen, elimineert Conformal PID via de niet-lineaire tangens-integrator zowel stationaire tracking-bias bij geleidelijke drift als het risico op oneindige sets [cite: 4, 5, 6]. Door hier een log-space Conformal Test Martingale ($S_t^X$) parallel aan te schakelen, verkrijgt het systeem een tijdsuniforme Ville-garantie ($\mathbb{P}_{\mathcal{H}_0}(\exists t : S_t^X \ge 1/\delta_X) \le \delta_X$) die bij een abrupte lay-outwijziging onmiddellijk autonoom ingrijpt en de drempel vergrendelt [cite: 3, 11, 12].

Om daarnaast de blinde vlek van vertraagde bandit-feedback ($\tau \ge 1$) te overbruggen—waarbij reactieve conforme regelaars een foutdegradatie evenredig met $\tau$ vertonen [cite: 24, 35]—wordt de 256-dimensionale MRL-inbedding van EmbeddingGemma 2 [cite: 13, 14] geëvalueerd met een hybride combinatie van de diagonale geregulariseerde Mahalanobis-afstand en een 64-dimensionale Random Fourier Feature MMD op exponentiële vensters [cite: 17, 44]. Door deze ongesuperviseerde drift-metriek als begrensde voorwaartse scorecaster $u_t(z_t) \in [0, u_{\max}]$ in de Conformal PID-recursie te injecteren, anticipeert de drempel $\lambda_t$ op tijdstip $t$ ($\tau = 0$) op zowel punt-specifieke uitbijters als distributieverschuivingen zonder de asymptotische en eindige-steekproef dekkingsgaranties te schenden [cite: 4, 11, 26].

Binnen de drievoudige ACRE-beslisruimte $\{\text{EXECUTE}, \text{CLARIFY}, \text{ESCALATE}\}$ wordt het niet-monotone zaagtandgedrag van de conditionele False Acceptance Rate exact gecorrigeerd op basis van de algoritmische stabiliteitsstelling van Angelopoulos (2026) [cite: 7, 15] en de eindige-grid theorie van Aldirawi et al. (2026) [cite: 18]. Het verlagen van het streefniveau met de leave-one-out stabiliteitsmarge $\beta_{\text{sel}} = \frac{2\max(\alpha, 1-\alpha)\mathbb{E}[K]}{n+1}$, gecombineerd met de Running-Supremum Envelope en de poort-invariant $\lambda_{1,t}^{\text{clar}} \ge \lambda_{1,t} \ge \lambda_{2,t}$, waarborgt een harde bovengrens $\text{FAR} \le \alpha$ terwijl de onderste drempel $\lambda_{2,t}$ vrij het kostenevenwicht tussen `CLARIFY` en `ESCALATE` optimaliseert [cite: 10, 15, 34, 49]. In de 256-dimensionale representatieruimte doorbreekt een klassieke $\mathcal{O}(d^2)$ Sherman-Morrison covariantie-update met $248,49\,\mu\text{s}$ gemiddelde rekentijd (en $478,31\,\mu\text{s}$ P99) de harde latentie-eis van $0,2\text{ ms}$ [cite: 17]. De afgeleide diagonale Mahalanobis + 64d RFF-MMD + Conformal PID architectuur vergt daarentegen slechts $68,2\text{ KB}$ vast geheugen ($\mathcal{O}(1)$) en voltooit de volledige drempelupdate en ACRE-routering in gemiddeld **$35,89\,\mu\text{s}$** ($74,56\,\mu\text{s}$ P99) [cite: 17].