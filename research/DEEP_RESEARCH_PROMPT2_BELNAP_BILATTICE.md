# Paraconsistente Vierwaardige Logica en Gepolariseerde Representatieruimten voor Feitenverificatie en RAG-Hallucinatiedetectie

## 1. Wiskundige Isomorfie en Opheffing van Scalaire Degeneratie

### 1.1 De Topologische en Algebraïsche Degeneratie van Scalaire en Simplex-Projecties

Standaard neurale architecturen voor informatie-opvraging (*retrieval*) en feitenverificatie (*Natural Language Inference*, NLI) vertonen een fundamentele wiskundige informatieflessenhals wanneer zij worden geconfronteerd met onvolledige of onderling tegenstrijdige bronnen. In een klassieke bi-encoder architectuur worden zowel een te verifiëren bewering (claim) $u \in \mathbb{R}^d$ als een opgevraagd bronfragment (passage) $v \in \mathbb{R}^d$ afgebeeld op de eenheidssfeer $\mathbb{S}^{d-1} \subset \mathbb{R}^d$, waarna hun semantische relatie wordt geprojecteerd op een eendimensionale scalair via het standaardinproduct of de cosinus-similariteit:

$$s(u, v) = \frac{\langle u, v \rangle}{\|u\|_2 \|v\|_2} \in [-1, 1]$$

Vanuit het oogpunt van de differentiaaltopologie en de lineaire algebra induceert deze afbeelding $s: \mathbb{S}^{d-1} \times \mathbb{S}^{d-1} \to [-1, 1]$ een ernstige **vezel-collaps (*fibre collision*)** op de nul-vezel $s^{-1}(0)$. Indien een bronfragment $v_{\text{irr}}$ geen enkele inhoudelijke relatie heeft met de claim $u$ (een epistemische leemte of *truth-value gap*), zijn de vectoren orthogonaal ($\langle u, v_{\text{irr}} \rangle = 0$). Indien een samengesteld bronfragment of geaggregeerde context $v_{\text{conflict}} = v^+ + v^-$ echter bestaat uit de superpositie van krachtig ondersteunend bewijs $v^+$ (waarvoor $\langle u, v^+ \rangle = +\gamma \gg 0$) en even krachtig weerleggend bewijs $v^-$ (waarvoor $\langle u, v^- \rangle = -\gamma \ll 0$), dwingt de bilineariteit van het standaard inproduct af dat deze tegengestelde bewijzen elkaar algebraïsch uitdoven:

$$\langle u, v_{\text{conflict}} \rangle = \langle u, v^+ + v^- \rangle = \langle u, v^+ \rangle + \langle u, v^- \rangle = +\gamma - \gamma = 0$$

Hierdoor vallen de toestand van volledige onwetendheid ($\bot$) en de toestand van hevige epistemische contradictie ($\top$, *truth-value glut*) ononderscheidbaar samen op hetzelfde scalaire punt $0$.

Deze degeneratie wordt **niet** opgelost door over te stappen op een standaard drieweg-classificatiehoofd met een softmax-uitvoerlaag over de klassen *Entailment* ($T$), *Neutral* ($N$) en *Contradiction* ($F$). Een softmax-genormaliseerd hoofd projecteert de logische relatie op de tweedimensionale waarschijnlijkheidssimplex:

$$\Delta^2 = \{(T, N, F) \in [0, 1]^3 \mid T + N + F = 1\}$$

