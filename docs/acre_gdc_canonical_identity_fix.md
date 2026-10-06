# ACRE-GDC v0.1.1 — Canonical Identity Fix

## Root cause

The GDC graph mixed anonymous benchmark identities such as `item_04` with
physical Minecraft identities such as `phantom_membrane`. Mining candidates
used `drop_alias`, while goals and recipe outputs used physical names. The
backward graph therefore failed to connect known causal chains and reported
`REGIME_C_NO_PATH` with an empty frontier.

## Canonical namespace

ACRE reasoning now uses the adapter-provided alias namespace (`item_01`,
`tool_01`, and so on). Physical names remain available for diagnostics and
are translated only at the environment boundary.

## Affected fields

- Goal targets and completion observations
- Inventory observations
- Action candidate inputs, outputs, expected effects, and preconditions
- Persisted hypothesis and skill entity fields
- Causal operations and frontier traversal

Candidate IDs and operation IDs are preserved; they are epistemic identities,
not entity names.

## Adapter mapping and migration

`CanonicalIdentityService` accepts alias-to-physical mappings and supports
physical-to-canonical, alias-to-canonical, and canonical-to-canonical lookup.
Warm memory is normalized on load, with original/canonical migrations exposed
in telemetry. Physical inventory is retained as `inventory_physical`; GDC
consumes the canonical `inventory` view.

## Files changed

- `src/acre/core/identity.py`
- `src/acre/core/goal_relevance.py`
- `src/acre/benchmarks/agents/qwen_plan_executor.py`
- `scripts/run_gdc_validation.py`
- `tests/test_canonical_identity.py`

## Regression coverage

The focused tests cover alias equivalence, one-hop/multi-hop frontier
construction, persisted skill normalization, duplicate causal identities,
physical goal completion, and canonical world-shift frontier repair.

The canonical result directory is now reserved for the latest fully completed
run. The current A–F run is identified in every relevant CSV row and trace by
`run_id=gdc-20261003T145910Z` and
`gdc_version=ACRE-GDC-v0.1.1-canonical-identity`; older partial or stale
summaries are not treated as current evidence. The pre-fix empty-frontier
behavior is documented as historical evidence in the handoff, while the
current result directory contains the post-fix A–F artifacts only.
