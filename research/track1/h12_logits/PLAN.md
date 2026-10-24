# Onderzoeksplan H12: Beslissen uit prefill/logits zonder vrije decode (Zero-Decode Bridge)

**Track-ID**: `h12_logits`  
**Datum**: 2026-10-24  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/COMMON.md`  

---

## 1. Onderzoeksvraag en Hypothese

### 1.1 Onderzoeksvraag
> *Kan een bestaande single-pass/logit-keuzeroute complexe begrensde beslissingen sneller afhandelen dan vrije of constrained generatie, en wanneer heeft een klein embeddingmodel al genoeg kwaliteit?*

### 1.2 Geclaimde Hypothese in `research-track1.md` (H12: Zero-Decode Bridge)
In het Gemini-rapport (`research-track1.md`, paragraaf 3 en H12) wordt gesteld:
- Voor complexe beleidsvragen waar een 270M bi-encoder net te weinig redeneerdiepte heeft, duurt het genereren van een volledige Chain-of-Thought met een lokaal 4B-model op CPU te lang.
- De "Zero-Decode Bridge" zou gebruikmaken van de "Single-pass Logits (Gemma 4) backend van MediaPipe Decision Maker": tijdens prewarm worden beleid en schema als KV-cache prefix vastgelegd.
- Gemma-4-E4B zou slechts één prefill forward pass uitvoeren over bewijs-nodes en direct de gekalibreerde logit-verdeling over de toegestane beslis-tokens uitlezen zonder decode-stappen.
- Pas wanneer de gebruiker om verantwoording vraagt ("Lazy Explanation Decoding"), wordt vanuit *exact dezelfde* KV-cache de uitleg gestreamd.
- **Kwantitatief falsificatiecriterium**: Meer dan 3 procentpunt lagere beslisaccuratesse op beleidsvragen dan volledige CoT-generatie van Gemma-4-E4B.

---

## 2. Compatibiliteitsaudit & Primaire Bronnen

Vóór implementatie en meting is een feitelijke audit uitgevoerd van de daadwerkelijk aanwezige runtimes, modellen en C-API's in de repository:

1. **Gemma 4 E4B Implementatie**:
   - Aanwezig: `C:/llamacpp/unsloth/models--unsloth--gemma-4-E4B-it-qat-GGUF/.../gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf` (4.20 GB, vocab 262,144, n_ctx 4096).
   - Server: `llama-server.exe` versie 9601 (4c6595503), actief op `http://127.0.0.1:1237`.
   - Tokenizer: BPE tokenizer ingebouwd in GGUF metadata via llama.cpp.

2. **MediaPipe Decision Maker Implementatie**:
   - Aanwezig: `.cache/genui-models/gemma-decision/embeddinggemma-2-text-270m.litertlm` (LiteRT flatbuffer, ~270M parameters).
   - Python-bindingen en C-runtime: `.cache/genui-decision-deps/mediapipe/tasks/python/decision/decision_maker.py` en `libmediapipe.dll`.
   - C-functies: `MpDecisionMakerCreate`, `MpDecisionMakerEvaluateChoice`, `MpDecisionMakerPrewarmChoice`, `MpDecisionMakerClose`.
   - **Vastgesteld feit A**: Er bestaat in MediaPipe Decision Maker *geen* "Single-pass Logits (Gemma 4)" backend; MediaPipe draait uitsluitend de LiteRT embedding-modellen (`embeddinggemma-2-text-270m.litertlm`).
   - **Vastgesteld feit B**: De MediaPipe Decision Maker C-API heeft *geen* generatieve token-decode of stream-uitleg interface; het is puur een ranking-/keuzeroute over candidate keys.
   - **Vastgesteld feit C**: *Geen KV-cache overdracht mogelijk*: llama.cpp en MediaPipe LiteRT zijn twee totaal gescheiden processen en runtimes met verschillende geheugenindelingen. Er kunnen geen activaties of KV-caches tussen beide worden gedeeld.

3. **llama.cpp Prefill Logits & Prefix Caching**:
   - llama-server ondersteunt via `/completion` evaluatie met `n_predict: 1`, `grammar: "root ::= [ABCD]"`, en levert `completion_probabilities` met `top_logprobs`.
   - llama-server ondersteunt *slot-based prompt caching*: een vervolgvraag met identieke prefix hergebruikt de bestaande KV-cache in hetzelfde slot (`cache_n` hit), waardoor lazy explanation decoding binnen llama.cpp wél empirisch realiseerbaar is.

---

## 3. Begrensde Beslissingen & Multi-Token Scoring

### 3.1 Single-Token Alias Routing (Zero-Decode Mode)
De prompt formatteert kandidaten als discrete lettertokens ($A, B, C, \dots$):
$$\mathcal{Y} = \{A, B, C, D\}$$
De model prefill berekent direct de logit $z(y)$ voor $y \in \mathcal{Y}$. De ruwe kans is:
$$P(y \mid x) = \frac{\exp(z(y) / T)}{\sum_{y' \in \mathcal{Y}} \exp(z(y') / T)}$$

