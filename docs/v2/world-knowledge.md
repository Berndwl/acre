# Persistent world knowledge

World knowledge is stored separately from run state and is scoped by workspace, environment, subject, relation, conditions, and applicability metadata. It keeps sources, support and contradiction counts, and first/last observation times.

Only verified evidence may be written when `learning_policy.write_world_knowledge` is enabled. A first matching observation is `OBSERVED`; repeated matching evidence promotes it to `SUPPORTED`. A differing verified value marks the record `CONFLICTED`. Supported or verified records may hydrate later runs when environment and applicability match.

`max_age_seconds` is evaluated per record. Expired knowledge becomes `STALE` and is not reused. This avoids a global freshness threshold.

Current limitation: promotion is a transparent count-based alpha policy, not calibrated trust. Cross-run reduction is covered by a focused test (third run avoids a repeated read); broad drift and poisoning matrices remain pending.
