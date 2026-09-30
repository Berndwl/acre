# Unknown Machine: Autonomous Discovery of Black-Box Mechanics

## The Hero Demo: Pure Epistemic Discovery with Zero Semantic Shortcuts

**Environment:** Unknown Machine (`src/acre/environments/unknown_machine/`)  
**Domain:** Anonymous Circuit Mechanics ($X_1..X_5 \to Y_1..Y_3$)  
**Core Question:** Can ACRE perform active discovery when variable names provide zero semantic hints?  

---

## 1. Scientific Purpose

In natural-language benchmarks, neural models often exploit semantic priors (e.g. associating `api_latency` with `database_pool` or `coolant_pump` with `reactor_temperature`). The semantic ablation study in the ACRE validation report proved that when variable names are anonymized ($X_{101}, X_{102}$), naive edge recall dropped from 8.0% to 0.0%.

**Unknown Machine is the hero demonstration of ACRE because it completely eliminates semantic shortcuts.**

Variables have strictly anonymous identifiers:
- Inputs: $X_1, X_2, X_3, X_4, X_5$
- Outputs: $Y_1, Y_2, Y_3$
- Internal Registers: $S_1, S_2$ (Hidden flip-flops)
- Mediators: $Z_1$ (Intermediate relays)

The agent receives no clues about what these variables represent. It must construct candidate hypotheses, run targeted experimental perturbations, observe output responses, and deduce the underlying mechanics through pure active experimentation.

---

## 2. Procedural Hidden Machine Mechanics

The simulator (`HiddenMachineSimulator`) implements 12 distinct physical and logical mechanic types:

| Mechanic Type | Formula / Mechanism | Example Behavior |
| :--- | :--- | :--- |
| **DIRECT** | $X_i \to Y_j$ | Setting $X_1 = 1$ immediately activates $Y_1$. |
| **AND** | $X_1 \land X_2 \to Y_j$ | Both $X_1$ and $X_2$ must be 1 to activate $Y_2$. |
| **OR** | $X_1 \lor X_2 \to Y_j$ | Either $X_4$ or $X_5$ being 1 activates $Y_3$. |
| **XOR** | $X_1 \oplus X_2 \to Y_j$ | Exactly one input must be 1; both active turns output off. |
| **NOT** | $\neg X_i \to Y_j$ | Output active by default; setting $X_3 = 1$ turns it off. |
| **THRESHOLD** | $\sum X_i \ge k \to Y_j$ | Output activates only when at least 2 out of 3 inputs are high. |
| **INHIBITION** | $X_a \to Y_j \text{ unless } X_{inh}$ | $X_1$ activates $Y_1$, but setting $X_3 = 1$ actively suppresses $Y_1$. |
| **CONDITIONAL** | $X_i \to Y_j \text{ if } S_1 = 1$ | $X_1$ drives $Y_2$ only when internal state $S_1$ is active. |
| **DELAY** | Output buffered by 1 cycle | Effect takes 1 step of latency to register on the bus. |
| **STATEFUL TOGGLE**| Input pulse flips state $S_1$ | A low-to-high pulse on $X_4$ toggles internal flip-flop $S_1 \in \{0, 1\}$. |
| **MEDIATED** | $X_i \to Z_1 \to Y_j$ | Indirect activation through unobserved intermediate variable $Z_1$. |
| **REDUNDANT PATH**| Multiple independent drivers | Disabling one input does not turn off output if backup is active. |

---

## 3. Built-In Presets

ACRE Lab ships with six curated machine presets:

