# ACRE-GDC v0.2 Trace Comparison

Representative traces are stored in the v0.2 result directory.

## Test D

The control spends its horizon in epistemic VOI/movement and never creates the post-shift goal item. The v0.2b trace is goal-directed through the pre-shift chain, records the first blocked `synth_01`, enters `REGIME_R_REPAIR`, mines the revised input, executes the corrected transform, and completes synthesis at step 20.

Repair telemetry for D: `goal_frontier_version=7`, `repair_actions=9`, `stale_path_actions_after_invalidation=6`, and `quantity_revision_events=7` as emitted by the current feature-gated implementation. The stale-path count is intentionally reported rather than hidden: recovery succeeds, but the repair controller still spends several actions outside the active frontier before settling.

## Test C

The trace confirms that all required operations are proposed, but the agent remains unable to settle the deep chain after conflicting/blocked station choices. It reaches horizon 60 without the goal. See the separate Gate 1 audit for the action-space evidence.

Trace files: [Test D GDC trace](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_gdc_v02/trace_persist_L3_s401_ep3_Z_ACRE-GDC.jsonl), [Test C GDC trace](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_gdc_v02/trace_persist_L4_s401_ep2_Y_ACRE-GDC.jsonl).
