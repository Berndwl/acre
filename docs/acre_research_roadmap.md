# ACRE Research Roadmap

Current stable architecture: **ACRE-GDC v0.4 + SDA-C targeted resampling policy**  
Current empirical frontier: **stochastic decision quality**  
Last updated: **2026-10-04**

> This document is the canonical research roadmap. Update it after every major empirical gate. Architecture versions must be driven by reproduced failures rather than feature wishlists.

## 1. Research thesis

ACRE is a persistent reasoning/control layer for agents operating under partial knowledge and changing causal structure.

- The LLM provides language, semantic interpretation, and proposal generation.
- ACRE provides beliefs, uncertainty, causal evidence, goal-directed investigation, revision, and planning structure.
- Tools and controllers execute physical or digital actions and return observations.

The research program is falsification-led: discover a reproducible failure, isolate its mechanism, make the smallest justified change, retest live, and generalize only after evidence.

## 2. Historical capability timeline

| Milestone | Empirical status |
|---|---|
| CR-LDT / symbolic-neural falsification | targeted falsification foundation |
| ACRE causal discovery and VOI | supported in focused benchmarks |
| Live Minecraft certification | external Mineflayer/Minecraft authority established |
| Action representation hardening | operation-level identity and failure routing supported |
| Persistence | warm-start memory and skill transfer supported in prior gates |
| GDC / GoalRelevance / GoalFrontier | supported in current canonical benchmark line |
| Canonical identity repair | supported; live identity mappings preserved |
| Partial-order causal composition | v0.3 supported; deterministic chain certified |
| Dynamic repair | v0.3 supported; quantity/frontier repair exercised |
| Resource-feasibility validation | capacity gate identified and corrected |
| v0.3 canonical benchmark | 6/6 current canonical scenarios |
| v0.3 OOS hardening | 21/21 reported OOS cases |
| Distribution Shift SIM | synthetic mechanism separation only |
| Distribution Shift LIVE | 9/11 live goals; stochastic frontier exposed |
| v0.4 SOE | multi-outcome representation supported; end-to-end decision gain open |
| SDA v0.1 | targeted resampling timing failure isolated; full v0.5 not justified |

## 3. Current capability matrix

| Capability | Status | Evidence / limit |
|---|---|---|
| Canonical identity | [SUPPORTED] | live identity mappings and repair |
| Belief/evidence reasoning | [SUPPORTED] | targeted and live traces |
| Prediction mismatch | [SUPPORTED] | live mismatch telemetry |
| Selective revision | [SUPPORTED] | world-shift regression |
| Persistence | [SUPPORTED] | warm-start gates |
| Goal relevance | [SUPPORTED] | GDC live traces |
| Goal frontier | [SUPPORTED] | GDC planning telemetry |
| Partial-order composition | [SUPPORTED] | v0.3 deterministic certification |
| Dynamic repair | [SUPPORTED] | v0.3 repair gates |
| Partial observability | [SUPPORTED] | 3/3 current live tests |
| Noisy/conflicting evidence | [SUPPORTED] | 1/1 live smoke test; small N |
| Causal drift | [SUPPORTED] | 1/1 current live test; small N |
| Competing goals | [SUPPORTED] | 1/1 live smoke test; small N |
| Delayed effects | [PARTIAL] | goals pass, premature mismatches remain |
| Multi-outcome causal representation | [SUPPORTED] | v0.4 Gate 0, focused tests, live traces |
| Stochastic decision quality | [CURRENT] | SDA found resample timing disconnect; no general value model justified |
| General cross-domain transfer | [PLANNED] | not yet tested |
| Continual long-lived learning | [PLANNED] | not yet tested at scale |
| RL integration | [HYPOTHESIS] | future complementary track |

Small-N claims remain bounded to the tested conditions. ACRE is not currently a general causal planner, general stochastic planner, Bayesian reasoner, or general world model.

## 4. Immediate branch

```text
ACRE-GDC v0.4 / SOE
          |
          v
Stochastic Decision Audit
          |
          +--> mostly unavoidable variance? -- YES --> Cross-Domain Transfer Gate
          |
          +--> targeted resample timing failure --> SDA-C repair and revalidation
          |
          +--> repeated value blindness / outcome-goal disconnect /
               resource-risk blindness --> conditional ACRE-GDC v0.5 SAV
```

