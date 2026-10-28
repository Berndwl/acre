# ACRE & EmbeddingGemma 2 — Commerciële API Roadmap & 25 SOTA Onderzoeksrichtingen

> [!IMPORTANT]
> **Strategische Kernpropositie:** Waar de huidige markt voor elke beslissing, verificatie of extractie een zwaar generatief LLM aanroept (€0,01–€0,05 per call, 1.500–4.000 ms latency, geen formele foutgarantie), levert de combinatie van **EmbeddingGemma 2** (multimodaal: tekst, `<|image|>`, `<|audio|>`, code in 128d–768d) en **ACRE** (Belnap 4-waardige conflictlogica + Conformal Risk Control) **sub-15 ms beslis-APIs** tegen vrijwel €0 marginale rekentijd en met wiskundig begrensde foutmarges (`EXECUTE`, `CLARIFY`, `ESCALATE`).

---

## Deel 1: Commerciële & Technische API Roadmap

De onderstaande roadmap bouwt voort op de reeds opgeleverde [`src.acre.adapters.visual`](file:///C:/Users/bernd/source/repos/acre/src/acre/adapters/visual/) en [`src.acre.core`](file:///C:/Users/bernd/source/repos/acre/src/acre/core/) zonder de core-architectuur te vervuilen.

```mermaid
flowchart LR
    subgraph F0["Fase 0: Fundament (Gereed / Week 1-2)"]
        A0["acre.core (Belnap + CRC)"]
        A1["acre.adapters.visual (H5)"]
        A2["acre.adapters.memory (H2)"]
        A3["acre.adapters.clarification (H10)"]
        A4["acre.adapters.reconciliation (H9)"]
    end

    subgraph F1["Fase 1: Developer Quick-Wins (Maand 1-2)"]
        B1["#3 HallucinationFirewall API"]
        B2["#1 SemanticCache & Guard API"]
        B3["#7 VectorShield Security API"]
    end

    subgraph F2["Fase 2: Multimodale B2B & Fraude (Maand 3-4)"]
        C1["#4 MarketplaceShield API"]
        C2["#9 KYB-Triangulator API"]
        C3["#2 ClaimTriage API"]
    end

    subgraph F3["Fase 3: Legal, Privacy & CI/CD (Maand 5-6)"]
        D1["#8 PrivacyScrubber (Woo/AVG)"]
        D2["#5 ClauseDiff Contract API"]
        D3["#10 SpecGuard CI API"]
    end

    subgraph F4["Fase 4: Real-Time Audio/Edge (Maand 6+)"]
        E1["#6 SonicGuard Audio Compliance API"]
    end

    F0 --> F1 --> F2 --> F3 --> F4
```

### Overzicht van de Roadmap-Fasen & API-Specs

| Fase | API Product & Endpoint | Onderliggende Adapters & Modellen | Latency Doel | Commercieel Model |
| :--- | :--- | :--- | :---: | :--- |
| **Fase 0**<br>*(Fundament)* | **ACRE Adapter Suite**<br>`visual`, `memory`, `clarification`, `reconciliation` | [`src/acre/adapters/visual`](file:///C:/Users/bernd/source/repos/acre/src/acre/adapters/visual/) + H2 Gated Prototypes + H10 Kahn DAG + H9 Normalizer | `< 15 ms` | Core SDK voor alle bovenliggende API-producten |
| **Fase 1.1**<br>*(Maand 1)* | **#3 `HallucinationFirewall`**<br>`POST /v1/verify/rag` | EmbeddingGemma 2 (256d Asymmetrisch) + `UniversalTypeParser` + [`EpistemicReasoner`](file:///C:/Users/bernd/source/repos/acre/src/acre/core/reasoner.py) | `< 12 ms` | Usage-based per 1.000 geverifieerde RAG-antwoorden |
| **Fase 1.2**<br>*(Maand 1)* | **#1 `SemanticCache & Guard`**<br>`POST /v1/cache/lookup` | Matryoshka `128d -> 768d` cascade + Symbolische Invariant Guards (ID's, datums, bedragen) | `< 4 ms` | SaaS / % van bespaarde OpenAI/Anthropic token-kosten |
| **Fase 1.3**<br>*(Maand 2)* | **#7 `VectorShield`**<br>`POST /v1/security/prompt-shield` | Tekst + `<|image|>` Mahalanobis OOD + Contrastive Negative Subspace Projection | `< 8 ms` | Security middleware abonnement per AI-applicatie |
| **Fase 2.1**<br>*(Maand 3)* | **#4 `MarketplaceShield`**<br>`POST /v1/listing/audit` | EmbeddingGemma 2 `<|image|>` + Tekst + Belnap `CONFLICT` tussen foto en beschrijving | `< 35 ms` | High-volume B2B (€0,002 per geplaatste advertentie) |
| **Fase 2.2**<br>*(Maand 3)* | **#9 `KYB-Triangulator`**<br>`POST /v1/kyb/verify-merchant` | Playwright live-scan + `acre.adapters.visual` + KvK-profiel + `<|image|>` | `< 1.500 ms` | FinTech/PSP onboarding (€0,50–€2,00 per bedrijfs-check) |
| **Fase 2.3**<br>*(Maand 4)* | **#2 `ClaimTriage`**<br>`POST /v1/triage/claim` | `<|image|>` schadefoto + `<|audio|>`/tekst klantverhaal + Polis-contract + ACRE CRC | `< 45 ms` | InsurTech / Mobility (€0,25 per getriageerde schadeclaim) |
| **Fase 3.1**<br>*(Maand 5)* | **#8 `PrivacyScrubber`**<br>`POST /v1/privacy/scrub` | Semantische quasi-identifier specificiteits-scoring + `<|image|>` redactie + CRC garantie | `< 25 ms` | Overheid (Woo-verzoeken), Zorg & Advocatuur licentie |
| **Fase 3.2**<br>*(Maand 5)* | **#5 `ClauseDiff`**<br>`POST /v1/contracts/drift` | 8K context bipartiete alinea-matching + Deontische & Numerieke delta-filters | `< 30 ms` | B2B LegalTech & Procurement SaaS |
| **Fase 3.3**<br>*(Maand 6)* | **#10 `SpecGuard CI`**<br>`POST /v1/ci/spec-check` | EmbeddingGemma 2 Code-to-Text alignment op `git diff` vs. OpenAPI/Docs | `< 20 ms` | GitHub Marketplace App (€29–€199/maand per team) |
| **Fase 4.1**<br>*(Maand 6+)* | **#6 `SonicGuard`**<br>`POST /v1/audio/stream-guard` | EmbeddingGemma 2 300M `<|audio|>` encoder rechtstreeks op 3s audio-vensters | `< 40 ms` | Per-minuut compliance & escalatie-API voor callcenters |

---

## Deel 2: 25 Nieuwe SOTA Oplossingen (Voorbij de Bestaande Paden)

De 25 oplossingen hieronder zijn verdeeld in **vijf domeinen**, waarvan de laatste categorie (**nummers 19 t/m 25**) bestaat uit **diep-technische, wiskundige frontier-onderwerpen** die bij uitstek geschikt zijn om via **Gemini Deep Research** tot op het bot uit te zoeken en te patenteren of publiceren.

---

### Categorie A: FinTech, Handel & Forensische Verificatie (1–5)

#### 1. `DocTamper-Vector`: Zero-Shot Factuur- & Bon-Forensics API
* **Het probleem:** Fraudeurs passen in een PDF-factuur of loonstrook één getal of het IBAN-rekeningnummer aan. Voor een standaard OCR of LLM ziet de tekst er volstrekt normaal uit.
* **De SOTA-oplossing:** Combineer `acre.adapters.visual` op de exacte PDF-glyph bounding boxes (detecteert **sub-pixel baseline-jitter en kerning-afwijkingen** van een achteraf ingevoegd tekstvak) met een harde Belnap-rekenregel (`Subtotaal + BTW == Totaal`) en leveranciers-prototype geheugen (`acre.adapters.memory`).

#### 2. `DisputeWin`: Geautomatiseerde Chargeback & Geschillen Pre-Arbitrage API
* **Het probleem:** Webshops verliezen miljarden aan onterechte creditcard-chargebacks ("Product niet ontvangen" of "Niet zoals beschreven") omdat het handmatig samenstellen van bewijsdossiers te duur is.
* **De SOTA-oplossing:** Projecteer de track-&-trace bezorgfoto (`<|image|>`), de e-mail/chat-geschiedenis en de exacte Visa/Mastercard Chargeback Reason Code (bijv. Code 13.1 vs. 13.3) in één ruimte. ACRE berekent of het bewijs de claim formeel weerlegt (`EpistemicStatus.CONTRADICTED`) en assembleert automatisch het winnende bewijsstuk.

#### 3. `SKU-Twin`: Cross-Modale Product-Equivalentie & Arbitrage API
* **Het probleem:** Prijsvergelijkers en inkopers willen weten of een product op een Poolse groothandelssite exact hetzelfde fysieke artikel is als op een Nederlandse site, terwijl de titels in andere talen staan, de verpakking vanuit een andere hoek is gefotografeerd en de eenheden verschillen (`0,75L` vs `750ml`).
* **De SOTA-oplossing:** Gebruik EmbeddingGemma 2's meertalige tekst + `<|image|>` encoder om visuele en tekstuele identiteit te fuseren, gekoppeld aan deterministische eenheidsnormalisatie. Geeft een gekalibreerde `SAME_ENTITY` / `VARIANT` / `DIFFERENT` beslissing.

#### 4. `SEPA-Unmask`: Cryptische Banktransactie-Verrijking & Sanctie-Screening API
* **Het probleem:** Bankafschriften bevatten cryptische regels zoals `STG*MOLLIE*BAK-DEV-992` of `AMZN MKTP NL*2K9`. Klassieke opzoektabellen missen 40% van de lange staart.
* **De SOTA-oplossing:** Character-trigram + 128d Matryoshka entity-linking tegen een gekalibreerde merchant-graph, met strikte conformele abstention (`CLARIFY`) bij mogelijke naam-overlap met internationale sanctielijsten (OFAC/EU).

#### 5. `ParametricOracle`: Geverifieerde Multi-Bron Smart-Contract & Micro-Verzekering Trigger
* **Het probleem:** Parametrische verzekeringen (bijv. automatische uitkering bij vluchtvertraging, nachtvorst in de fruitteelt of stroomuitval) mogen nooit uitkeren op basis van één enkele haperende sensor of vervalste API.
* **De SOTA-oplossing:** Gebruik ACRE's `ProvenanceRecord` (`hop_count`, `source_entity`) en Belnap-lattice om minimaal $K$ onafhankelijke bronnen te kruisverifiëren voordat `EXECUTE` wordt vrijgegeven.

---

### Categorie B: MedTech, Industrie & Fysieke Veiligheid (6–10)

#### 6. `ClinicalGuard`: Sub-10ms Contra-Indicatie & Richtlijn-Verificatie API
* **Het probleem:** Artsen typen vrije-tekst behandelplannen in het EPD. Een LLM laten meelezen is te traag en onbetrouwbaar, terwijl klassieke medicatie-alerts 90% valse alarmen geven (*alert fatigue*).
* **De SOTA-oplossing:** Koppel vrije-tekst klinische notities via asymmetrische EmbeddingGemma 2 direct aan gestructureerde labwaarden (nierfunctie/eGFR, kalium) en NHG-richtlijnregels in ACRE's `EpistemicReasoner`. Slaat alleen alarm bij een daadwerkelijk bewezen Belnap `CONFLICT`.

#### 7. `MedCode-Audit`: Hallucinatievrije ICD-10 / DBC Declaratie-Grounding API
* **Het probleem:** Ziekenhuizen verliezen miljoenen door foute DBC/ICD-10 coderingen, of krijgen boetes van zorgverzekeraars omdat een declaratiecode niet aantoonbaar uit het patiëntendossier blijkt.
* **De SOTA-oplossing:** Bipartiete matching tussen het dossier en de eindige ICD-10 boomstructuur met verplichte karakter-offset bewijsvoering (`SUPPORTED_BY`). Zonder letterlijke brontekst-span weigert ACRE de code (`CLARIFY`).

#### 8. `AcousticMaint`: Industriële Geluids-Anomalie naar Onderhoudsactie API
* **Het probleem:** Monteurs horen dat een pomp, lager of HVAC-unit "raar klinkt", maar weten niet welk onderdeel faalt of welk vervangingsonderdeel besteld moet worden.
* **De SOTA-oplossing:** Gebruik de 300M `<|audio|>` encoder van EmbeddingGemma 2 om een 5-seconden smartphone-opname van de machine rechtstreeks te matchen aan akoestische faal-prototypes én de tekstuele service-manual in dezelfde 768d ruimte.

#### 9. `TwoManRule-Vision`: Visuele "Vier-Ogen Principe" Verificatie API
* **Het probleem:** In ziekenhuizen (klaarmaken van opiaten/chemo op een spuitpomp) en de procesindustrie (lockout-tagout) moet een tweede collega fysiek meekijken om dodelijke instellingsfouten te voorkomen. Personeelstekort maakt dit een knelpunt.
* **De SOTA-oplossing:** De medewerker maakt één foto (`<|image|>`) van het klaargezette etiket + pompdisplay. `acre.adapters.visual` extraheert de dosering en pompstand met 2D-geometrie en verifieert deze tegen de elektronische opdracht. Bij $< 99,5\%$ conformele zekerheid escaleert het systeem alsnog naar een menselijke collega.

#### 10. `HazMat-CrossCheck`: Chemische & Logistieke Opslag-Incompatibiliteit API
* **Het probleem:** In magazijnen en havens worden duizenden Safety Data Sheets (SDS/VIB) in tientallen talen aangeleverd. Het per ongeluk naast elkaar opslaan van twee incompatibele stoffen (bijv. zuren en cyaniden) is levensgevaarlijk.
* **De SOTA-oplossing:** Meertalige extractie van H-/P-zinnen en UN-nummers uit PDF's via `acre.adapters.visual`, gevolgd door paarsgewijze Belnap-conflictverificatie over het gehele magazijn-grid.

---

### Categorie C: Developer Tools, Autonome Agents & Cyber-Security (11–15)

#### 11. `MCP-Gatekeeper`: Epistemic Firewall voor het Model Context Protocol (MCP)
* **Het probleem:** Ontwikkelaars koppelen AI-agents (Claude, Cursor, OpenAI Agents) via MCP aan hun echte databases, Slack, GitHub en Stripe. Eén indirecte prompt-injectie in een gelezen issue of e-mail kan ervoor zorgen dat de agent `drop_table` of `refund_all` aanroept.
* **De SOTA-oplossing:** Een lokale, sub-5ms ACRE-proxy die tussen de MCP-client en MCP-server zit. Elke uitgaande tool-call wordt getoetst op **herkomst-integriteit (`ProvenanceRecord.hop_count`)**: een destructieve actie die getriggerd wordt door een onbetrouwbare externe tekstbron (`ProvenanceType.RUMOUR` / externe webpagina) in plaats van directe gebruikersintentie wordt deterministisch geblokkeerd of op `CLARIFY` gezet!

#### 12. `LoopBreaker`: Semantische "Dead-End & Loop" Detector voor Browser/Coding Agents
* **Het probleem:** Autonome agents (zoals Devin, Browser-Use, SWE-agent) raken regelmatig verstrikt in een eindeloze lus waarbij ze 20 keer achter elkaar nét iets andere pogingen doen die op exact hetzelfde neerkomen, en verbranden zo $10 aan API-credits per vastgelopen sessie.
* **De SOTA-oplossing:** Embed elke opeenvolgende `(actie, observatie)`-stap in de 128d Matryoshka-ruimte en bereken de **lokale intrinsieke dimensionaliteit / Gram-determinant** van de laatste $k$ stappen. Zodra het volume van de parallellepipedum $\det(G_k) \to 0$ nadert, zit de agent in een semantische cyclus en dwingt ACRE onmiddellijk een halt of strategie-wissel af.

#### 13. `ZeroNoise-RCA`: Centroid-Whitened Log & Stacktrace Root-Cause API
* **Het probleem:** Bij een productie-storing spuwen microservices 100.000 logregels per minuut uit. 99,9% zijn normale berichten of secundaire vervolgfouten (*cascading errors*).
* **De SOTA-oplossing:** Pas *Incremental Centroid Whitening* toe op de 256d embeddings van log-streams. Normale en repeterende logs vallen tegen elkaar weg naar de oorsprong $\vec{0}$; de allereerste causale anomalie behoudt een maximale norm $\|\tilde{v}\|$ en wordt in milliseconden geïsoleerd.

#### 14. `API-Morph`: Automatische Schema-Migratie & Bijectieve Adapter Generator
* **Het probleem:** Wanneer een derde-partij API (bijv. Shopify, Exact Online, Salesforce) een nieuwe versie uitbrengt, breken honderden integraties.
* **De SOTA-oplossing:** Koppel de oude en nieuwe JSON-payloads + documentatie via hybride distributie- & 256d semantische matching (H4 + H5) en genereer een deterministische, bijectief geverifieerde transformatie-map met `CLARIFY` op velden waarvan de semantiek is gesplitst.

#### 15. `ShadowAI-Discovery`: Netwerk- & Payload-Scanner op Ongeautoriseerd AI-Gebruik
* **Het probleem:** CISO's weten niet welke medewerkers gevoelige broncode, klantlijsten of financiële cijfers naar externe AI-tools plakken.
* **De SOTA-oplossing:** Een lichtgewicht on-device/proxy inspectielaag op `128d` EmbeddingGemma 2 die uitgaande payloads in $<2\text{ ms}$ classificeert op bedrijfskritische intellectuele eigendom zonder dat de data de eigen server verlaat.

---

### Categorie D: Overheid, Recht & Duurzaamheid (16–18)

#### 16. `Woo-Pilot`: Geautomatiseerde Woo-Verzoek Lak-Consistentie & Weigeringsgrond Engine
* **Het probleem:** Nederlandse ministeries en gemeenten lopen tientallen miljoenen euro's aan dwangsommen op omdat Woo-verzoeken (Wet open overheid) maanden duren. Handmatig lakken leidt tot blunders: een naam die op pagina 2 gelakt is onder Art. 5.1.2e (eerbiediging persoonlijke levenssfeer), blijft op pagina 87 per ongeluk zichtbaar staan.
* **De SOTA-oplossing:** Gebruik `acre.adapters.visual` + 256d entity-clustering over het volledige dossier. Zodra een ambtenaar één entiteit lakt (`memory`), vindt en verifieert ACRE alle semantische en visuele verwijzingen door het hele dossier van 2.000 pagina's heen en koppelt automatisch de wettelijke weigeringsgrond met een onweerlegbare audit-trail.

#### 17. `GreenClaim-Verify`: EU Green Claims Directive Substantiation API
* **Het probleem:** Onder de nieuwe Europese anti-greenwashing wetgeving zijn claims als *"Klimaatneutraal"*, *"100% duurzaam"* of *"CO2-gecompenseerd"* op webshops verboden tenzij ze direct en specifiek onderbouwd zijn met gecertificeerd bewijs.
* **De SOTA-oplossing:** Scant webpagina's en verpakkings-PDF's op milieuclaims en toetst deze in ACRE's `EpistemicReasoner` tegen de aangeleverde LCA-/certificaatdata. Elke claim met status `UNRESOLVED` of `CONTRADICTED` wordt gemarkeerd als juridisch boeterisico.

#### 18. `ContextProvenance`: Out-of-Context Foto & Audio Desinformatie Detector
* **Het probleem:** De meeste misleidende berichten op social media en in verzekeringsfraude zijn géén AI-gegenereerde deepfakes, maar **echte foto's/video's uit een andere tijd of plaats** die opnieuw worden gebruikt met een valse bewering (*cheapfakes*).
* **De SOTA-oplossing:** Cross-modale verificatie van visuele aanwijzingen in de foto (`<|image|>`: straatnaamborden, vegetatie, weerbeeld, architectuur, kentekenplaten) tegen de geclaimde locatie en tijdstip in de begeleidende tekst.

---

### Categorie E: 7 Diep-Technische & Wiskundige Frontier-Richtingen (19–25)
*(Specifiek ontworpen voor fundamenteel onderzoek met **Gemini Deep Research**)*

#### 19. **Matryoshka-Geodesic Epistemic Uncertainty ($\mathbb{S}^{127} \subset \mathbb{S}^{255} \subset \mathbb{S}^{767}$)**
* **De Technische Hypothese:** Bij Matryoshka Representation Learning (MRL) in EmbeddingGemma 2 worden de eerste $d_1=128$, $d_2=256$, $d_3=512$ en $d_4=768$ coördinaten afzonderlijk L2-genormaliseerd op geneste eenheidssferen $\mathbb{S}^{d_k - 1}$. In de huidige literatuur gebruikt men MRL alleen om geheugen te besparen. Echter: de **Riemannse geodetische afwijking** (en de verdeling van de norm-energie $\Delta E_k = \|v_{1:d_{k}} \|_2^2 - \|v_{1:d_{k-1}}\|_2^2$ vóór hernormalisatie) tussen de grove schaal ($128\text{d}$) en fijne schaal ($768\text{d}$) bevat een gesloten-vorm maat voor **epistemische vs. aleatorische onzekerheid**! Wanneer een input Out-of-Distribution (OOD) is, stort de energie in de eerste 128 principiële dimensies in en diffundeert deze naar de hoog-frequente staartdimensies ($513\text{–}768$).

#### 20. **Dual-Cone Belnap-Dunn Bilinear Projectors in Hilbert Spaces**
* **De Technische Hypothese:** Een standaard cosinus-similariteit $\cos(u, v) \in [-1, 1]$ is ééndimensionaal en kan daardoor geen onderscheid maken tussen **onwetendheid ($\bot$: noch bewijs vóór, noch bewijs tégen, score $\approx 0$)** en **contradictie ($\top$: sterk bewijs vóór én sterk bewijs tégen die elkaar uitmiddelen tot $\approx 0$)**! Door een 256d EmbeddingGemma 2 vector via twee geleerde semi-orthogonale projectiematrices $(P^+, P^-)$ af te beelden op het product van twee positieve kegels $\mathcal{K}^+ \times \mathcal{K}^-$, krijgt elke bewering een tweevoudige waarheidswaarde $(t^+, t^-) \in [0, 1]^2$ die exact isomorf is met de bilattice $\mathcal{FOUR}$ van Belnap en Dunn.

#### 21. **Tree-Masked Zero-Decode AST Evaluation op Gemma 4 Per-Layer Embeddings (PLE)**
* **De Technische Hypothese:** In plaats van een lokaal LLM token-voor-token JSON te laten genereren (autoregressief), of voor elke kandidaat een aparte forward pass te doen, kun je een volledige verzameling van $K$ kandidaat-AST-paden in **één enkele prefill forward pass** evalueren door een **Custom 2D Tree-Attention Mask** mee te geven (analoog aan *Medusa / Speculative Decoding verification trees*), waarbij de gezamenlijke prompt-prefix één keer in de KV-cache staat en alle $K$ takken tegelijkertijd hun exacte pad-waarschijnlijkheid opleveren met **0 decode-stappen**.

#### 22. **Martingale-Driven Adaptive Conformal Risk Control onder Non-Stationaire DOM-Drift**
* **De Technische Hypothese:** Standaard Conformal Risk Control (Angelopoulos et al.) vereist dat kalibratiedata en testdata *uitwisselbaar (exchangeable)* zijn. Zodra een website zijn layout updatet, vervalt deze wiskundige garantie onmiddellijk. Door een **Conformal Test Martingale** $M_t = \prod_{i=1}^t f_i(p_i)$ (Vovk) te combineren met online **Adaptive Conformal Inference (ACI, Gibbs & Candès)** gestuurd door de Wasserstein-/Mahalanobis-drift van de pagina-embeddings, kan ACRE zijn drempel $\lambda_t$ dynamisch aanscherpen op het exacte moment dat een template-shift optreedt, met behoud van een tijd-uniforme foutgrens $\mathbb{P}(\exists t : \text{Risk}_t > \alpha) \le \delta$.

#### 23. **Spectral Graph Wavelets op 2D Delaunay Layout-Triangulaties (GNN-Vrije Ruimtelijke Extractie)**
* **De Technische Hypothese:** In H4 en H5 zagen we dat getrainde Graph Neural Networks (GNNs) traag zijn en overfitten. Als we de 2D bounding-box centra $(x_i, y_i)$ van een document echter verbinden via een **Delaunay-triangulatie** (die in $\mathcal{O}(N \log N)$ tijd een planaire graaf zonder kruisende ribben oplevert) en daar een **anisotrope Graph Laplacian** $L = D - W$ op definiëren (met verschillende gewichten voor $\Delta x$ en $\Delta y$), kunnen we via een gesloten-vorm Chebychev-polynoomfilter $g_{\theta}(L) X$ in **$< 0,4\text{ ms}$ zonder één enkel getraind neuraal gewicht** multi-hop tabel-, rij- en kolom-context over de 256d EmbeddingGemma 2 vectoren propageren.

#### 24. **Submodular Value-of-Information (VoI) op Epistemische Factor-Graphs met Acquisitiekosten**
* **De Technische Hypothese:** In H10 faalde naïeve Shannon-entropie omdat het de hiërarchische precondities tussen schema-velden negeerde. Wanneer we de afhankelijkheids-DAG van H10 echter formuleren als een **Directed Acyclic Credal Network / Factor Graph** waarbij elke mogelijke actie $a \in \{\text{Scroll}, \text{Click-Expand}, \text{OCR-Crop}, \text{Ask-User}\}$ een bekende latency-/cognitieve kost $c(a)$ heeft, is de **geconditioneerde reductie in Belnap-onwetendheid gedeeld door $c(a)$** onder milde voorwaarden *adaptief submodulair* (Golovin & Krause). Dit levert een bewijsbaar $(1 - 1/e)$-optimaal actief waarnemingsbeleid op voor multimodale agents.

#### 25. **Null-Space Projected Rank-1 Memory Updates (0% Catastrophic Forgetting in $< 0,5\text{ ms}$)**
* **De Technische Hypothese:** In H11 faalde online gradient-distillatie door *catastrophic forgetting* en ongekende risico-inflatie (52% fout). In plaats van gradient descent toe te passen op een MLP, kunnen we een menselijke correctie $(u_{\text{query}}, v_{\text{target}})$ uit `acre.adapters.memory` exact injecteren in een bilineaire beslislaag $W \in \mathbb{R}^{256 \times 256}$ via een **gesloten-vorm Rank-1 update geprojecteerd in de orthogonale nulruimte (null-space) $P_{\mathcal{N}}$ van alle eerder geverifieerde kalibratie-ankers**:
$$\Delta W = \frac{(v_{\text{target}} - W u_{\text{query}}) (P_{\mathcal{N}} u_{\text{query}})^\top}{\|P_{\mathcal{N}} u_{\text{query}}\|_2^2}$$
Hierdoor verandert de uitvoer op alle eerder gekalibreerde ankers met **exact $0,000000$** (wiskundig 0% vergeten), terwijl de nieuwe correctie in één matrix-operatie van $< 0,2\text{ ms}$ exact wordt geleerd!

---

## Deel 3: Kant-en-Klare Prompts voor Gemini Deep Research

Hieronder staan **alle zeven diep-technische onderzoeksopdrachten (#19 t/m #25)** die je rechtstreeks kunt kopiëren en plakken in **Gemini Deep Research** om de literatuur, wiskundige bewijzen en implementatie-algoritmen voor de meest baanbrekende SOTA-richtingen uit te werken.

---

### Deep Research Prompt 1: Matryoshka Subspace Energy & Geodesic Conformal Uncertainty (Richting #19)

```text
Voer een diepgaand technisch en wiskundig literatuuronderzoek uit naar het gebruik van Matryoshka Representation Learning (MRL) — specifiek zoals toegepast in moderne multimodale en decoder-gebaseerde embeddingmodellen zoals Google EmbeddingGemma 2 (met geneste dimensies d_1=128, d_2=256, d_3=512, d_4=768) — als een zero-overhead estimator voor epistemische onzekerheid, Out-of-Distribution (OOD) detectie en Conformal Risk Control.

Onderzoek en beantwoord specifiek de volgende vier technische deelvragen:
1. Subspace Energy Spectrum: Wat is er in de recente literatuur (2023–2026) bekend over de verdeling van de L2-norm energie over de geneste Matryoshka-deelruimten vóór hernormalisatie (d.w.z. ||v_{1:128}||_2 vs. de residu-staart ||v_{129:768}||_2) bij In-Distribution versus Out-of-Distribution (OOD) en adversariële inputs?
2. Rank Stability & Geodesic Divergence: Hoe kan de geodetische hoekdivergentie of rangorde-instabiliteit van kandidaat-scores over de geneste sferen S^{127} -> S^{255} -> S^{767} wiskundig worden geformuleerd als een non-conformiteitsscore s(x, y) voor Split Conformal Prediction en Conformal Risk Control (Angelopoulos et al.)?
3. Anisotropie & Whitening per Schaal: Hoe gedraagt de anisotropie (de smalle representatiekegel van decoder-embeddings) zich over de verschillende Matryoshka-truncaties heen, en verbetert schaal-specifieke Centroid Whitening of Mahalanobis-schaalcorrectie de kalibratie (ECE / Brier score)?
4. Concrete Algoritmische Synthese: Formuleer een exact, implementeerbaar Python/NumPy-algoritme dat uit één enkele 768d forward-pass vector zowel de gekalibreerde voorspelset als een decompositie in aleatorische (ambiguïteit tussen top-kandidaten op 128d) en epistemische onzekerheid (divergentie tussen 128d en 768d) berekent in < 0.5 ms CPU-tijd.
```

---

### Deep Research Prompt 2: Dual-Cone Belnap-Dunn Bilattices in Neurale Vectorruimten (Richting #20 & #3)

```text
Voer een diepgaand onderzoek uit op het snijvlak van paraconsistente vierwaardige logica (de Belnap-Dunn bilattice FOUR: True, False, Both/Conflict, Neither/Unknown) en neurale bi-encoder / bilineaire representatieruimten voor feitenverificatie en RAG-hallucinatiedetectie.

Onderzoek en beantwoord specifiek:
1. Wiskundige Isomorfie: Een standaard cosinus-similariteit of dot-product in R^d projecteert een relatie tussen een claim u en een bronfragment v op een scalair in [-1, 1], waardoor "geen informatie" (0) en "sterk bewijs vóór + sterk bewijs tégen" (+1 - 1 = 0) ononderscheidbaar samenvallen. Welke architecturen (zoals Dual-Cone Embeddings, Box Embeddings, Complex/Hyperbolic Embeddings of Gepolariseerde Bilineaire Projecties (u^T W^+ v, u^T W^- v)) lossen deze degeneratie wiskundig zuiver op?
2. Differentiable Belnap Operations: Hoe worden de logische operatoren op zowel de kennis-ordening (knowledge lattice <=_k) als de waarheids-ordening (truth lattice <=_t) vertaald naar differentieerbare t-normen en t-conormen zodat bewijzen uit N verschillende documentbronnen associatief en commutatief geaggregeerd kunnen worden?
3. Contrastive Negative De-Projection: Hoe kan orthogonale Gram-Schmidt subspace de-projectie worden gecombineerd met duale Belnap-projecties om semantische afleiders (bijv. "waarborgsom" vs. "huurprijs", of "exclusief BTW" vs. "inclusief BTW") zero-shot te scheiden zonder het model opnieuw te finetunen?
4. Geef de volledige wiskundige specificatie en trainings-/kalibratiedoelstelling (loss-functie op een bevroren 256d embedding-backbone) met minder dan 150.000 trainbare parameters.
```

---

### Deep Research Prompt 3: Tree-Masked Zero-Decode AST Evaluation op Gemma 4 PLE (Richting #21 & H12)

```text
Voer een diepgaand systeem- en architectuuronderzoek uit naar het evalueren van een eindige verzameling gestructureerde beslissingen of getypeerde Abstract Syntax Trees (ASTs / tool-calls) met behulp van één enkele prefill forward pass (Zero-Decode) in moderne lokale taalmodellen zoals Google Gemma 4 (E2B/E4B met Per-Layer Embeddings [PLE] en Multi-Token Prediction) binnen runtimes zoals llama.cpp, LiteRT-LM en PyTorch FlexAttention.

Onderzoek en beantwoord specifiek de volgende vijf technische deelvragen:
1. Non-Causal Tree-Attention Masks in Prefill: In speculatieve decoding (zoals Medusa, Eagle-2 en Sequoia) wordt een boom van kandidaat-tokenreeksen in één enkele forward pass geverifieerd via een 2D boom-aandachtsmasker (Tree Attention Mask) en aangepaste RoPE positie-indices (position_ids). Hoe herformuleren we dit mechanisme zodat we niet gokken op vrije tekst, maar exact de log-likelihood en gekalibreerde posterieure kans P(T_k | x) van K vooraf geconstrueerde, schema-geldige AST- of JSON-kandidaattakken T_1, ..., T_K tegelijkertijd in één prefill-pass berekenen met exact 0 autoregressieve decode-stappen?
2. Per-Layer Embeddings (PLE) & KV-Cache Prefix Sharing: Welke architecturale bijzonderheden heeft Gemma 4 rond Per-Layer Embeddings (PLE), sliding-window vs. global attention lagen, en quantisatie (Q4_K_M / BF16) wanneer meerdere kandidaat-suffixen dezelfde KV-cache prompt-prefix delen?
3. Length-Bias & Tokenization Hygiene: Naïeve sommatie of middeling van log-probabilities over multi-token takken van ongelijke lengte lijdt aan ernstige tokenisatie-bias en byte-pair splitsingsartefacten. Welke exacte normalisatie- en kalibratiemethoden (bijv. unconditional prior subtraction PMI(T_k; x) = log P(T_k | x) - log P(T_k | empty_context), of uniforme tak-padding) garanderen permutatie-invariantie en lengte-eerlijkheid?
4. Llama.cpp / C++ Batching API: Hoe bouw je deze boom-evaluatie vandaag direct op de laagste C/C++ API van llama.cpp (via llama_batch met expliciete pos[], n_seq_id[] en seq_id[][] arrays voor vertakkende sequenties in één llama_decode aanroep), zodat de HTTP/one-token bottleneck volledig wordt geëlimineerd?
5. Lever een concreet algoritmisch ontwerp en exacte datastructuur-specificatie voor een boom van K=32 kandidaat-toolcalls met een gedeelde stam en vertakkende argument-slots.
```

---

### Deep Research Prompt 4: Martingale-Driven Adaptive Conformal Risk Control onder DOM-Drift (Richting #22)

```text
Voer een diepgaand wiskundig onderzoek uit naar Time-Uniform en Adaptive Conformal Risk Control (CRC) onder non-stationaire distributieverschuivingen (covariate shift en concept drift), specifiek gericht op autonome web-extractie en documentverwerking wanneer bronwebsites of PDF-templates zonder waarschuwing hun lay-out wijzigen.

Onderzoek specifiek:
1. Schending van Exchangeability: Standaard Split Conformal Prediction en Conformal Risk Control (Angelopoulos et al., 2022/2024) steunen op uitwisselbaarheid (exchangeability). Analyseer hoe Adaptive Conformal Inference (ACI, Gibbs & Candès), Conformal PID Control (Angelopoulos, Candès, Tibshirani, 2023) en Conformal Test Martingales (Vovk) presteren bij plotselinge stapsgewijze template-shifts versus geleidelijke drift.
2. Unsupervised Drift-Coupled Thresholds: In productie ontvangt een autonome extractor niet bij elke pagina direct een ground-truth label Y_t (bandit / delayed feedback). Hoe koppelen we een ongesuperviseerde drift-statistiek in de 256d EmbeddingGemma 2 ruimte (zoals de Stein Discrepancy, Maximum Mean Discrepancy [MMD] of regularized Mahalanobis-afstand van het pagina-centroïde) wiskundig geldig aan de risicodrempel lambda_t voordat menselijke labels binnenkomen?
3. Non-Monotone Beslisregels: Recente bewijzen (2025/2026) tonen aan dat niet-monotone verliezen standaard CRC kunnen breken. Hoe garanderen we een harde bovengrens op de False Acceptance Rate (FAR <= alpha) voor de drievoudige ACRE-beslisruimte {EXECUTE, CLARIFY, ESCALATE}?
4. Formuleer een online update-regel met O(1) geheugen en < 0.2 ms rekentijd per document.
```

---

### Deep Research Prompt 5: Spectral Graph Wavelets op 2D Delaunay Document-Triangulaties (Richting #23 & H5)

```text
Voer een diepgaand onderzoek uit naar parameter-vrije (of ultra-lichtgewicht) geometrische graaf-methoden voor het modelleren van 2D ruimtelijke lay-out-relaties in webpagina's, formulieren en tabellen op basis van bounding-box coördinaten (x, y, w, h) en lokale tekst-embeddings, zonder gebruik te maken van zware Graph Neural Networks (GNNs) of breekbare DOM/XPath-bomen.

Onderzoek specifiek:
1. Planaire Constructie: Vergelijk Delaunay-triangulatie, Gabriel-grafen, Relative Neighborhood Graphs (RNG) en k-NN grafen op 2D bounding-box randafstanden voor het reconstrueren van leesvolgorde, formulier-paren (label -> waarde) en tabel-rasters (rij- en kolom-uitlijning) onder ernstige DOM- en CSS-mutaties.
2. Anisotrope Graph Signal Processing: Hoe construeer je een gerichte of anisotrope Graph Laplacian L_x, L_y (die onderscheid maakt tussen horizontale nabijheid en verticale ondergeschiktheid) waarmee de 256d semantische embeddings van omringende anker-labels in gesloten vorm (bijv. via lage-orde Chebychev-polynomen of Heat Kernel diffusie e^{-t L}) over kandidaat-waarden worden gladgestreken?
3. Permutatie-Invariantie in Tabellen: Hoe lost directionele spectrale diffusie het klassieke "permutatie-blindheid" probleem van globale document-embeddings op bij het koppelen van rij-headers en kolom-headers aan de juiste tabelcel (bijv. "Totaal Excl. BTW" vs. "Totaal Incl. BTW")?
4. Geef een concreet algoritmisch ontwerp dat in O(N log N) tijd (< 1 ms voor N=200 DOM-elementen op CPU) draait.
```

---

### Deep Research Prompt 6: Submodular Value-of-Information op Epistemische Factor-Graphs (Richting #24 & H10)

```text
Voer een diepgaand formeel onderzoek uit naar Active Sensing en optimale vraag-/actieselectie onder budget- en kostenbeperkingen op hiërarchische schema's (Directed Acyclic Graphs van veld-afhankelijkheden), toegepast op hybride mens-in-de-loop en multimodale extractiesystemen.

Onderzoek specifiek:
1. Waarom Myopische Shannon-Entropie Faalt: Wanneer een schema hiërarchische afhankelijkheden heeft (bijv. een wortel-veld bepaalt welk sub-schema actief is, of een hoofd-anker op een webpagina fixeert de bounding-box regio van alle detailvelden), kiest ongeconditioneerde Shannon-entropie vaak dure detailvelden met hoge lokale spreiding vóórdat de wortel vaststaat. Hoe modelleren we deze afhankelijkheden als een geconditioneerde Factor Graph of Credal Network?
2. Adaptive Submodularity (Golovin & Krause): Onder welke exacte wiskundige voorwaarden op de waardefunctie f(S) (de verwachte krimp van de conformele voorspelsets over alle schema-velden) is het gretig maximaliseren van de marginale winst per kosteneenheid Delta(a | huidige_staat) / cost(a) bewijsbaar (1 - 1/e)-optimaal?
3. Multimodale Actieruimte: Hoe verenigen we heterogene vervolgacties — zoals (a) een DOM-sectie uitklappen/scrollen (kost: 150 ms, 0 menselijke moeite), (b) een lokale high-res <|image|> crop analyseren (kost: 30 ms), en (c) een CLARIFY-vraag aan een menselijke gebruiker stellen (kost: hoog) — in één gekalibreerde Value-of-Information beslisregel?
4. Geef een exact, polynomiaal uitvoerbaar planningsalgoritme dat zowel weigeringen (refusals) als tegenstrijdige antwoorden (Belnap CONFLICT) veilig afhandelt.
```

---

### Deep Research Prompt 7: Null-Space Projected Closed-Form Memory Adaptation zonder Forgetting (Richting #25 & H2)

```text
Voer een diepgaand wiskundig en algoritmisch onderzoek uit naar closed-form, gradient-vrije online adaptatie van een lineaire of bilineaire beslislaag bovenop bevroren foundation-model embeddings (zoals 256d EmbeddingGemma 2) op basis van enkele menselijke correcties (1 tot 10 voorbeelden), met een strikte garantie van 0% Catastrophic Forgetting op eerder gekalibreerde taken.

Onderzoek en vergelijk specifiek:
1. Null-Space / Orthogonal Projection Updates: Analyseer methoden uit Continual Learning en Model Editing (zoals ROME, MEMIT, Orthogonal Gradient Descent, en Recursive Least Squares met Sherman-Morrison-Woodbury updates) toegepast op een compacte bilineaire kop f(u, v) = u^T W v. Hoe projecteren we een rank-1 correctie-update Delta_W voor een nieuw paar (u_new, v_target) exact in het orthogonale complement (de nulruimte) van een referentie-matrix van kalibratie-ankers U_cal?
2. Outlier & Poisoning Gating: Welke statistisch robuuste criteria (zoals leverage scores, Mahalanobis-afstand of conformele p-waarden) kunnen vóór de rank-1 update verifiëren of een menselijke correctie een legitieme domein-shift is of een foutieve annotatie (label noise), zodat de geheugenbank niet vergiftigd raakt?
3. Conformal Calibration Preservation: Onder welke exacte wiskundige voorwaarden blijft een eerder gekalibreerde Conformal Risk Control drempel lambda geldig na een null-space geprojecteerde rank-1 update, zonder dat de volledige kalibratieset opnieuw geëvalueerd hoeft te worden?
4. Lever de exacte matrix-vergelijkingen, numerieke stabiliteitsvoorwaarden (Tikhonov/ridge regularisatie bij bijna-collineaire vectoren) en tijdscomplexiteit op CPU.
```
