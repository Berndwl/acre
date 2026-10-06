# ACRE Benchmark Lab: Tripartite Success Definitions

**Document Version:** 1.0  
**Context:** Epistemic Evaluation Standard for ACRE Benchmark Lab & Mineflayer Adapter  
**Author:** DeepMind ACRE Core Team  

---

## 1. Why Composite Scalar Scores Fail

In classical agent evaluation, researchers frequently report a single scalar metric such as `success_rate` (e.g., $0\%$ vs $100\%$) or `mean_score` ($0.0$ to $1.0$). 

In epistemic and investigative architectures, this scalar aggregation produces catastrophic scientific distortions:
1. **The Step Starvation Mask:** An agent may discover the exact underlying causal rule or secret code at step 10, but if the task requires 15 steps to fully execute and the horizon is set to 10, the episode score evaluates to $0.0$. An external observer concludes the agent "failed to understand the system," when in reality it exhibited perfect epistemic deduction.
2. **The Lucky Guesser Illusion:** An agent that blindly guesses randomly might stumble into a valid end-state on step 1 ($100\%$ task score) without acquiring any epistemic representation or hypothesis.
3. **Capability Conflation:** In domains testing skill transfer or drift recovery, whether the agent achieved the nominal task is independent of whether it transferred the skill or updated its predictive model upon mismatch.

To guarantee scientific rigor, the ACRE Benchmark Lab strictly decomposes all evaluation outcomes into **three distinct success concepts**.

---

## 2. The Tripartite Success Framework

```mermaid
graph TD
    A["Agent Episode Execution"] --> B["1. Capability Success (Cognitive/Epistemic)"]
    A --> C["2. Task Success (Physical/Domain Goal)"]
    A --> D["3. Episode Success (Constrained Completion)"]
    
    B --> B1["Was the latent rule, model shift, or skill contract verified?"]
    C --> C1["Was the end-state reached regardless of budget?"]
    D --> D1["Did Task Success occur within strict budget & without faults?"]
```

### 1. Capability Success (Epistemic Verification)
- **Definition:** The agent demonstrates the specific cognitive capability under evaluation.
- **Criteria:** Correct identification of latent causal rules, detection of unknown-unknown inadequacies, hypothesis space pruning, model revision under concept drift, or successful skill composition.
- **Independence:** Can be `True` even if the episode ultimately runs out of steps before completing the nominal task.

### 2. Task Success (Domain Objective Completion)
- **Definition:** The agent achieves the physical, end-to-end goal specified by the domain environment.
- **Criteria:** The secret code is deciphered, the board is cleared, the incident root cause is mitigated, or the regressed commit is checked out.
- **Independence:** Evaluates the nominal goal without being penalized by rigid efficiency constraints.

### 3. Episode Success (Formal Constraint Satisfaction)
- **Definition:** The episode terminates with `task_success == True` **strictly within** the allotted step budget and without violating termination hazards (e.g. mine detonation).
- **Formula:** 
  $$\text{Episode Success} = \text{Task Success} \land (\text{Steps} \le \text{Budget}) \land \neg \text{Hazard Triggered}$$

---

## 3. Environment-Specific Success Mapping

| Benchmark Environment | Capability Success Criterion | Task Success Criterion | Episode Success Criterion |
| :--- | :--- | :--- | :--- |
| **`unknown_machine`** | $\ge 1$ state transition rule correctly inferred (`mechanic_recovery` $> 0.5$) | Hidden toggle sequence cracked; target state reached | Target state reached in $\le 25$ steps |
| **`api_discovery`** | $\ge 2$ schema/precondition constraints inferred | Valid checkout sequence (`/login` $\to$ `/cart` $\to$ `/pay`) executed | Checkout completed in $\le 20$ steps |
| **`incident_lab`** | Latent root cause service correctly isolated via trace telemetry | Faulty service mitigated (`submit_diagnosis`) | Diagnosis submitted in $\le 10$ steps |
| **`regression_hunt`** | Regressed symbol/file pinpointed via delta analysis | Exact culprit commit identified | Culprit commit found with $\le 5$ test runs |
| **`skill_transfer`** | Contract v2 reused across remapped actions without re-synthesis | Multi-step pipeline executed to completion | Completed in $\le 15$ steps with zero invalid actions |
| **`unknown_unknown`** | Candidate space broadened upon surprise observation | Anomaly resolved with expanded hypothesis set | Solved in $\le 20$ steps |
| **`world_shift`** | Predictive world model revised post-transition | Goal reached under new non-stationary regime | Completed post-drift in $\le 25$ steps |
| **`mastermind`** | Candidate space pruned via Shannon entropy reduction ($H(R \mid g)$) | Exact discrete code guessed ($4$ exact matches) | Solved in $\le 10$ guesses |
| **`minesweeper`** | Zero blind guesses; safe cells deduced via constraint propagation | All non-mine cells revealed or mines flagged | Board solved in $\le 25$ steps without mine death |
| **`hidden_constraint`** | Arc-consistency domain reduction ($D(x)$ pruned) | Ground truth assignment validated | Grid solved in $\le 25$ probes |
| **`battleship`** | Spatial probability density concentration | All hidden ships detected and sunk | Sunk in $\le 30$ probes |

---

## 4. `DecomposedScore` Data Model

All Benchmark Lab episodes record the following structured model in `episode.decomposed_score`:

```python
@dataclass
class DecomposedScore:
    task_success: bool = False
    capability_success: bool = False
    episode_success: bool = False
    goal_progress: float = 0.0              # Continuous progress [0.0, 1.0]
    mechanic_recovery: float | str = "N/A"  # Latent rules inferred
    prediction_accuracy: float | str = "N/A"# Forecast accuracy
    constraint_reduction: float | str = "N/A" # Pruning factor
    skill_reuse_count: int = 0              # Validated procedural reuses
    unknown_unknown_recovered: bool | str = "N/A"
    concept_drift_adapted: bool | str = "N/A"
    invalid_actions_count: int = 0
    knowledge_before_timeout: bool = False   # Epistemic truth known prior to timeout
```

By presenting this decomposed breakdown, the Benchmark Lab ensures that partial progress, knowledge acquisition, and horizon exhaustion are never conflated with cognitive failure.
