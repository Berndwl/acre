# ACRE-GDC Resource Feasibility Gate v0.1 — Protocol

## Purpose

This is an evaluator-side falsification gate for the unresolved Test C failure. It determines whether the exact certified world can physically provide the resources required by the known causal route before any finite-resource architecture is added to ACRE.

ACRE-GDC v0.3 is frozen during the initial audit: no changes are made to goal relevance, frontier computation, plan skeleton, partial ordering, VOI, routing, repair, persistence, candidate ranking, or resource behavior.

## Frozen inputs

- Scenario: `persist_L4_s401_ep2_Y`
- Scenario hash: `a017347f9fb4ca51`
- Memory hash: `ff19f0a5e23591b3`
- Preserved controller: v0.3 plan skeleton enabled
- Preserved trace: `results/benchmarks/acre_gdc_v03/trace_persist_L4_s401_ep2_Y_ACRE-GDC-v0.3.jsonl`

## Audit procedure

1. Reconstruct the evaluator-side causal route and recipe quantities.
2. Count initial inventory, placed world sources, station outputs, renewable sources, and reachable adapter actions.
3. Compute `RESOURCE_MARGIN = TOTAL_PHYSICAL_CAPACITY - MIN_REQUIRED`.
4. Replay the ACRE v0.3 trace into a resource ledger.
5. Attribute the failure before changing either ACRE or the benchmark.

## Verdict rules

- Negative capacity margin: `BENCHMARK_RESOURCE_INFEASIBLE`.
- Non-negative capacity plus a failed ACRE route: investigate discovery, overconsumption, reservation, quantity planning, renewability, or reachability.
- Physical source present but no legitimate adapter action: `ADAPTER_RESOURCE_UNAVAILABLE`.

The evaluator calculations are quarantined and are not passed to the ACRE policy.

## Completed gate outcome

The frozen audit returned `BENCHMARK_RESOURCE_INFEASIBLE`. Following the protocol, the benchmark—not ACRE—was minimally repaired, and the exact v0.3 controller was rerun in a separate output directory. The repaired C case passed, so v0.4 finite-resource architecture is not justified by this milestone.