The current gate selected SDA-C. It did not justify full Stochastic Action Value because the existing live benchmark contains one useful stochastic route, not a meaningful stochastic-vs-deterministic route comparison.

## 5. Cross-Domain Transfer Gate

[PLANNED] Test whether the frozen generic ACRE structures transfer to a structurally different environment without domain-specific reasoning hacks.

Candidate domains:

- supply chain and procurement;
- business operations;
- industrial process control;
- energy management;
- robotics;
- scientific experimentation;
- infrastructure maintenance;
- software/IT operations.

Choose one controlled second domain for the actual gate. The domain adapter may change, but the core structures should remain:

`Observation`, `Evidence`, `Hypothesis`, `Belief`, `ActionCandidate`, `ExpectedEffect`, `GoalSpec`, `GoalFrontier`, `PlanSkeleton`, `PredictionMismatch`, and `DynamicRepair`.

Success means the same core can learn, revise, and pursue goals without domain-specific causal selection code being added to the core.

## 6. Long-lived / continual ACRE

[PLANNED] Study knowledge aging, belief decay, changing goals, obsolete skills, slow causal drift, multi-day or multi-episode worlds, memory consolidation, forgetting, contradictions across time, and long-term resource accounting.

Central question: can ACRE remain useful over hundreds or thousands of interactions without stale knowledge dominating decisions?

This is not implemented by v0.4 or SDA-C.

## 7. ACRE + Reinforcement Learning research track

[HYPOTHESIS] RL is not part of the current ACRE core. It is a complementary future track.

### Hybrid thesis

**ACRE DISCOVERS; RL AUTOMATIZES.**

ACRE can discover and structure the world; RL may automate recurring decisions or low-level behavior. This is a hypothesis to test, not a current result.

### Track A — ACRE high-level, RL low-level

```text
ACRE
  -> select abstract skill
  -> RL skill policy
  -> environment
```

ACRE retains goals, beliefs, causal structure, uncertainty, skill validity, and repair. RL handles efficient low-level execution. Candidate domains include robotics, games, physical control, and continuous environments.

### Track B — learned ActionCandidate selector (recommended first experiment)

```text
ACRE structured state
  -> valid ActionCandidate set
  -> RL selector
  -> selected candidate
```

The RL selector may consume belief state, GoalFrontier, PlanSkeleton, precondition validity, goal relevance, VOI, resource state, stochastic evidence, and recent prediction mismatches. ACRE can reject the output when preconditions are false, a candidate is invalid, belief conflict requires investigation, resource safety is violated, or a world shift invalidated a skill. RL must not become the source of epistemic truth.

Recommended comparison: (A) frozen ACRE with hand-designed selector, (B) frozen ACRE plus RL ActionCandidate selector, and (C) RL-only without ACRE structured causal state.

### Track C — offline RL from ACRE traces

ACRE already emits observations, beliefs, candidate sets, chosen actions, predictions, physical outcomes, goal progress, and failure classes. Future work can compile expensive reasoning experience into a cheaper policy using frozen traces, offline training, and held-out evaluation.

### Track D — exploration policy

ACRE VOI estimates local epistemic usefulness. RL could eventually learn the long-horizon value of information-gathering actions. This distinction must remain explicit: ACRE VOI is local epistemic usefulness; RL would estimate longer-horizon behavioral value.

### Track E — skill / option learning

Repeated successful primitive sequences could become learned temporal options and return to ACRE as new abstract ActionCandidates. ACRE must retain preconditions, expected effects, provenance, and validity; RL learns execution.

### System 1 / System 2 hypothesis

```text
familiar situation -> learned fast policy
novel/contradictory situation -> ACRE reasoning
prediction mismatch -> escalate to ACRE
new successful experience -> future policy training
```

This is not implemented.

### RL failure criteria and timing

Possible negative results include benchmark overfitting, ignoring rare causal changes, destroying exploration, exploiting adapter artifacts, no improvement over the current selector, or RL-only matching the hybrid. The first experiment should collect frozen traces, train offline or in a controlled environment, evaluate held-out cases, and only then test live. Online RL, continual policy updating, nightly training, and replay come later.

The conceptual boundary is mandatory: **ACRE decides what is believed or causally supported; RL estimates which allowed behavior may have long-term value. RL rewards must not overwrite epistemic truth.**

