# ACRE-MF v0.1: Preregistered Scientific Benchmark Protocol

## 1. Protocol Registration & Invariants

This benchmark protocol was preregistered to prevent post-hoc evaluation tuning, metric cherry-picking, or epistemic leakage.

### Frozen Invariants
1. **Core Freeze**: `src/acre/core/` remains strictly untouched (0 file modifications, 0 line edits).
2. **Epistemic Primitives Frozen**:
   - Belnap 4-valued lattice calculation
   - Hypothesis lifecycle states (`HYPOTHESIZED`, `EMPIRICALLY_SUPPORTED`, `CONTRADICTED`, `CONFLICT`)
   - Predictive world model and mismatch trigger threshold
   - Skill Contracts v2 structure (preconditions, body, postconditions, failure handling)
   - VOI action selection formula
   - Adaptive FAST / MEDIUM / SLOW router logic
3. **No Retrospective Prompt Engineering**: LLM prompts for baselines are fixed prior to evaluation runs.

---

## 2. Scientific Evaluation Tracks

The benchmark assesses agent intelligence across 6 orthogonal axes:

| Track ID | Track Name | Evaluation Mode | Primary Capability Tested |
| :--- | :--- | :--- | :--- |
| **Track A** | Semantic Practical | `SEMANTIC` | High-level goal planning with natural Minecraft semantics |
| **Track B** | Anonymous Discovery | `ANONYMOUS` | Pure causal induction without semantic priors in LLM weights |
| **Track C** | Persistent Learning | `SEMANTIC` | Multi-episode cold $\to$ warm progression and zero-LLM skill reuse |
| **Track D** | Skill Composition | `SEMANTIC` | Hierarchical composition of macro-skills to bridge skill gaps |
| **Track E** | Remapped Transfer | `REMAPPED` | Negative transfer resistance under deceptive isomorphic mappings |
| **Track F** | World Shift | `SEMANTIC` | Online mismatch detection, belief revision, and non-stationary repair |

---

## 3. Evaluated Agent Systems (8 Systems)

1. **Random**: Selects uniformly from available high-level actions (stochastic floor).
2. **Qwen Only**: Zero-shot Qwen prompt given current raw state (semantic prior baseline).
3. **Qwen + Raw Memory**: In-context LLM with full trajectory observation history (raw memory baseline).
4. **ACRE Fresh**: Epistemic core reset at episode start (VOI lookahead without cross-episode persistence).
5. **ACRE Persistent**: Epistemic core maintaining causal DAG across episodes within scenario.
6. **ACRE + Skills**: Persistent memory equipped with Skill Contracts v2 compilation and macro-chaining.
7. **Adaptive ACRE**: Three-tier adaptive router (`FAST` path for known skills, `MEDIUM` path for bounded ambiguity, `SLOW` path with VOI and LLM reasoning for high novelty/mismatch).
8. **Oracle**: Optimal ground-truth planner accessing private environmental dynamics (empirical ceiling).

---

## 4. Telemetry Schema & 21 Preregistered CSV Tables

All evaluation runs must record complete granular logs into `results/benchmarks/mineflayer_v01/`:
1. `episodes.csv`: Episode summary metrics, success flags, wall time, action counts, and tokens.
2. `actions.csv`: High-level action log with parameters and outcome status.
3. `low_level_actions.csv`: Granular breakdown (movement nodes, jumps, dig ticks, place ticks, synthesis clicks).
4. `observations.csv`: Structured GenericObservationEnvelopes and reliability ratings.
5. `hypotheses.csv`: Epistemic hypotheses, Belnap status, confidence, and provenance.
6. `predictions.csv`: Model predictions vs observed outcomes, mismatch flags, and unseen state indicators.
7. `mechanics.csv`: Discovered causal rules, verification step, and epistemic status.
8. `skills.csv`: Skill contract definitions, reuse counts, and composition flags.
9. `routing.csv`: Complexity score, uncertainty score, path chosen (`FAST`/`MEDIUM`/`SLOW`), and latency.
10. `llm_calls.csv`: LLM prompt types, tokens (prompt + completion), latency, and cache hits.
11. `cost.csv`: Cost accounting per episode ($USD) based on token usage.
12. `world_shifts.csv`: World shift trigger steps, mismatch detection step, recovery step, and success.
13. `negative_transfer.csv`: Deceptive mode recovery steps and unlearning attempts.
14. `failures.csv`: Taxonomy-categorized failure logs (STUCK_LOOP, TIMEOUT, PRECONDITION, etc.).
15. `semantic_leakage.csv`: Audit logs verifying 0 prohibited tokens in Anonymous/Remapped modes.
16. `clm_opportunities.csv`: Continual Learning Memory opportunities identified and consolidated.
17. `track_summary.csv`: Aggregated track performance metrics.
18. `agent_comparison.csv`: Head-to-head agent comparison on success, cost, score, and actions.
19. `learning_curves.csv`: Sequential progression metrics across cold vs warm episodes.
20. `world_shift_recovery.csv`: Non-stationary recovery latency and repair success rate.
21. `skill_transfer.csv`: Transfer speedup ratios across isomorphic domains.

---

## 5. Strict Semantic Leakage Audit Specification

In `ANONYMOUS` and `REMAPPED` modes, every string, observation, action parameter, prompt, and timeline entry is scanned against `PROHIBITED_RAW_TOKENS`:
```text
oak_log, oak_planks, crafting_table, wooden_pickaxe, stone_pickaxe, furnace,
iron_ore, iron_ingot, coal_ore, cobblestone, wood, plank, pickaxe, ore
```
Any episode containing an unmasked raw identifier is invalidated immediately (`FAIL_LEAKAGE_DETECTED`).
