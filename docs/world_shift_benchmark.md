# World Shift / Concept Drift Benchmark Specification

## 1. Domain Overview & Purpose

The **World Shift Benchmark** evaluates online model-mismatch handling, belief revision, and skill adaptation under non-stationary physical or operational rules.

In static environments, an agent can form rigid transition rules. In dynamic real-world environments (e.g. software dependency updates, physical wear, API version switches), underlying environmental laws can shift without warning.

---

## 2. Dynamic Rule Shift Mechanics

### Phase 1 (Pre-Shift Dynamics, $t < K$)
- `press_A`: Increases system charge by $+2.0 \times \text{polarity}$.
- `press_B`: Inverts polarity ($\pm 1$).
- `stabilize`: Null operation.

### Phase 2 (Post-Shift Dynamics, $t \ge K$)
A concept drift event occurs unannounced:
- `press_A`: Inverted mechanics! Decreases charge by $-1.0$.
- `press_B`: Nonlinear boost! Sets charge to $\max(0.0, \, \text{charge} \times 1.5 + 2.0)$.
- `stabilize`: Null operation.

---

## 3. Epistemic Lifecycle Under Concept Drift

```
[Phase 1 Model Stable] ──> [Action Executed] ──> [Unexpected Result]
                                                        │
                                                        ▼
[New Model Synthesized] <── [Exploratory VOI] <── [Prediction Mismatch Δ > τ]
                                                        │
                                                        ▼
                                             [Demote Inconsistent Beliefs]
```

1. **Prediction Generation**: Agent predicts $\hat{o}_{t+1}$ based on Phase 1 world model.
2. **Mismatch Detection**: Actual observation $o_{t+1}$ differs sharply from prediction ($\Delta > \tau$).
3. **Belief Demotion**: Previous rule hypothesis is demoted from `ESTABLISHED` to `CONTRADICTED` or `UNCERTAIN`. Stale skills are invalidated.
4. **Active Re-Exploration**: VOI calculation shifts focus to resolving the new ambiguity.
5. **Synthesis**: The revised rule set is formulated and verified.