## 8. Recommended research order

1. Stochastic Decision Audit and targeted SDA-C revalidation.
2. Conditional v0.5 only if a benchmark reproduces value blindness, outcome-goal disconnect beyond SDA-C, or resource-risk blindness.
3. Cross-Domain Transfer Gate.
4. ACRE-RL v0.1: learned candidate selector.
5. Long-Lived / Continual ACRE.
6. Broader stochastic, delayed, and noisy-evidence hardening only when reproduced failures justify it.
7. Real-world connector pilot.
8. Multi-domain autonomous operation.

## 9. Real-world connector pilot

[PLANNED] Potential controlled pilots include supply-chain simulators connected to real APIs, energy simulators connected to telemetry, operations management, scientific experiment orchestration, local AI home operations, and software/IT operations.

The pilot must begin read-only or with safe reversible actions, explicit action permissions, and observable ground truth where possible. Connector access is not a substitute for causal validation.

## 10. Long-term research goal

Evaluate whether ACRE can become a persistent decision/control layer for autonomous agents that must learn, act, revise beliefs, and pursue goals in partially known and changing environments.

This is not a claim of AGI or general autonomous intelligence.

## 11. Claim registry

### [SUPPORTED]

- live external causal execution has been validated through Minecraft/Mineflayer;
- goal-conditioned causal composition works in the current benchmark;
- dynamic repair works in the tested deterministic/world-shift cases;
- v0.4 implements and live-tests multi-outcome causal representation;
- targeted SDA-C resampling timing repair is implemented and exercised live.

### [CURRENT] / [OPEN HYPOTHESES]

- whether stochastic action-value reasoning improves decisions when meaningful route alternatives exist;
- whether ACRE transfers across domains;
- whether RL can efficiently compile ACRE experience;
- whether continual ACRE can manage long-lived changing knowledge.

### [NOT YET SUPPORTED]

- general causal planning;
- general stochastic planning;
- a general world model;
- cross-domain generality;
- long-term autonomous reliability;
- RL superiority over the current selector;
- Bayesian reasoning or calibrated probability inference.

## 12. Current decision

`ACRE-SDA v0.1: TARGETED RESAMPLING POLICY REVISION ONLY.`

`ACRE-GDC v0.5 / ACRE-SAV: NOT YET JUSTIFIED.`

The next broad milestone is the Cross-Domain Transfer Gate, after the targeted resampling policy is stabilized and its live behavior is rechecked. A v0.5 branch should open only when a valid benchmark gives ACRE multiple materially different stochastic action choices and the traces show that encoded outcome knowledge is insufficient for selection.

## ACRE-XD v0.1 Transfer Gate Result

- Status: [SUPPORTED] in the tested controlled supply-chain/operations simulator.
- Valid episodes: 25; successes: 25; holdout episodes: 6.
- Families covered: A–H, persistence transfer, and unseen holdout seeds.
- Frozen core reasoning files modified: 0; domain-specific code remained in the environment, adapter, and benchmark tooling.
- Transfer evidence: GoalFrontier, PlanSkeleton, partial observation, persistence, dynamic repair, quantity reasoning, delayed effects, and multi-outcome evidence all executed successfully in this controlled world.
- Newly visible frontier: action-value quality under materially different supply-chain routes remains untested; this gate does not justify SAV or a general planner.
- RL branch: [PLANNED] ACRE-RL v0.1 learned ActionCandidate selection remains the next experiment, but only after preserving the frozen-core transfer result.
- Continual/long-lived ACRE: [PLANNED] unchanged and remains after the controlled RL gate.
- Claim boundary: this does not establish arbitrary domain transfer, real-world supply-chain competence, general autonomy, or universal causal reasoning.

## ACRE-RL v0.1 Result

- Status: [CURRENT] feasibility and controlled supply-chain selector pilot completed.
- Data status: [PARTIAL] candidate-centric records were usable in selected prior traces; older action-only artifacts were excluded.
- Verdict: ACRE-RL v0.1: NO MATERIAL BENEFIT OVER HAND-DESIGNED SELECTION
- Live Minecraft: [PARTIAL] ACRE-HAND 5/5 and ACRE-RL 5/5 on five Mineflayer families; learned selector made 0 live selections and fell back on every decision.
- Primary failure: [CURRENT] FALLBACK_TOO_EARLY; live automation benefit is not established.
- Claim boundary: no hybrid RL superiority claim is made; RL-RAW failed 0/6 in the controlled supply-chain rollout, but the learned structured policy only matched ACRE-HAND.

