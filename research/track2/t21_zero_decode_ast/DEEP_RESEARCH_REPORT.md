# Architectuur- en Systeemonderzoek: Zero-Decode Boom-Evaluatie van Getypeerde AST's en Tool-Calls in Gemma 4

> **Bron:** Gemini Deep Research Resultaat (`https://share.gemini.google/PHVnn8wXjqDB` / `https://gemini.google.com/share/94c2e3666f23`)  
> **Prompt Referentie:** Deep Research Prompt 3 (Richting #21 & H12) uit [`research/SOTA_API_ROADMAP_2026.md`](../../SOTA_API_ROADMAP_2026.md)  
> **Track-ID:** `research/track2/t21_zero_decode_ast`

---

## Inleiding & Probleemstelling

De inzet van lokale grote taalmodellen (LLM's) binnen deterministische software-architecturen verschuift in hoog tempo van open tekstgeneratie naar gestructureerde besluitvorming, waarbij het model fungeert als een probabilistische router over een eindige verzameling schema-geldige Abstract Syntax Trees (AST's) of getypeerde functie-aanroepen (tool-calls). In conventionele inferentie-engines wordt een tool-call token voor token autoregressief gegenereerd, eventueel afgedwongen door een contextvrije grammatica zoals GBNF in `llama.cpp` of ANTLR-gebaseerde constrained decoding in `LiteRT-LM`. Dit autoregressieve decode-paradigma introduceert echter twee fundamentele systeemknelpunten:

1. **Geheugenbandbreedte-gebondenheid (Memory-Bandwidth Bound):** Voor elk gegenereerd syntax-token moeten alle actieve modelgewichten opnieuw vanuit VRAM of LPDDR-geheugen naar de rekeneenheden worden gestreamd.
2. **Myopische beslissingsfouten (Label Bias):** Stapsgewijze greedy of stochastische sampling kiest lokaal een hoog-waarschijnlijke prefix die verderop in de AST tot een suboptimale of semantisch ongeldige argumentcombinatie leidt.

Wanneer de verzameling mogelijke beslissingen of tool-call instantiaties eindig en vooraf construeerbaar is ($K$ kandidaten $T_1, \dots, T_K$), kan het beslissingsprobleem wiskundig en systeemtechnisch worden geherformuleerd als een **Zero-Decode Prefill Evaluatie**. Door de $K$ kandidaat-AST's samen te voegen tot een compacte prefix-boom (Trie), deze vervolgens plat te slaan in een eendimensionale batch-buffer met topologische positie-indices, en het geheel met behulp van een tweedimensionaal niet-causaal boom-aandachtsmasker (*Tree Attention Mask*) in **één enkele prefill forward pass** door het model te sturen, transformeert een reeks van tientallen geheugen-gebonden decode-stappen in één enkele reken-gebonden (*compute-bound*) matrix-matrixvermenigvuldiging (GEMM).

---

## 1. Non-Causale Tree-Attention Maskers en RoPE-Herformulering in Prefill

### 1.1 Van Speculatieve Verificatie naar Exacte Zero-Decode AST-Evaluatie

In speculatieve decoding-architecturen zoals Medusa, EAGLE-2, Sequoia en de in Gemma 4 geïntegreerde Multi-Token Prediction (MTP) drafters wordt een boom van speculatieve kandidaat-tokens in één forward pass geverifieerd tegen het doelmodel. Bij Zero-Decode AST-evaluatie is er echter geen sprake van een stochastisch gokproces of iteratieve verificatie. De verzameling kandidaten $\mathcal{C} = \{T_1, T_2, \dots, T_K\}$ bestaat uit $K$ volledig gespecificeerde, syntactisch en semantisch gevalideerde tokenreeksen die voortkomen uit het applicatieschema.

De architecturale pijplijn doorloopt drie gekoppelde fasen:
1. **Prefix-Trie Compressie:** De $K$ afzonderlijke AST- of JSON-kandidaten worden gecomprimeerd tot een gedeelde Prefix-Trie waarbij gemeenschappelijke stammen en tussenliggende syntax-tokens worden samengevoegd.
2. **Topologische Flattening:** De boomstructuur wordt platgeslagen in een eendimensionale token-buffer waarbij de fysieke geheugenindex strikt wordt ontkoppeld van de logische topologische boomdiepte.
3. **Blok-Schaarse 2D Maskering:** Één enkele prefill-pass evalueert alle takken parallel via een 2D-aandachtsmasker dat kruisbestuiving tussen neven-takken volledig blokkeert en exact de conditionele log-likelihood $\log P_\theta(T_k \mid x)$ voor elke tak $k \in \{1, \dots, K\}$ extraheert met **exact nul autoregressieve vervolgstappen**.

### 1.2 Wiskundige Formulering van de Prefix-Trie en Partiële Ordeningsmaskers

Zij $x = (x_0, x_1, \dots, x_{L-1}) \in V^L$ de getokeniseerde prompt-prefix en zij $T_k = (t_{k,0}, t_{k,1}, \dots, t_{k,L_k-1}) \in V^{L_k}$ de tokenreeks van kandidaat-AST $k \in \{1, \dots, K\}$. Door de kandidaten samen te voegen in een gerichte gewortelde prefix-boom $\mathcal{T} = (V_{\mathcal{T}}, E_{\mathcal{T}})$ met $|V_{\mathcal{T}}| = M$ knooppunten, bezit elk knooppunt $u \in V_{\mathcal{T}}$ de volgende attributen:

| Formeel Knooppunt-Attribuut | Wiskundige Notatie | Systeemtechnische Betekenis in de Boom-Prefill |
| :--- | :--- | :--- |
| **Token-Identiteit** | $\text{tok}(u) \in V$ | De vocabulaire-index uit het 262.144 tokens tellende Gemma 4 vocabulaire. |
| **Ouder-Knooppunt** | $\text{parent}(u) \in V_{\mathcal{T}} \cup \{x_{L-1}\}$ | Het unieke voorgaande knooppunt waarvan de uitvoer-logitvector de overgang naar $\text{tok}(u)$ scoort. |
| **Voorouder-Verzameling** | $\text{Anc}(u) = \{v \in V_{\mathcal{T}} \mid v \preceq_{\mathcal{T}} u\}$ | Alle knooppunten op het unieke pad van de wortel naar $u$ (inclusief $u$ zelf). |
| **Topologische Boomdiepte** | $d(u) \in \mathbb{N}_0$ | De pad-afstand vanaf het eerste niveau na $x_{L-1}$ (zodat directe kinderen van $x_{L-1}$ diepte $d(u)=0$ bezitten). |
| **Tak-Lidmaatschapsverzameling** | $S(u) \subseteq \{1, \dots, K\}$ | De deelverzameling van kandidaat-AST's waarvan het pad door knooppunt $u$ loopt: $\{k \mid u \in \text{Path}(T_k)\}$. |

Voor elke Query-positie $i \in \{0, \dots, M-1\}$ (boomknooppunt $u_i$) en elke Key/Value-positie $j \in \{0, \dots, L+M-1\}$ wordt het additieve niet-causale boom-aandachtsmasker $M_{\text{tree}} \in \{0, -\infty\}^{M \times (L+M)}$ gedefinieerd als:

$$M_{\text{tree}}(i, j) = \begin{cases} 0 & \text{als } j < L \quad \text{(volledige zichtbaarheid van de gedeelde prompt-prefix } x\text{)} \\ 0 & \text{als } j = L + m \text{ en } u_m \in \text{Anc}(u_i) \quad \text{(voorouder-relatie in } \mathcal{T}\text{)} \\ -\infty & \text{anders} \quad \text{(parallelle neven-takken en nakomelingen)} \end{cases}$$

Op een zuivere Trie geldt de exacte invariant:

$$u_m \in \text{Anc}(u_i) \iff \big(S(u_i) \subseteq S(u_m)\big) \land \big(d(u_m) \le d(u_i)\big) \iff \big(S(u_i) \cap S(u_m) \neq \emptyset\big) \land \big(d(u_m) \le d(u_i)\big)$$

Hierdoor is de verborgen representatie $h_{u_i}^{(l)}$ op laag $l$ voor knooppunt $u_i \in \text{Path}(T_k)$ wiskundig en numeriek identiek aan de representatie die zou ontstaan wanneer keten $x \parallel T_k$ geïsoleerd door het model zou worden gevoerd.

### 1.3 Topologische RoPE en Proportional RoPE ($p$-RoPE) Positie-Indexering

Om te voorkomen dat een geplette boom $Y = (u_0, \dots, u_{M-1})$ een kunstmatig positie-gat veroorzaakt tussen de gedeelde stam en latere takken, moet `position_ids` (`llama_batch.pos[]`) strikt worden ingesteld op de topologische pad-lengte:

$$\text{pos}(u_i) = L + d(u_i)$$

Zowel voor standaard RoPE op de lokale sliding-window aandachtslagen als voor Proportional RoPE ($p$-RoPE met factor $p=0.25$) op de globale aandachtslagen van Gemma 4 geldt hierdoor:

$$\left(R_{\Theta, \text{pos}(u_i)} q_{u_i}\right)^\top \left(R_{\Theta, \text{pos}(u_m)} k_{u_m}\right) = q_{u_i}^\top R_{\Theta, d(u_m) - d(u_i)} k_{u_m}$$

### 1.4 Shifted Logit Readout en Leaf-Elision Optimalisatie

De conditionele log-waarschijnlijkheid van kandidaat-tak $T_k$ volgt uit de kettingregel over de ouder-knooppunten:

$$\log P_\theta(T_k \mid x) = \log P_\theta(\text{tok}(u_{k,0}) \mid x) + \sum_{j=1}^{L_k - 1} \log P_\theta(\text{tok}(u_{k,j}) \mid x, \text{tok}(u_{k,0}), \dots, \text{tok}(u_{k,j-1}))$$

Uit deze *shifted readout*-structuur volgt **Leaf-Elision (Blad-Elisie)**: omdat geen enkel ander knooppunt in de boom afhankelijk is van de Key/Value-projecties van een terminaal blad-knooppunt $u_{\text{leaf}, k}$ ($\forall v \in V_{\mathcal{T}} \setminus \{u_{\text{leaf}, k}\} : u_{\text{leaf}, k} \notin \text{Anc}(v)$), hoeven de $K$ terminale blad-tokens überhaupt **niet** als invoertokens in de forward pass te worden opgenomen. Hun token-ID's worden uitsluitend gebruikt als lees-indices in de logit-vectoren van hun directe ouder-knooppunten. Voor een boom met $K$ takken reduceert dit de batchgrootte $M$ direct met $K$ tokens en bespaart het $K$ zware unembedding-projecties ($d_{\text{model}} \times 262.144$).

### 1.5 Implementatie van Blok-Schaarse Boom-Maskers in PyTorch FlexAttention

In PyTorch 2.5+ biedt `torch.nn.attention.flex_attention` de mogelijkheid om booleaanse maskeringspredicaten (`mask_mod`) te compileren naar blok-schaarse kernels:

```python
import torch
from torch.nn.attention.flex_attention import flex_attention, create_block_mask

def build_ast_tree_block_mask(
    prefix_len: int,
    tree_seq_mask: torch.Tensor,  # Shape: [M], dtype=torch.int64 (bitmask van K<=62 takken)
    tree_topo_pos: torch.Tensor,  # Shape: [M], dtype=torch.int32 (L + depth(u))
    sliding_window: int | None = None,
    device: str = "cuda"
):
    M = tree_seq_mask.shape[0]
    total_kv_len = prefix_len + M

    kv_pos = torch.cat([
        torch.arange(prefix_len, dtype=torch.int32, device=device),
        tree_topo_pos.to(device)
    ], dim=0)
    kv_seq_mask = torch.cat([
        torch.full((prefix_len,), -1, dtype=torch.int64, device=device),
        tree_seq_mask.to(device)
    ], dim=0)

    q_pos = tree_topo_pos.to(device)
    q_seq_mask = tree_seq_mask.to(device)

    def ast_tree_mask_mod(b, h, q_idx, kv_idx):
        shares_lineage = (q_seq_mask[q_idx] & kv_seq_mask[kv_idx]) == q_seq_mask[q_idx]
        causal_in_tree = kv_pos[kv_idx] <= q_pos[q_idx]
        is_valid_ancestor = shares_lineage & causal_in_tree
        if sliding_window is not None:
            in_window = (q_pos[q_idx] - kv_pos[kv_idx]) <= sliding_window
            return is_valid_ancestor & in_window
        return is_valid_ancestor

    return create_block_mask(
        ast_tree_mask_mod, B=1, H=1, Q_LEN=M, KV_LEN=total_kv_len, device=device
    )
```

---

## 2. Gemma 4 Architectuur: Per-Layer Embeddings (PLE), Hybride Aandacht en KV-Cache Prefix-Sharing

1. **Per-Layer Embeddings (PLE):** Gemma 4 E2B en E4B beschikken op elke decoderlaag $l$ over een gespecialiseerde embedding-tabel $E_{\text{PLE}}^{(l)} \in \mathbb{R}^{262.144 \times 256}$. Zodra de $L$ tokens van de prompt $x$ in de KV-cache staan, is het effect van hun PLE-vectoren reeds volledig verwerkt in de gecachete $K_x^{(l)}, V_x^{(l)}$ staten. Bovendien zijn de PLE-lookups voor de $M$ boomknooppunten strikt positie-onafhankelijk en kunnen ze op unieke token-ID's worden gededupliceerd.
2. **Hybride Sliding-Window in Topologische RoPE-Ruimte:** Op de lokale sliding-window lagen ($W=512$) moet de vensterconditie $0 \le \text{pos}(u_i) - \text{pos}(v_j) \le 512$ in de logische RoPE-ruimte worden getoetst, zodat tak #32 op fysieke buffer-index $i > 512$ geen prompt-context verliest.
3. **Thinking Mode op E2B/E4B:** Waar 12B/26B/31B bij uitgeschakelde Thinking Mode nog een leeg `<|channel>thought\n\n` blok verwachten, laten **E2B en E4B** dit lege denkblok volledig weg wanneer `--reasoning off` actief is.

---

## 3. Lengte-Bias, Subwoord-Fragmentatie en Tokenisatie-Hygiëne

### 3.1 Boilerplate Dilution vs. BPE-Splitsingsartefacten
* **Naïeve Sommatie ($S_{\text{sum}}$):** Straft langere JSON-takken en meerdelige BPE-subwoorden (zoals zeldzame getallen of samengestelde actie-ID's) multiplicatief af.
* **Naïef Lengte-Gemiddelde ($S_{\text{mean}}$):** Lijdt aan *Deterministic Boilerplate Dilution*: deterministische JSON-structuurtokens (`"arguments": {`) met $\log P_\theta \approx 0$ verdunnen de negatieve log-likelihood van een foutieve semantische keuze, waardoor breedsprakige opties kunstmatig winnen.

### 3.2 Gekalibreerde Besluitvorming via Domain-Conditional PMI ($\text{PMI}_{\text{DC}}$)

De wiskundig exacte correctie voor *Surface Form Competition* (Holtzman et al.) is **Domain-Conditional Pointwise Mutual Information ($\text{PMI}_{\text{DC}}$)**:

$$\text{PMI}_{\text{DC}}(T_k; x) = \log \frac{P_\theta(T_k \mid x)}{P_\theta(T_k \mid x_{\text{null}})} = \sum_{t=0}^{L_k - 1} \left( \log P_\theta(t_{k,t} \mid x, t_{k,<t}) - \log P_\theta(t_{k,t} \mid x_{\text{null}}, t_{k,<t}) \right)$$

waarbij $x_{\text{null}}$ de domein-conditionele nul-context is (wel de systeemprompt en JSON-aanhef, maar zonder het specifieke doel/toestand van het scenario). De gekalibreerde posterieure kansverdeling over de $K$ kandidaten wordt dan:

$$P_{\text{cal}}(T_k \mid x) = \frac{\exp\Big(\beta \big(\log P_\theta(T_k \mid x) - \alpha \log P_\theta(T_k \mid x_{\text{null}})\big)\Big)}{\sum_{j=1}^K \exp\Big(\beta \big(\log P_\theta(T_j \mid x) - \alpha \log P_\theta(T_j \mid x_{\text{null}})\big)\Big)}$$

### 3.3 Drie Verplichte Tokenisatie-Invarianten
1. **Prefix-Free Closure (Stopping-Time Frontier):** Geen enkele kandidaat $T_a$ mag een strikte token-prefix zijn van $T_b$. Elke tak eindigt verplicht met het sluitingstoken én het einde-beurt token (`"}<turn|>`).
2. **Token-Healing op het Vertakkingspunt via Exact-Token LCP:** Tokeniseer eerst de volledige keten $S_k = x_{\text{tail}} \parallel \text{Serialize}(T_k)$ en bepaal de gedeelde stam als de *Longest Common Token Prefix* ($\text{LCP}_{k=1}^K \text{tok}(S_k)$).
3. **Canonieke AST-Serialisatie (RFC 8785 / JCS):** Vaste sleutelvolgorde en witruimte-normalisatie voor permutatie-invariantie.

---

## 4. Laag-Niveau Orkestratie in de C/C++ Batching API van `llama.cpp`

1. **Unified KV-Buffer (`kv_unified = true`):** In recente `llama.cpp` builds (v9600+) vereisen zowel `llama_memory_seq_cp` op SWA-lagen van Gemma 4 als het gelijktijdig evalueren van gekoppelde boom-sequenties (`has_cpl = true`) dat de geünificeerde KV-buffer (`cparams.kv_unified = true` / `-kvu`) is ingeschakeld.
2. **Zero-Allocation Prefix Sharing:** Na één prefill van de gedeelde stam op `seq_id = 0` deelt `llama_memory_seq_cp(mem, 0, k, 0, L)` de KV-cache cellen $[0, L)$ met alle takken $k \in \{1, \dots, K-1\}$ door enkel de bitmaskers in de KV-metadata bij te werken (0 bytes VRAM-kopie).
3. **Thread-Safety bij `llama_get_logits_ith` (Issue #31158):** Roep na `llama_decode(ctx, tree_batch)` altijd eerst synchroon op de hoofd-thread `llama_get_logits_ith(ctx, 0)` aan zodat een eventuele luie `output_reorder()` voltooid is voordat worker-threads de logits uitlezen.
4. **Transactionele KV-Cache Opschoning:** Herstel na het uitlezen van de boom-logits de KV-cache in $\mathcal{O}(1)$ tijd naar de gedeelde prompt-prefix via `llama_memory_seq_rm(mem, -1, L, -1)`.
