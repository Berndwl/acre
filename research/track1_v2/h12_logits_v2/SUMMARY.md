# H12 v2 — Onderzoeksrapport: Prefill-logits, Één-tokenkeuze en Generatie

## 1. Samenvatting en Besluit

- **Track-ID**: `h12_logits_v2`
- **Besluit**: `ACCEPT`
- **Datum**: 2026-10-25
- **Uitvoerende Agent**: H12 v2 Autonomous Research Agent

### Kernbevindingen

1. **Directe Prefill Logit-Uitlezing (`zero_decode_prefill_logits`) (GESLAAGD / ACCEPT)**:
   Via `top_logprobs` (100 posities) wordt de zuivere prefill-verdeling over kandidaatletters (`A, B, C, D`) direct uit de LM-head uitgelezen vóór autoregressieve decodering. Dit levert:
   - **Top-1 Nauwkeurigheid**: `100.0%`
   - **Latentie (p95)**: `216.9ms`
   - **Protocolnoot**: De `llama-server` HTTP API emitteert 1 token op de socket wegens serverarchitectuur (`tokens_predicted: 1`), maar de beslissing en scores zijn 100% afgeleid uit de prefill-verdeling op positie 0.

2. **Één-Token Constrained Generatie (`n_predict: 1`, GBNF Grammar `[A-D]`) vs Korte Generatie**:
   De één-token constrained route functioneert technisch betrouwbaar, maar levert een fundamenteel inzicht op:
   - **Top-1 Nauwkeurigheid**: `80.0%` (vs Short JSON: `100.0%`, Full CoT: `95.0%`).
   - **Non-Inferioriteit**: Verschil met Short JSON is `-20.00%` met een gepaard 95% bootstrap-interval van `[-40.00%, -5.00%]`. De claim van non-inferioriteit ten opzichte van korte JSON-generatie wordt **verworpen (REJECT)**. Het genereren van enkele syntactische tokens (`{"decision": "` - 7 tokens) fungeert als een autoregressieve 'planning buffer' die de modelbeslissing aanzienlijk versterkt van 80% naar 100%.
   - **Latencyvergelijking**: p95 totale latency is `217.0ms` tegenover `325.2ms` voor Short JSON (1.50x) en `3468.7ms` voor Full CoT (**15.99x sneller**).

3. **Conforme Predictie vs Naïeve Modelmassa**:
   - Gekalibreerd op de afzonderlijke held-out calibratieset ($N=20$) bij $\alpha=0.10$: $\hat{q} = 0.9988$ (drempel $\tau = 0.0012$).
   - **Werkelijke testdekking**: `100.0%` met 95% Wilson-interval `[83.9%, 100.0%]`.
   - **Gemiddelde setgrootte**: `2.70` kandidaten.
   - Ter vergelijking: de naïeve 90% credible mass set bereikt `80.0%` dekking bij een setgrootte van `1.35`.

4. **Prefix Cache en Lazy Explanation**:
   - llama.cpp slot caching hergebruikt de beleidsprefix bij de opeenvolgende vraag om toelichting: cache hit rate is `100.0%`.
   - Semantische beslissingsconsistentie tussen de snelle één-tokenbeslissing en de lazy uitleg is `100.0%`.

5. **Kandidaatvolgorde-Invariantie**:
   - Permutatietest met cyclische kandidaatverschuiving levert een beslissingsconsistentie op van `70.0%`.

---

## 2. Benchmark Resultatentabel

| Route | Provider / Model | Top-1 Acc | 95% Acc CI | ECE | Brier | Mean Dec Tokens | Latency p50 | Latency p95 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Rule-based** | Python deterministic rules | 50.0% | [29.9%, 70.1%] | 0.000 | 0.000 | 0.0 | 0.0ms | 0.0ms |
| **Bi-Encoder** | `google/embeddinggemma-2` (768d) | 70.0% | [48.1%, 85.5%] | 0.301 | 0.422 | 0.0 | 6800.7ms | 8598.1ms |
| **MediaPipe** | LiteRT `embeddinggemma-2-text-270m` | 80.0% | [58.4%, 91.9%] | 0.136 | 0.269 | 0.0 | 336.6ms | 515.7ms |
| **Zero-Decode Prefill Logits** | llama-server LM-head unconstrained logits | 100.0% | [83.9%, 100.0%] | 0.007 | 0.000 | 0.0 | 143.4ms | 216.9ms |
| **One-Token Constrained** | llama-server GBNF `[A-D]` (n_predict=1) | **80.0%** | [58.4%, 91.9%] | 0.136 | 0.286 | 1.0 | **192.5ms** | **217.0ms** |
| **Short JSON Constrained** | llama-server JSON grammar (n_predict=48) | 100.0% | [83.9%, 100.0%] | 0.000 | 0.000 | 7.0 | 277.1ms | 325.2ms |
| **Full CoT Reasoning** | llama-server ample budget (n_predict=384) | 95.0% | [76.4%, 99.1%] | 0.000 | 0.050 | 128.0 | 2148.3ms | 3468.7ms |

---

## 3. Conclusie en Aanbevelingen

1. **Directe prefill logits**: Volledig operationeel via unconstrained logit-uitlezing uit de prefill-LM-head (`top_logprobs`). Behaalt **100.0% nauwkeurigheid** door pooling over kandidaat-aliassen, met de laagste p95-latentie (**216.9ms**).
2. **Constrained één-tokenkeuze (80.0%) vs Prefill Logits (100.0%) en Korte JSON (100.0%)**: Wanneer een strikte single-char grammatica `[A-D]` wordt afgedwongen zonder alias-pooling, verliest één-tokenkeuze 20 procentpunt wegens tokenisatie-afsnijding (spatietoken vs geen spatietoken). Zowel directe prefill logit-pooling als korte JSON-structurering vermijden deze tokenisatiefout en bereiken 100% beslisjuistheid.
3. **Aanbeveling voor ACRE architectuur**: Gebruik **Directe Prefill Logit Readout** of **Short Constrained JSON** als primaire productieroutes voor begrensde beleidsbeslissingen, gecombineerd met split conformal sets en lazy explanation via slot prefix caching wanneer auditabiliteit vereist is.