## ACRE-RL v0.2 Result

- Status: [PARTIAL] Policy Trust & Escalation gate completed on 60 simulator episodes with frozen v0.1 ranker and T0–T4 regimes.
- Verdict: `ACRE-RL v0.2: NO MATERIAL HYBRID AUTOMATION BENEFIT`. T1–T3 were safe but 0% automated; T4 automated 98.6% but achieved 0/12 goals.
- Live Mineflayer gate: [BLOCKED] correctly not executed because no non-zero, non-catastrophic simulator regime existed.
- Dominant frontier: [CURRENT] `FALLBACK_TOO_EARLY` / `POLICY_UNDERTRUST` below T3 and `POLICY_OVERTRUST` at T4; validation-to-rollout trust calibration was inconsistent.
- Core freeze: 0 ACRE reasoning files modified.
- Decision rule: trust is routing metadata; it cannot override ACRE beliefs, hard masks, repair or evidence.
- Next milestone: [PLANNED] Long-Lived / Continual ACRE. RL v0.3 is not justified until a held-out trust-calibration repair creates a safe intermediate automation regime.

## ACRE-LC v0.1 Result

- Status: [CURRENT] Frozen-core Long-Lived / Continual Persistence Stress Gate completed with 31 runs and 32060 recorded decisions.
- Controller: ACRE-HAND only; RL remains [PARKED] after ACRE-RL v0.2 found no safe useful automation frontier.
- Core freeze: 0 ACRE reasoning files modified; no decay, forgetting, pruning, temporal weighting or consolidation was added.
- Verdict: `ACRE-LC v0.1: GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER`.
- Integrated run: 365 simulated days, 1460 interactions, 0.038 goal success rate.
- Secondary Minecraft regression: 3 live Mineflayer scenarios with one shared persistent agent, 1/3 goals successful; consistent with the same persistence/goal-state frontier but too small for a domain-wide claim.
- Dominant continual frontier: [CURRENT] `GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER`.
- Claim boundary: results apply only to the tested controlled long-lived supply-chain/operations simulator; they do not establish continual learning, lifelong learning or production-ready autonomy.

## ACRE-GLM v0.1 Result

- Status: [CURRENT] Goal Lifecycle & Plan-State Scoping Gate completed.
- Architecture: generic goal/plan/node identities and goal-local reset boundary added; durable causal knowledge remains persistent.
- Focused tests: 13/13 PASS.
- Comparable sequence: 118 logical days, 472 interactions, 40 goals, 39 successful goals.
- Predecessor comparison: prior ACRE-LC v0.1 artifact remains unchanged; this gate writes separate artifacts.
- Verdict: `ACRE-GLM v0.1: GOAL LIFECYCLE SCOPING SUPPORTED`.
- Boundaries: no temporal aging, forgetting, RL, Bayesian inference, or full stochastic planner was added.
- Next frontier: `CROSS-DOMAIN_GOAL_LIFECYCLE_REPLICATION`.

## ACRE-LC v0.2 Result

- Status: [SUPPORTED] Goal-local plan-state leakage was controlled at new-goal boundaries in the corrected rerun.
- Comparable suite: 31 runs and 32,060 decisions; integrated result 71/83 goals over 365 simulated days.
- Scope leak: 0; stale PlanNode reuse at transitions: 0.
- Verdict: `ACRE-LC v0.2: GOAL RESIDUE FAILURE SUBSTANTIALLY REDUCED; CONTINUAL FRONTIER REOPENED`.
- Next continual frontier: [CURRENT] `HISTORICAL_EVIDENCE_DOMINANCE`.
- Secondary Minecraft regression: [SUPPORTED IN THIS SMALL CHECK] 3/3 scenarios succeeded with one shared persistent agent; this is not a broad long-lived Minecraft claim.
- RL remains [PARKED]; temporal aging, forgetting and consolidation remain [PLANNED], not implemented.

## ACRE-TER v0.1 Result