Omdat $N \ge 0$, legt de simplex-identiteit aan elke afzonderlijke modelaanroep de onontkoombare lineaire bovengrens op dat $T + F = 1 - N \le 1$. Het paraconsistente conflictregime waarin zowel substantiële steun als substantiële weerlegging gelijktijdig aanwezig zijn ($T + F > 1$), is daardoor wiskundig onbereikbaar binnen één enkele softmax-genormaliseerde evaluatie. Zelfs wanneer een softmax-hoofd op een tegenstrijdige invoer de vector $(T, N, F) = (0.45, 0.10, 0.45)$ produceert, drukt dit slechts een posterieure verdeling uit over drie onderling uitsluitende hypothesen — namelijk dat het model twijfelt tussen exclusieve waarheid of exclusieve onwaarheid — en niet het gelijktijdige bestaan van zowel steun als weerlegging. In Retrieval-Augmented Generation (RAG) leidt deze meetruimte-beperking ertoe dat systemen op basis van scalaire onzekerheid in $82\%$ tot $99\%$ van de gevallen met tegenstrijdig bewijs onterecht een stellig antwoord genereren (*over-answering*), terwijl prompt-gebaseerde generatoren in $47\%$ tot $70\%$ van de gevallen falen. Het expliciet ontkoppelen van de bewijsgraden in onafhankelijke coördinaten dringt dit foutpercentage terug naar $9\%$ tot $22\%$.

---

### 1.2 Formele Structuur van de Belnap-Dunn Bilattice en het Eenheidsvierkant

Om de degeneratie van zowel het inproduct als de waarschijnlijkheidssimplex wiskundig zuiver op te heffen, moet de neurale representatieruimte homomorf of isomorf worden afgebeeld op de paraconsistente vierwaardige logica van Belnap en Dunn (*First-Degree Entailment*, FDE). In zijn discrete vorm bestaat de Belnap-Dunn bilattice uit vier epistemische informatie-toestanden:

$$\mathcal{FOUR} = \{t \text{ (True)}, f \text{ (False)}, \top \text{ (Both/Conflict)}, \bot \text{ (Neither/Unknown)}\}$$

De cruciale axiomatische stap van Belnap en Dunn is dat positief bewijs vóór een propositie ($v^+$) en negatief bewijs tégen een propositie ($v^-$) volledig onafhankelijk van elkaar worden geregistreerd.

In een continue, differentieerbare setting wordt $\mathcal{FOUR}$ ingebed in de rechthoekige geïnterlinieerde bilattice (*rectangular interlaced bilattice*) $\mathcal{B} = ([0, 1]^2, \le_t, \le_k)$, zoals geformaliseerd door Ginsberg en Fitting. Elk geordend paar $(t, f) \in [0, 1]^2$ codeert in de eerste coördinaat $t \in [0, 1]$ de graad van bevestiging en in de tweede coördinaat $f \in [0, 1]$ de graad van weerlegging. De vier discrete elementen van $\mathcal{FOUR}$ vormen exact de vier extreme hoekpunten van het eenheidsvierkant $[0, 1]^2$:
* $\bot = (0, 0)$ (Neither / Unknown)
* $t = (1, 0)$ (True)
* $f = (0, 1)$ (False)
* $\top = (1, 1)$ (Both / Conflict)

Op deze ruimte zijn twee onderling orthogonale partiële ordeningen gedefinieerd, die elk een volledige tralie (*complete lattice*) vormen:
1. **De waarheidsordening ($\le_t$, *truth lattice*):** rangschikt toestanden naar de mate waarin een propositie als waar kan worden beschouwd (toename van bewijs vóór en gelijktijdige afname van bewijs tégen):
   $$(t_1, f_1) \le_t (t_2, f_2) \iff t_1 \le t_2 \land f_1 \ge f_2$$
2. **De kennis- of informatieordening ($\le_k$, *knowledge lattice*):** rangschikt toestanden naar de totale hoeveelheid beschikbare bewijslast, ongeacht de polariteit van dat bewijs:
   $$(t_1, f_1) \le_k (t_2, f_2) \iff t_1 \le t_2 \land f_1 \le f_2$$

---

### 1.3 Wiskundige Analyse van Kandidaat-Architecturen

Om een bi-encoder representatie van claim $u \in \mathbb{R}^d$ en bronfragment $v \in \mathbb{R}^d$ zonder informatieverlies af te beelden op $\mathcal{B} = ([0, 1]^2, \le_t, \le_k)$, worden vier primaire geometrische en algebraïsche architecturen vergeleken:

