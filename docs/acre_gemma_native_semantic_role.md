# Gemma's native semantic role

Gemma is not the desktop control plane. ACRE owns target scope, action selection, authorization, execution, verification, recovery, and stopping. Gemma may bind ambiguous text into an already selected argument schema or interpret a screenshot when structured controls are unavailable.

Real LM Studio evidence used `gemma-native`, backed by `google/gemma-4-12b@q4_k_m`, context length 8192. In the argument probe, Gemma correctly extracted:

```json
{"street":"Keizersgracht 1","city":"Amsterdam","postcode":"1015CJ"}
```

Latency was approximately 0.7–0.85 seconds. The model wrapped JSON in Markdown, so `strict_json=false` even though repaired semantic output was correct. The visual probe took approximately 6.8 seconds and correctly enumerated all visible fixture controls. These probes support the narrow semantic role but do not complete the frozen 100-task comparison.