- Status: [CURRENT] Temporal Evidence Relevance Gate completed after forensic analysis of 11 full-suite stale roots (2 integrated roots).
- Focused tests: 15/15 PASS.
- Intervention: current state/availability applicability metadata; historical evidence and durable capability knowledge preserved; no universal decay or forgetting.
- LC-v0.3 integrated result: 117/119 goals, 0 mismatches, 0 stale events, 0 insufficient-stock loops.
- Verdict: `ACRE-TER v0.1: TEMPORAL EVIDENCE RELEVANCE SUPPORTED`.
- Small Mineflayer temporal regression: [SUPPORTED IN THIS CHECK] 3/3 server-authoritative scenarios with one shared persistent agent.
- Next continual frontier: [CURRENT] `POST_TER_REMAINING_CONTINUAL_FAILURE`; no generic forgetting or decay is justified yet.
- RL remains [PARKED].


## ACRE-PCF v0.1 Result

- Status: [SUPPORTED] Post-TER forensic audit completed against the full LC-v0.3 integrated trace.
- Residual baseline: 117/119 goals, 2 failures, 1460 decisions, 365 days.
- Failure 1: [CURRENT] `PLAN_COMPOSITION_FAILURE`; `order_026` repeatedly suppressed a physically valid re-order after a consumable effect was used. Reproduced in 4/4 fresh seeds.
- Failure 2: [BENCHMARK_INVALID] `order_118` was right-censored at the day-365 horizon one day after creation; no ACRE action failure occurred.
- Shared root: none. The first failure nevertheless met the repeated-mechanism threshold for a narrow repair.
- Repair: generic authoritative current/pending effect verification; no new memory architecture.
- LC-v0.4 comparable result: 119/119 goals; full horizon 180/180.
- Regression: prediction mismatches 0, stale events 0, insufficient-stock loops 0, dynamic repairs 0.
- Continual status: [PARTIAL] provisionally stable in the tested benchmark family after a targeted repair; continual learning is not solved.
- RL: [PARKED]. Next milestone: [PLANNED] stronger external validity via a third-domain gate or controlled read-only pilot.

## ACRE Systems Lab v0.1

- Status: [CURRENT] Research has moved outward from the provisionally saturated long-lived benchmark family.
- New surface: `/systems-lab`, separate from the ACRE benchmarks, Minecraft UI and API Use-Case Lab.
- Systems hypothesis: [HYPOTHESIS] foundation models propose, ACRE verifies and selects investigations, world models predict, learned policies automate repeated behavior and environments determine truth.
- Operational playgrounds: [PARTIAL] Causal Science, Race / Active RL Teacher, LifeOps, Robot Skills and Multi-Model Arbitration have seeded evaluators; the integrated LifeOps + Arbitration stack remains a later gate.
- Required provenance: `MODEL_PROPOSED`, `MODEL_PREDICTED`, `ACRE_BELIEVED`, `ENVIRONMENT_OBSERVED`, `ENVIRONMENT_VERIFIED` remain distinct.
- First empirical questions: ACRE-guided experiment selection, ACRE-guided RL experience selection, and context-specific model routing under world shift.
- Claim boundary: no claim is made that ACRE improves RL sample efficiency, reduces model cost, or solves proactive attention until the corresponding comparisons are reproduced across seeds.

## ACRE External Research Lab v0.1

- Status: [CURRENT] External validity and heterogeneous-intelligence control phase.
- Internal long-lived simulator family: [PARTIAL] provisionally saturated; no further synthetic benchmark variants are justified by imagination alone.
- Action-selector RL: [PARKED] prior candidate-selection gate found no material benefit.
- New lab: [PARTIAL] `/external-research` with official benchmark adapter contracts, canonical traces, provenance types, world-model trust, RL-teacher, verified self-improvement filtering and epistemic arbitration modules.
- Official external benchmarks: [BLOCKED] LongMemEval, OSWorld, Synthetic Hospital, HealthAgentBench and SWE-bench assets/harnesses were not present locally and network checkout was unavailable during the gate; no external scores are claimed.
- Controlled modules: [CURRENT] seeded world-model, RL-teacher, self-improvement-filtering and model-arbitration artifacts were generated separately from external benchmark claims.
- Core freeze: [SUPPORTED] `src/acre/core/` was not modified; no externally reproduced architectural failure exists yet.
- Next gate: [PLANNED] provide pinned official benchmark checkouts/data/containers, freeze subsets, then execute LongMemEval first followed by OSWorld and leakage-safe Synthetic Hospital.