1. **Dual-Cone Embeddings (Euclidische, Hyperbolische en Sector-Kegels):** Verenigt een positieve implicatiekegel $C^+(u)$ en een duale refutatiekegel $C^-(u)$ in de Poincaré-bal $\mathbb{D}^d$. Hoewel dit de scalaire degeneratie opheft, lijdt het aan het $\varepsilon$-gat-probleem rond de oorsprong ($\|x\|_2 \le K$) en vereist het Riemanniaanse optimalisatie (RSGD), wat de lineaire vectorruimte-structuur verbreekt die nodig is voor zero-shot orthogonale Gram-Schmidt de-projecties.
2. **Box Embeddings (Bipolaire Hyperrechthoeken):** Parametriseert concepten als as-parallelle hyperrechthoeken $\text{Box}(u) \subset \mathbb{R}^d$. As-parallelle boxen zijn echter afhankelijk van het gekozen coördinatenstelsel: een orthogonale rotatie of Gram-Schmidt de-projectie transformeert een box in een gekantelde parallellepipedum waarvan het doorsnedevolume niet langer in $\mathcal{O}(d)$ gesloten vorm te berekenen is.
3. **Complex en Hyperbolic Product Embeddings:** Het Hermitische inproduct $z_u^H z_v = \text{Re}(z_u^H z_v) + i\,\text{Im}(z_u^H z_v)$ splitst zich in een symmetrisch reëel deel en een strikt scheef-symmetrisch imaginair deel ($\text{Im}(z_u^H z_u) = 0$). Omdat zowel bevestiging als weerlegging in natuurlijke taal asymmetrische maar niet zuiver antisymmetrische relaties zijn, kan een ongewijzigd Hermitisch inproduct $[0, 1]^2$ niet vrij overspannen.
4. **Gepolariseerde Bilineaire Projecties (Optimaal):** Twee onafhankelijke, niet-symmetrische bilineaire operatoren $W^+, W^- \in \mathbb{R}^{d \times d}$ beelden de interactie tussen $u \in \mathbb{R}^d$ en $v \in \mathbb{R}^d$ rechtstreeks af op $\mathcal{B} = ([0, 1]^2, \le_t, \le_k)$ via twee ontkoppelde sigmoïde-functies:
   $$t(u, v) = \sigma\!\left(\frac{u^\top W^+ v + b^+}{\tau^+}\right) \in (0, 1), \qquad f(u, v) = \sigma\!\left(\frac{u^\top W^- v + b^-}{\tau^-}\right) \in (0, 1)$$
   Elke matrix $W^\pm$ laat een unieke Cartesische decompositie toe in een symmetrisch deel $S^\pm = \frac{1}{2}(W^\pm + (W^\pm)^\top)$ (domein-affiniteit) en een scheef-symmetrisch deel $A^\pm = \frac{1}{2}(W^\pm - (W^\pm)^\top)$ (richting van logische implicatie $v \models u$ vs. $u \models v$). Bovendien is de vorm gesloten onder elke lineaire de-projector $P \in \mathbb{R}^{d \times d}$: $(Pu)^\top W^\pm (Pv) = u^\top (P^\top W^\pm P) v$.