### 3.2 Label Bias Correctie (Prior Normalisatie)
LLMs vertonen inherente voorkeuren voor specifieke tokens (bv. 'A' boven 'B'). Om deze bias te corrigeren, berekenen we de ongeconditioneerde prior $P_{\text{prior}}(y)$ via een neutrale prompt zonder context:
$$\text{score}(y \mid x) = \log P(y \mid x) - \log P_{\text{prior}}(y)$$
De gekalibreerde besliskans is de softmax over deze gecorrigeerde log-scores.

### 3.3 Multi-Token Label Scoring
Voor kandidaten met samengestelde identifiernamen ($c = [t_1, t_2, \dots, t_L]$) vereist exacte scoring de sequentiële log-waarschijnlijkheid genormaliseerd naar lengte:
$$\text{norm\_loglik}(c) = \frac{1}{L^\alpha} \sum_{i=1}^L \log P(t_i \mid x, t_{<i})$$
met lengtestraf $\alpha \in [0.5, 1.0]$. In true *zero-decode* (1 forward pass) kunnen alleen kandidaten worden onderscheiden waarvan de unieke discriminante token in de eerste positie ligt; voor volledige multi-token identificatie is alias-mapping naar single-token $A/B/C/D$ de enige route die zero-decode behoudt.

---

## 4. Vier Te Vergelijken Routes

1. **Route 1: Embedding-keuze (Bi-Encoder)**
   - `EmbeddingGemma2ChoiceProvider` (of lokale sentence-transformers / bi-encoder embedding cosine similarity tussen instructie+context en kandidaten).
   - Minimale compute, extreem lage latency, maar beperkte logische redeneerkracht.

2. **Route 2: Echte MediaPipe Decision Maker (LiteRT)**
   - `MediaPipeEmbeddingGemma2DecisionProvider` via `embeddinggemma-2-text-270m.litertlm` en C-API `ChoiceQuestion`.
   - Biedt ingebouwde prior-normalisatie en prediction-set selectie.

3. **Route 3: Gemma 4 E4B Zero-Decode Logit Bridge (llama.cpp)**
   - Prefill forward pass via `llama-server.exe` met grammar-beperking op keuzetoken.
   - 0-decode / 1-token evaluatie, logprobs uitlezing en prior bias correctie.
   - Inclusief lazy explanation benchmark: meting van prompt caching (`cache_n`) versus een koude herstart.

4. **Route 4: Gemma 4 E4B Volledige Constrained / CoT Generatie (llama.cpp)**
   - Volledige autoregressieve generatie (redenering + gestructureerde JSON / keuzetoken).
   - Sterkste generatieve baseline; hoogste redeneercapaciteit maar hoogste latency.

---

## 5. Dataset en Splits

We construeren een getrapt beleidsbeslisbenchmark (`PolicyDecisionBenchmark`) bestaande uit 60 realistische ACRE scenario's:
- **Tier 1 (Semantic Intent, 20 items)**: Directe semantische categorisatie van intentie en UI-doel (waar bi-encoders traditioneel sterk zijn).
- **Tier 2 (State-Conditioned Policy, 20 items)**: Beslissingen afhankelijk van expliciete toestandskenmerken (zoals `STALE` inventory, `CONFLICT` tussen sensoren, ontbrekende parameters die `CLARIFY` vereisen versus `EXECUTE`).
- **Tier 3 (Multi-Condition & Negative Constraints, 20 items)**: Complexe beleidsregels met ontkenningen ("alleen uitvoeren mits autorisatie én niet geblokkeerd"), waarin bi-encoders falen door lexicale overlap.

### Splits:
- **Train / Few-Shot Calibration Split**: 20 scenario's (stratified: 6/7/7)
- **Dev Split**: 10 scenario's (stratified: 3/3/4)
- **Test Split**: 30 scenario's (stratified: 10/10/10) — uitsluitend gebruikt voor de finale gerapporteerde evaluatie.

---

## 6. Pre-Geregistreerde Succes- en Falsificatiecriteria

1. **Falsificatiecriterium (Accuratesse)**:
   - Als $\text{Acc}(\text{Zero-Decode Logits}) < \text{Acc}(\text{Full CoT}) - 3.0\%$, dan is de hypothese dat zero-decode CoT kan vervangen **GELOIJST / NIET ONDERSTEUND** (`NOT_SUPPORTED`).
   - Als $\text{Acc}(\text{Zero-Decode Logits}) \ge \text{Acc}(\text{Full CoT}) - 3.0\%$, dan is de hypothese **ONDERSTEUND** (`SUPPORTED`).

2. **Grens van het Embeddingmodel**:
   - We meten op welk Tier (Tier 1 vs Tier 2 vs Tier 3) het 270M embeddingmodel faalt ten opzichte van Gemma 4 E4B. Hypothese: Embeddingmodel is competitief op Tier 1 (>80%), maar faalt substantieel op Tier 2/3 (<50%).

3. **Latency en Compute**:
   - Volledige end-to-end latency meting (prompt prefill + decode), apart gerapporteerd voor Cold en Warm.
   - Meting van KV-cache hergebruik bij Lazy Explanation Decoding (`cache_n` hit ratio en latencywinst).
