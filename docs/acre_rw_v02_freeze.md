# ACRE-RW v0.2: Frozen Architecture Specification

**Freeze Timestamp**: 2026-10-01T21:55:00Z  
**Base Commit**: `a031f64bf90135c1797f87ff9569739e0830b577`  
**Milestone**: ACRE-RW v0.2 — External Validation  

---

## 1. Epistemic Freeze Protocol

To ensure rigorous external validity, all parameters, thresholds, heuristic weights, and search depths are frozen prior to executing the holdout benchmark suite. **No benchmark-specific tuning or threshold modification is permitted after this freeze.**

---

## 2. Frozen Configuration & Hyperparameters

### 2.1 Investigation Control Plane & Limits
| Parameter | Value | Description |
| :--- | :--- | :--- |
| `active_context_limit` ($N$) | **25 items** | Strict upper bound on primary micro-world context |
| `max_investigation_steps` | **10 steps** | Maximum diagnostic iterations per investigation |
| `sandbox_safety_mode` | **STRICT** | Auto-execute only `READ_ONLY`, `SANDBOX_MUTATION`, and safe `REVERSIBLE_MUTATION` |
| `destructive_actions_allowed`| **False** | Destructive actions rejected by default |

### 2.2 Value of Information (VOI) Planner v2
| Parameter | Value | Description |
| :--- | :--- | :--- |
| `lookahead_depth` | **2** | Default bounded lookahead depth |
| `beam_width` | **3** | Beam width for path search |
| `cost_weight` ($c_w$) | **0.15** | Penalty coefficient on action latency and resource cost |
| `risk_weight` ($r_w$) | **0.50** | Penalty coefficient on action risk |
| `reversibility_bonus` | **0.20** | Additive utility bonus for reversible mutations |
| `read_only_bonus` | **0.10** | Additive utility bonus for zero-mutation observation |

### 2.3 Hypothesis Space Monitor (Unknown-Unknowns)
| Parameter | Value | Description |
| :--- | :--- | :--- |
| `mismatch_threshold` | **2** | Consecutive prediction mismatches triggering inadequacy |
| `low_info_gain_threshold` | **0.01** | Threshold below which experiment info gain is negligible |
| `consecutive_low_gain_limit`| **2** | Consecutive low-gain experiments triggering inadequacy |
| `broadening_strategy` | **AST + Git + LLM** | Deepen AST traversal, widen git diff, request alternative mechanisms |

### 2.4 Skill Contracts v2 Lifecycle
| Status Stage | Requirement | Success Diversity Requirement |
| :--- | :--- | :--- |
| `CANDIDATE` | 1 observed success | 1 context |
| `REPEATED_SUCCESS` | 2 observed successes | 1 context |
| `VALIDATED` | $\ge 3$ observed successes | $\ge 2$ distinct operational contexts |
| `REUSABLE` | $\ge 5$ observed successes | $\ge 3$ distinct operational contexts |
| `INVALIDATED` | On unexpected failure / mismatch | Immediate demotion; preserves history |

### 2.5 Multi-Provider Ensemble Settings
| Provider | Setting | Configuration |
| :--- | :--- | :--- |
| **Provider A (LLM)** | Model: `qwen-2.5-coder` | Temp: `0.2`, Max Tokens: `2048`, Structured Schema |
| **Provider B (Static)** | Max Ast Depth: `2` | Traversal: Calls, Imports, Classes, Functions |
| **Provider C (Runtime)** | Bottom Frame Analysis | Parses stack traces, test logs, OpenTelemetry spans |
| **Provider D (Git)** | Commit Depth: `3` | Inspects recent commits, blame heuristics, diff against base |
| **Provider E (Prior)** | Semantic Match: `0.70` | Analogous incident retrieval from validated memory store |

### 2.6 Downstream Coding Agent Handoff
| Parameter | Value | Description |
| :--- | :--- | :--- |
| `coding_model` | `qwen-2.5-coder` | Model held constant across System A and System D |
| `temperature` | `0.2` | Generation temperature |
| `patch_token_budget` | `2048` | Output token budget |
| `max_patch_retries` | `2` | Retry attempts on test failure |