| Architectuur | Representatie van $(u, v)$ | Asymmetrie ($v \models u \neq u \models v$) | Scheiding van $\bot(0,0)$ en $\top(1,1)$ | Gesloten onder Gram-Schmidt / LEACE | Optimalisatie & Stabiliteit op Bevroren Backbone |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Standaard Bi-Encoder** | $u^\top v \in [-1, 1]$ | Nee (Symmetrisch) | Nee (Vezel-collaps op $0$) | Ja (Euclidisch) | Triviaal, maar wiskundig gedegenereerd |
| **Single-Call Softmax NLI** | $(T, N, F) \in \Delta^2$ | Ja (Cross-encoder) | Nee ($T + F \le 1$ dwang) | Nee (Niet-lineaire lagen) | Stabiel, maar onbereikbaar glut-gebied |
| **Dual-Cone Embeddings** | $(C^+(u), C^-(u)) \subset \mathbb{D}^d$ | Ja (Kegel-insluiting) | Ja (Bipolaire apertuur) | Nee (Riemanniaanse kromming) | Complex; $\varepsilon$-gat bij oorsprong & RSGD |
| **Bipolaire Box Embeddings** | $(\text{Box}^+(u), \text{Box}^-(u)) \subset \mathbb{R}^{2d}$ | Ja (Volume-ratio) | Enkel met dubbel box-paar | Nee (As-parallelle rotatie-breuk) | Verdwijnende gradiënten bij disjuncte boxen |
| **Complexe Embeddings** | $z_u^H z_v \in \mathbb{C}$ | Gekoppeld ($\text{Im}$ is antisymmetrisch) | Onvolledig ($\text{Im}(z_u^H z_u) = 0$) | Ja (Unitaire projectie) | Goed, maar te rigide fase-koppeling |
| **Gepolariseerd Bilineair** | $(\sigma(u^\top W^+ v), \sigma(u^\top W^- v)) \in [0, 1]^2$ | Volledig ($W^\pm \neq (W^\pm)^\top$) | **Exacte Isomorfie met $\mathcal{FOUR}$** | **Exact ($P^\top W^\pm P$ in $\mathbb{R}^d$)** | **Uitstekend (Convexe loss per bilineair kanaal)** |

---

## 2. Differentiable Belnap Operations en Multi-Source Aggregatie

### 2.1 De Algebra van Geïnterlinieerde Rechthoekige Bilattices en De Morgan-Triplets

Op het eenheidsinterval $([0, 1], \le)$ wordt een De Morgan-triplet $(T, S, \neg_s)$ gekozen met t-norm $T$, t-conorm $S(a, b) = 1 - T(1-a, 1-b)$ en involutieve negatie $\neg_s(a) = 1 - a$. Op de rechthoekige bilattice $\mathcal{B} = ([0, 1]^2, \le_t, \le_k)$ worden de logische operatoren voor twee bewijsparen $x_1 = (t_1, f_1)$ en $x_2 = (t_2, f_2)$ exact gedefinieerd als:

* **Waarheids-conjunctie ($\text{meet}$ op $\le_t$):** $x_1 \land x_2 = (T(t_1, t_2), S(f_1, f_2))$
* **Waarheids-disjunctie ($\text{join}$ op $\le_t$):** $x_1 \lor x_2 = (S(t_1, t_2), T(f_1, f_2))$
* **Kennis-consensus ($\text{meet}$ op $\le_k$):** $x_1 \otimes x_2 = (T(t_1, t_2), T(f_1, f_2))$
* **Kennis-aggregatie / Gullibility ($\text{join}$ op $\le_k$):** $x_1 \oplus x_2 = (S(t_1, t_2), S(f_1, f_2))$
* **Epistemische negatie:** $\neg(t_1, f_1) = (f_1, t_1)$
* **Conflatie:** $-(t_1, f_1) = (1 - f_1, 1 - t_1)$

### 2.2Het Product-Systeem en de Algebraïsche Identiteit met Dempster's Conflict

Onder de Product t-conorm $S_P(a, b) = a + b - ab = 1 - (1 - a)(1 - b)$ levert herhaalde toepassing van de kennis-join $\bigoplus_{i=1}^N x_i$ over $N$ bronnen:

$$T_{\text{agg}}^{(P)} = 1 - \prod_{i=1}^N (1 - t_i), \qquad F_{\text{agg}}^{(P)} = 1 - \prod_{i=1}^N (1 - f_i), \qquad U_{\text{agg}}^{(P)} = \prod_{i=1}^N (1 - t_i - f_i)$$

Het overschot boven $1$ (*excess over unity*) is voor onafhankelijke bronnen met enkelvoudige houding exact gelijk aan Dempster's conflictmassa $K_{\text{Dempster}}$:

$$E_{\text{glut}} = T_{\text{agg}}^{(P)} + F_{\text{agg}}^{(P)} + U_{\text{agg}}^{(P)} - 1 = 1 - \prod_{i=1}^N (1 - t_i) - \prod_{i=1}^N (1 - f_i) + \prod_{i=1}^N (1 - t_i - f_i) = K_{\text{Dempster}}$$

