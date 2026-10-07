# Capability discovery

`POST /v1/capabilities/discover` inspects which registered capabilities are relevant. It never executes or authorizes one.

```json
{
  "query": "Where did shipment SH-381 get stuck?",
  "groups": ["logistics.shipping"],
  "allowed_operations": ["READ"],
  "denied_operations": ["DELETE"],
  "top_k": 8,
  "strategy": "HYBRID"
}
```

The runtime applies workspace visibility, `discovery_enabled`, group scope, CRUD policy and static high-impact filtering before lexical or semantic ranking. Deny rules win. Returned scores are ranking diagnostics, not confidence, permission or proof.

Strategies are `LEXICAL`, `SEMANTIC` and `HYBRID`. Semantic retrieval uses the configured OpenAI-compatible embeddings endpoint. If that provider is unavailable, production discovery falls back to lexical retrieval and records the fallback. No embedding vectors or hidden reasoning are returned.

Limits: `top_k` is 1–50; the default is 8. Discovery examples are limited to five strings of 240 characters. Retrieval quality depends on metadata quality.

The Public API remains unchanged at 35 operations; there is no `/rerank` endpoint. A deployment may internally evaluate a dedicated cross-encoder after hard filtering and hybrid retrieval. Optional diagnostics are additive. A reranker score means semantic relevance only—not authorization, confidence, or proof. Provider failure preserves the bounded hybrid order.