## ACRE Discovery & Perception Lab v0.1

- Status: [CURRENT] frozen-core research track implemented and executed at `/discovery-lab` with six separate playgrounds.
- Unsupervised: [SUPPORTED IN CONTROLLED TRACES] structured HDBSCAN reduced follow-up investigations from 16.6 to 8.2; frozen projection caused a representation failure.
- Perception: [NOT_SUPPORTED] contextual trust matched fixed thresholding on false promotions but requested six additional observations.
- Active perception: [PARTIALLY_SUPPORTED] ACRE beat random but tied greedy confidence; benchmark hardening is required.
- RL Teacher v2: [INVALID_EXPERIMENT] R0–R4 ran across ten seeds, but no shared DQN condition reached the fixed performance target.
- Learned world model: [PARTIALLY_SUPPORTED] contextual trust detected post-training shift and contained invalid imagination, but did not reduce real interactions.
- CS2: [BLOCKED_MISSING_DEMO_DATA] offline `.dem` adapter and lineage hashing are ready; no CS2 result is claimed without a real locally supplied demo.
- Provenance: discovered clusters, model proposals, ACRE hypotheses, environment observations, and verified results remain distinct. Candidate regimes begin `UNKNOWN` and unlabeled.
- Transfer gate: [PARTIAL_TRANSFER / INCONCLUSIVE] the frozen pipeline ran on controlled ACRE-style and real CartPole traces; CS2 remains missing.
- Core freeze: [SUPPORTED BY IMPLEMENTATION SCOPE] no file in `src/acre/core/` is changed by ACRE-DP.
- Architecture consequence: [NONE YET] no reproduced discovery/perception failure currently justifies a canonical ACRE core change.

## ACRE-LDIG v0.2

- Status: [COMPLETE] ordered latent-discovery, anti-greedy information, valid RL, world-model economics, cross-workstream ablations, and three-family transfer gates executed.
- Hard latent discovery: [NOT_SUPPORTED / PARK] the v0.1 investigation reduction did not survive overlapping, nonlinear, temporal and decision-irrelevant regimes.
- Information gain: [SUPPORTED / HARDEN] goal-relevant VOI matched the oracle and beat confidence and generic entropy on equal-accuracy anti-greedy tasks.
- RL Teacher: [PARTIALLY_SUPPORTED / EXTERNALIZE] PPO experiment valid; guidance helped, but ACRE did not beat LLM or combined teaching.
- World-model economics: [NOT_SUPPORTED / PARK] no real-interaction saving preserved goal success.
- Discovery→teacher and discovery→world trust: [NOT_SUPPORTED / PARK].
- Transfer: [PARTIAL_TRANSFER / HARDEN] one frozen pipeline was useful for RL and perception-error traces but not hard ACRE traces.
- CS2: [BLOCKED_MISSING_DEMO_DATA].
- Core freeze: [SUPPORTED] post-run hashes match the preflight byte snapshot; no core architecture change is justified.
# ACRE-DRIG v0.3 milestone (completed)

Decision-relevant information gain was evaluated across vision, causal experiment selection, debugging, troubleshooting and LifeOps. The frozen selector beat entropy, greedy confidence and generic cost-normalized information gain at equal task success, and reduced semantic-model calls relative to LLM-only selection. Direct strong semantic selection still used the lowest non-oracle observation cost, so the result is bounded rather than an unconditional ACRE win. Zero-tuning held-out transfer was partial, no core modification was justified, and the next scientifically useful step is external validation with real tool observations and hosted model providers—not additional synthetic selector tuning.
# ACRE-DRIG v0.4 real-model validation (completed)

The frozen DRIG selector was validated with actual local Gemma 12B Q4 and Qwen 27B IQ4 inference. Across the controlled five-domain matrix, ACRE improved success, reduced calls by 87–90%, tokens by about 90–93%, and end-to-end latency by 60–68%. Epistemic routing beat static and real-LLM self-routing. The 12B+ACRE condition dominated 27B-only on this benchmark, while the 27B result also exposed significant structured-output compatibility failures. No distinct medium or remote tier was available, hallucination incidence was zero rather than demonstrably prevented, and no core change was justified. Next work should be external validation with live tools and a genuinely configured third or remote tier—not selector retuning.