### 2.3 Het $N$-Bronnen Confounder-Effect en Relevantie-Gepoorte Log-Product Aggregatie

Om immuniteit tegen het $N$-bronnen confounder-effect (waarbij $N=20$ irrelevante passages met basisruis $\epsilon = 0.05$ oplopen tot $1 - 0.95^{20} \approx 0.64$) te garanderen met behoud van synergetische bewijsaccumulatie, krijgt elke bron $v_i$ een topicale relevantiepoort $g_i \in [0, 1]$ en een ruisdrempel $\eta_0 \in (0, 0.1)$:

$$\hat{t}_i = g_i \cdot \text{ReLU}\!\left(\frac{t_i - \eta_0}{1 - \eta_0}\right), \qquad \hat{f}_i = g_i \cdot \text{ReLU}\!\left(\frac{f_i - \eta_0}{1 - \eta_0}\right)$$

$$T_{\text{agg}} = 1 - \exp\!\left(\sum_{i=1}^N \ln(1 - \hat{t}_i)\right), \qquad F_{\text{agg}} = 1 - \exp\!\left(\sum_{i=1}^N \ln(1 - \hat{f}_i)\right)$$

Vanuit $(T_{\text{agg}}, F_{\text{agg}}) \in [0, 1]^2$ volgt direct de volledige continue waarschijnlijkheidspartitie over de vier Belnap-Dunn atomen $(p_t, p_f, p_\top, p_\bot) \in \Delta^3$:

$$p_t = T_{\text{agg}}(1 - F_{\text{agg}}), \quad p_f = (1 - T_{\text{agg}})F_{\text{agg}}, \quad p_\top = T_{\text{agg}} F_{\text{agg}}, \quad p_\bot = (1 - T_{\text{agg}})(1 - F_{\text{agg}})$$

| T-Norm / T-Conorm Familie | $T(a, b)$ (Meet) | $S(a, b)$ (Join) | Bilattice Distributiviteit | Gradiëntgedrag voor $N$ Bronnen | Gevoeligheid voor $N$-Confounder Ruis |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Gödel (Zadeh)** | $\min(a, b)$ | $\max(a, b)$ | Volledig (Alle 12 wetten) | Spars (Enkel $\arg\max$ krijgt gradiënt $1$) | Immuun (Begrensd door $\max_i \epsilon$) |
| **Schweizer-Sklar / LSE** | $(\max(0, a^{-p}+b^{-p}-1))^{-1/p}$ | $\min(1, (a^p+b^p)^{1/p})$ | Asymp. voor $p \to \infty$ | Glad; Boltzmann-gewogen over top-bronnen | Laag voor $p \ge 5$ |
| **Product (Probabilistisch)** | $a \cdot b$ | $1 - (1-a)(1-b)$ | Geïnterlinieerd (Interlaced) | Optimaal (Overal $>0$ op $(0,1)^N$) | Hoog zonder drempel ($1 - (1-\epsilon)^N \to 1$) |
| **Łukasiewicz** | $\max(0, a+b-1)$ | $\min(1, a+b)$ | Geïnterlinieerd (Interlaced) | Dood ($\nabla = 0$) zodra $\sum t_i > 1$ | Zeer hoog (Lineaire ruis-opstapeling) |
| **Gepoorte Log-Product** | $\hat{a} \cdot \hat{b}$ | $1 - \exp(\sum_i \ln(1 - \hat{a}_i))$ | Geïnterlinieerd (Interlaced) | **Optimaal op alle actieve bronnen ($\hat{a}_i > 0$)** | **Immuun (Ruis $\le \eta_0$ en off-topic exact $0$)** |

---

## 3. Contrastive Negative De-Projection en Zero-Shot Scheiding van Semantische Afleiders

### 3.1 De Geometrie van CROSS-Contradicties en Semantische Afleiders

