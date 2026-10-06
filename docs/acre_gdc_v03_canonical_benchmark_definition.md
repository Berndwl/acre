# ACRE-GDC v0.3 — Canonical Benchmark Definition

## Revision policy

The final certification uses only physically valid canonical scenarios. Historical invalid or confounded runs remain preserved and are never mixed into the certification denominator.

## Test C revisions

### Historical invalid C

- Scenario hash: `a017347f9fb4ca51`
- Two finite quartz nodes
- Minimum route demand: four quartz
- Verdict: `SUPERSEDED / BENCHMARK INVALID — BENCHMARK_RESOURCE_INFEASIBLE`

The old trace is useful for resource-feasibility diagnosis only. It is not an ACRE capability failure and is excluded from final certification.

### Corrected canonical C

- Scenario hash: `a617bc195fe91410`
- Four finite quartz nodes
- Minimum route demand: four quartz
- Slack: zero
- Verdict: valid canonical benchmark

Frozen v0.3 solves this version in 16 steps with 2 LLM calls.

## Test D revisions

The canonical D definition is the corrected `persist_L3_s401_ep3_Z` world-shift case with exposed scoreboard metadata and satisfiable post-shift physical resources.

- Scenario hash: `b6079d5f77003452`
- Verdict: valid canonical benchmark

Historical D traces from the earlier missing-scoreboard/impossible-resource configuration are `SUPERSEDED / BENCHMARK CONFOUNDED` and are not used as final certification evidence.

## Canonical A–F hashes

| Test | Scenario | Hash |
|---|---|---|
| A | `persist_L2_s401_ep2_Y` | `81f81e14f500c942` |
| B | `persist_L2_s402_ep2_Y` | `ee0316a5f255fb96` |
| C | `persist_L4_s401_ep2_Y` | `a617bc195fe91410` |
| D | `persist_L3_s401_ep3_Z` | `b6079d5f77003452` |
| E | `persist_L2_s401_ep4_W` | `724cbeb58ff8df72` |
| F | `persist_L2_s501_ep1_X` | `b4b9445eea51fab9` |

