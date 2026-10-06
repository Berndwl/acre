# ACRE-DRIG v0.4 — overview

ACRE-DRIG v0.4 replaces the v0.3 semantic proxies with actual local neural inference while leaving the ACRE core and the v0.3 `DRIGSelector` byte-frozen.

Two genuinely different local model tiers were evaluated sequentially on one RTX 5070 Ti:

- smaller available tier: Gemma 4 12B Q4_K_M;
- larger tier: Qwen3.8 27B IQ4_XS.

The labels `LOCAL_SMALL` and `LOCAL_LARGE` describe their relative experimental tiers. Exact parameter counts and quantizations remain visible in every artifact. No distinct intermediate tier was present, and no remote provider was configured; those conditions are marked blocked rather than simulated.

Primary conditions use temperature 0, 1024-token context, strict JSON schema, `reasoning_effort=none`, equivalent visible information and ten fixed anti-gaming instances per domain/condition. Prompt rephrasing and a temperature-0.4 subset were run only after the fixed primary matrix.

The five v0.3 domains and their development/held-out split are unchanged. No real-model result was used to retune the selector.