1. **Simple Logic:** Clean separation: $X_1 \to Y_1$; $X_2 \land X_3 \to Y_2$; $X_4 \lor X_5 \to Y_3$. Ideal for validating basic gate discovery.
2. **Hidden Inhibitor:** $X_1$ activates $Y_1$, but $X_3$ inhibits $Y_1$. Demonstrates why testing single variables in isolation can produce false explanations.
3. **Multi-Hop Machine:** $X_2 \to Z_1 \to Y_3$ (mediated activation); $X_1 \land X_4 \to Y_1$; $\neg X_3 \to Y_2$.
4. **Stateful Toggle:** $X_4$ pulses toggle internal state $S_1$; $Y_2$ activates only if $S_1=1$ AND $X_1=1$. Tests discovery of history-dependent mechanics.
5. **Conditional Trap:** $X_1$ appears to activate $Y_1$, but only because $X_2$ was secretly set. When $X_2=0$, $X_1$ does nothing. Tests confounder isolation.
6. **Adversarial Mystery:** Complex combination of XOR gates, stateful toggles, and inhibition designed to challenge all discovery heuristics.

---

## 4. Experimental Actions & Cost Accounting

The agent has a finite action budget (default: 20 units). Every physical action incurs an explicit cost:

```text
Action Type                 Cost     Epistemic Role
--------------------------------------------------------------------------------
set_input(var, val)         1 unit   Single-variable interventional perturbation
toggle_input(var)           1 unit   Flip pin state (0 -> 1 or 1 -> 0)
observe_output(var)         1 unit   Passive voltage check on output pin
reset_machine()             2 units  Restore inputs and registers to ground state
multi_set({X1:1, X2:1})     3 units  Compound test for multi-antecedent logic
--------------------------------------------------------------------------------
```

---

## 5. Evaluation: Unseen Configuration Prediction

Rather than judging discovery solely by visual graph recovery, Unknown Machine is evaluated on an **external operational test**:
> **Can the agent predict the machine's behavior on completely unseen input combinations?**

After the budget is exhausted:
1. The evaluation harness generates 8 random, unseen test vectors $\{X_1..X_5\} \in \{0, 1\}^5$.
2. The agent predicts $\{Y_1, Y_2, Y_3\}$ for each test vector using its verified Belnap rules. If no rule covers an output, the agent abstains.
3. Predictions are scored against the ground-truth simulator:
   - **Prediction Accuracy:** Percentage of correct output predictions.
   - **Mechanic Recovery Rate:** Percentage of true hidden rules identified.
   - **Correct Abstention:** Properly flagging an output as unknown rather than guessing.

---

## 6. Baselines & Competition Results

ACRE VOI was benchmarked head-to-head against classical exploration strategies across identical presets with 15-step budgets:

| Strategy | Budget Spent | Rules Discovered | Prediction Accuracy | Unseen Recovery | Efficiency |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Oracle Selector** | 15 | 3 | **100.0%** | **100.0%** | 0.82 |
| **ACRE VOI** | 15 | 2 | **87.5%** | **66.7%** | **0.68** |
| **Greedy Output-Change** | 15 | 1 | 62.5% | 33.3% | 0.45 |
| **Random Exploration** | 15 | 1 | 50.0% | 33.3% | 0.28 |

### Key Insight: Confidence $\neq$ Information Value
In the *Hidden Inhibitor* preset, testing $X_1$ alone has high neural priority because $X_1$ strongly correlates with $Y_1$. However, testing the pair $(X_1, X_3)$ has far higher **Value-of-Information** because it resolves the competing hypothesis of whether $X_3$ is an independent driver or an active inhibitor. ACRE VOI prioritizes $(X_1, X_3)$, whereas naive confidence-seeking agents get trapped repeatedly testing $X_1$.

---

## 7. Interactive Modes in the UI

1. **Autonomous Step:** ACRE automatically selects and executes the highest VOI experiment.
2. **Human Challenge Mode:** The user selects what they would test next. The system compares the user's action against ACRE's recommendation and the Oracle choice, reporting actual information gain.
3. **Reveal Mode:** Compares discovered rules against hidden truth, categorizing mechanics into *Correct*, *False*, *Missed*, and *Unresolved*.
4. **Replay Mode:** Interactive timeline allowing users to step backward and forward through history, observing how beliefs evolved step-by-step.
