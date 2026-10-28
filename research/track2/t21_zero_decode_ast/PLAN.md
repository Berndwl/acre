# Onderzoeksplan Track 2 (`t21_zero_decode_ast`): Zero-Decode Boom-Evaluatie van Getypeerde AST's en Tool-Calls op Gemma 4 PLE

**Track-ID:** `t21_zero_decode_ast`  
**Datum:** 2026-10-27  
**Bron:** Gemini Deep Research Resultaat (`https://share.gemini.google/PHVnn8wXjqDB`) — Prompt 3 (Richting #21 & H12 Follow-up)  

---

## 1. Onderzoeksvraag en Hypothesen

### 1.1 Hoofdvraag
> *Kunnen we een eindige verzameling van $K$ volledige, getypeerde JSON/AST-beslissingen in één enkele gekoppelde prefill forward pass (`llama_decode`) evalueren op Google Gemma 4 E4B zonder autoregressieve decode-stappen, en lost Domain-Conditional Pointwise Mutual Information ($\text{PMI}_{\text{DC}}$) daarbij de BPE-splitsingsbias en deterministische JSON-boilerplate-verwatering op?*

### 1.2 Toetsbare Deelhypothesen

1. **Hypothese 1 — Trie-Compressie & Terminal Leaf-Elision ($K=32$ Tool-Calls):**
   - Het samenvoegen van $K=32$ hiërarchisch vertakkende JSON tool-calls in een Prefix-Trie met Exact-Token Longest Common Prefix (LCP) en Terminal Leaf-Elision reduceert het aantal te evalueren boom-tokens van $896$ naar $M=276$ knooppunten (**$\ge 65\%$ tokenreductie**) en elimineert $32$ unembedding-projecties ($d_{\text{model}} \times 262.144$).
2. **Hypothese 2 — Numerieke Equivalentie van Gekoppelde Boom-Prefill (`llama_batch`):**
   - Met `cparams.kv_unified = true`, zero-copy KV-sharing (`llama_memory_seq_cp`), topologische RoPE-diepte $\text{pos}(u_i) = L + d(u_i)$ en tak-lidmaatschapsmaskers `seq_id[i]` levert één gekoppelde `llama_decode`-pass voor elke tak $T_k$ exact dezelfde conditionele log-likelihood $\log P_\theta(T_k \mid x)$ op als $K$ afzonderlijke sequentiële evaluaties (gemiddelde afwijking $|\Delta \ell| < 0.05$ log-prob eenheden per token door FP16/BF16 CUDA-matrixassociativiteit, en **100% rangorde-identiteit**).
3. **Hypothese 3 — Eliminatie van Surface Form Competition via $\text{PMI}_{\text{DC}}$:**
   - Op volledige multi-token JSON-kandidaten zoals `{"decision": "<action_id>"}<turn|>` faalt zowel ruwe log-likelihood sommatie ($S_{\text{sum}}$, door BPE-subwoordsplitsingen zoals `render_barchart` vs `plain_text`) als lengte-gemiddelde ($S_{\text{mean}}$, door deterministische JSON-boilerplate), terwijl **Domain-Conditional PMI** ($\text{PMI}_{\text{DC}}(T_k; x) = \log P_\theta(T_k \mid x) - \alpha \log P_\theta(T_k \mid x_{\text{null}})$) **$\ge 95\%$ Top-1 beslisnauwkeurigheid** behaalt op de bevroren H12-beleidsbenchmark ($N=20$ testscenario's).
4. **Hypothese 4 — Permutatie-Invariantie en Conforme Risicobeheersing:**
   - Omdat elke JSON-tak in de Zero-Decode Trie onafhankelijk als canonieke AST-expressie wordt gescoord op zijn eigen semantische `action_id` (in plaats van op een positie-afhankelijke enkele letter `A/B/C/D`), verbetert de kandidaatvolgorde-invariantie van **70.0%** (in H12 v2 One-Token Constrained) naar **$\ge 95.0\%$**, met behoud van $\ge 90\%$ dekking onder Split Conformal Prediction op de kalibratieset ($N=20$).

---

## 2. Architectuur & Bestandsopzet (`research/track2/t21_zero_decode_ast/`)

- [`DEEP_RESEARCH_REPORT.md`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/DEEP_RESEARCH_REPORT.md): Volledig rapport en wiskundige specificatie uit Gemini Deep Research.
- [`cpp/zero_decode_tree_evaluator.hpp`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/cpp/zero_decode_tree_evaluator.hpp): Productie-gereed C++20 `libllama` header-ontwerp inclusief de fix voor `llama.cpp` Issue #31158 (`output_reorder()` race condition).
- [`trie_compiler.py`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/trie_compiler.py): Prefix-Trie compiler, Canonical Full-String Tokenization, Exact-Token LCP, Terminal Leaf-Elision en 2D Tree-Attention Mask generator (NumPy & PyTorch FlexAttention).
- [`dc_pmi_calibrator.py`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/dc_pmi_calibrator.py): Shifted parent-logit readout en vergelijking van $S_{\text{sum}}$, $S_{\text{mean}}$ en $\text{PMI}_{\text{DC}}$.
- [`libllama_zero_decode.py`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/libllama_zero_decode.py): Directe Python `ctypes` C-ABI engine bovenop `C:\llamacpp\bin\llama.dll` en `ggml-cuda.dll` voor Gemma 4 E4B.
- [`run.py`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/run.py): End-to-end experiment-orchestrator die de 4 hypothesen empirisch toetst op Gemma 4 E4B en `metrics.json`, `result.json` en `SUMMARY.md` genereert.
- [`tests/test_zero_decode_ast.py`](file:///c:/Users/bernd/source/repos/acre/research/track2/t21_zero_decode_ast/tests/test_zero_decode_ast.py): Pytest verificatiesuite voor Trie-compressie, Leaf-Elision, RoPE SWA-maskering, DC-PMI en C-ABI uitvoering.