Semantische afleiders vallen uiteen in twee categorieën die in $\mathcal{FOUR}$ naar verschillende doeltoestanden moeten worden geleid:
* **Type I (Attribuut-/Entiteitsafleiders, bijv. *"huurprijs"* vs. *"waarborgsom"*):** Het bronfragment gaat over een ander contractueel object; het bedragverschil is geen weerlegging maar een informatie-lacune en moet naar $\bot = (0, 0)$ (*Neither/Unknown*) worden geleid.
* **Type II (Modificator-/Polariteitsafleiders, bijv. *"inclusief BTW"* vs. *"exclusief BTW"*):** Claim en bron gaan over exact hetzelfde tariefobject, maar de voorwaarden zijn onverenigbaar; dit moet van een foutieve bevestiging $t=(1,0)$ naar een zuivere weerlegging $f=(0,1)$ (*False*) worden omgepoold.

### 3.2 Gram-Schmidt en Covariantie-Bewuste Scheve LEACE De-Projectoren

Uit contrastieve anker-paren $\{(a_k^+, a_k^-)\}_{k=1}^K$ met verschilsrichtingen $\delta_k = E_\theta(a_k^+) - E_\theta(a_k^-) \in \mathbb{R}^d$ worden via Gram-Schmidt (of in de met $W_{\text{white}} = (\Sigma_{XX}^{1/2})^+$ gewhitenede ruimte voor **Closed-Form LEACE**) twee orthonormale bases geconstrueerd: $Q_{\text{attr}} \in \mathbb{R}^{d \times r_1}$ (Type I) en $Q_{\text{pol}} \in \mathbb{R}^{d \times r_2}$ (Type II), met de-projector $P_D^\perp = I_d - Q_{\text{attr}} Q_{\text{attr}}^\top - Q_{\text{pol}} Q_{\text{pol}}^\top$ (of $P_{\text{LEACE}}^\perp = I_d - W_{\text{white}}^+ \hat{Q}\hat{Q}^\top W_{\text{white}}$).

1. **Zero-Shot Onderdrukking van Type I naar $\bot = (0,0)$:**
   $$\rho_{\text{attr}}(u, v) = \frac{\langle Q_{\text{attr}}^\top u, Q_{\text{attr}}^\top v \rangle}{\|Q_{\text{attr}}^\top u\|_2 \|Q_{\text{attr}}^\top v\|_2 + \epsilon}, \qquad g_{\text{attr}}(u, v) = \begin{cases} \sigma(\kappa_{\text{gate}} \cdot \rho_{\text{attr}}(u, v)) & \text{als } \|Q_{\text{attr}}^\top u\|_2 > \theta_{\text{act}} \land \|Q_{\text{attr}}^\top v\|_2 > \theta_{\text{act}} \\ 1 & \text{anders} \end{cases}$$
2. **Zero-Shot Ompoling van Type II naar $f = (0,1)$:**
   $$\gamma_{\text{pol}}(u, v) = \langle Q_{\text{pol}}^\top u, Q_{\text{pol}}^\top v \rangle, \qquad \ell^\pm(u, v) = u_\perp^\top W^\pm v_\perp + b^\pm \pm \alpha_{\text{pol}} \cdot \gamma_{\text{pol}}(u, v)$$

---

## 4. Volledige Wiskundige Specificatie en Trainings-/Kalibratiedoelstelling (< 150.000 Parameters)

Voor $d = 256$, bewijsrang $r = 64$ en relevantierang $r_{\text{rel}} = 32$ wordt de **Hybride Diagonaal + Lage-Rang Gepolariseerde Bilineaire Kop ($\Phi$)** geparametriseerd als:

$$W^+ = \text{diag}(w_{\text{diag}}^+) + U^+ (V^+)^\top, \qquad W^- = \text{diag}(w_{\text{diag}}^-) + U^- (V^-)^\top, \qquad W_{\text{rel}} = U_{\text{rel}} U_{\text{rel}}^\top$$

| Component / Tensor | Dimensies | Formule voor Parameteraantal | Exact Aantal Parameters |
| :--- | :--- | :--- | :---: |
| Positieve Lage-Rang Factoren ($U^+, V^+$) | $2 \times (256 \times 64)$ | $2 \cdot d \cdot r$ | $32.768$ |
| Negatieve Lage-Rang Factoren ($U^-, V^-$) | $2 \times (256 \times 64)$ | $2 \cdot d \cdot r$ | $32.768$ |
| Diagonale Schaalvectoren ($w_{\text{diag}}^+, w_{\text{diag}}^-$) | $2 \times 256$ | $2 \cdot d$ | $512$ |
| Topicale Relevantie-Factor ($U_{\text{rel}}, b_{\text{rel}}$) | $(256 \times 32) + 1$ | $d \cdot r_{\text{rel}} + 1$ | $8.193$ |
| Kalibratie-, Bias- en Polariteitsparameters | $6 \times 1$ | $6$ | $6$ |
| **Totaal Hybride Gepolariseerde Kop ($\Phi$)** | — | Som van bovenstaande | **$74.247 < 150.000$** |

De samengestelde verliesfunctie combineert vijf termen:

$$\mathcal{L}_{\text{total}}(\Phi) = \mathcal{L}_{\text{focal}}(\Phi) + \lambda_{\text{margin}}\mathcal{L}_{\text{margin}}(\Phi) + \lambda_{\text{ortho}}\mathcal{L}_{\text{ortho}}(\Phi) + \lambda_{\text{cross}}\mathcal{L}_{\text{cross}}(\Phi) + \lambda_{\text{cal}}\mathcal{L}_{\text{cal}}(\Phi)$$

---

## 5. Synthese en Operationele Beslissingsmatrix voor RAG-Architecten

| Belnap-Dunn Toestand | Coördinaten in $[0, 1]^2$ | Beslissingsregel na Aggregatie ($\bigoplus_{i=1}^N$) | Voorbeeld uit Contract-/Fact-Checking | Verplichte Actie voor RAG-Controller |
| :--- | :---: | :--- | :--- | :--- |
| **$t$ (True / Steun)** | $(1, 0)$ | $T_{\text{agg}} \ge \tau_{\text{act}} \land F_{\text{agg}} < \tau_{\text{low}} \land T_{\text{agg}} + F_{\text{agg}} \le 1 - m_{\text{cons}}$ | Claim en bron melden beide *"€ 500 incl. BTW"* ($\gamma_{\text{pol}} > 0$). | **Bevestigende Generatie (`EXECUTE`):** Formuleer het antwoord direct met bronverwijzing. |
| **$f$ (False / Weerlegging)** | $(0, 1)$ | $F_{\text{agg}} \ge \tau_{\text{act}} \land T_{\text{agg}} < \tau_{\text{low}} \land T_{\text{agg}} + F_{\text{agg}} \le 1 - m_{\text{cons}}$ | Claim stelt *"€ 500 incl. BTW"*, bron vermeldt *"€ 500 excl. BTW"* (Type II polariteits-ompoling $\gamma_{\text{pol}} < 0$). | **Correctieve Weerlegging (`ESCALATE`):** Wijs de premisse van de claim expliciet af en corrigeer het fiscale attribuut. |
| **$\top$ (Both / Conflict / Glut)** | $(1, 1)$ | $T_{\text{agg}} + F_{\text{agg}} > 1 + m_\top \land \min(T_{\text{agg}}, F_{\text{agg}}) \ge \theta_{\min}$ | Bron A meldt *"€ 500 incl. BTW"*, Bron B (bijlage) meldt *"€ 500 excl. BTW"* ($E_{\text{glut}} = K_{\text{Dempster}} > \hat{q}_{1-\alpha}$). | **Conflict-Blootlegging (`CLARIFY`):** Rapporteer beide bronposities naast elkaar zonder één kant te hallucineren. |
| **$\bot$ (Neither / Unknown / Gap)** | $(0, 0)$ | $T_{\text{agg}} < \tau_{\text{low}} \land F_{\text{agg}} < \tau_{\text{low}}$ | Claim vraagt naar *"huurprijs"*, bron noemt enkel *"waarborgsom € 1.500"* (Type I poort $g_{\text{attr}} \to 0$). | **Epistemische Abstentie (`CLARIFY` / `ESCALATE`):** Weiger te antwoorden wegens gebrek aan bewijs en start een gerichte her-opvraging. |
