# CR-LDT V4.1 — Belief-Gating Architecture & Mathematical Specification

## Architectural Overview

The core architectural innovation in CR-LDT V4.1 is the **strict separation between continuous neural representation and discrete deductive authorization**. In prior iterations (V2 through V4), recurrent message passing allowed continuous hidden vectors to propagate across graph edges regardless of whether the logical belief state satisfied the rule's premise.

CR-LDT V4.1 introduces [`LogicalRuleGate`](file:///c:/Users/Gebruiker/Documents/playground/src/models/logical_rule_gate.py) embedded directly into [`BeliefGatedDeductionBlockV41`](file:///c:/Users/Gebruiker/Documents/playground/src/models/lattice_reasoner_v41.py).

```
   +-------------------------------------------------------------+
   |                     Node i (Source Node)                    |
   |   Hidden State: H_i [D]       Belief State: B_i [4]        |
   +-------------------------------------------------------------+
                |                                 |
                | (Continuous Features)           | (Logical State: U, T, F, C)
                v                                 v
        [Message MLP]                    [LogicalRuleGate]
        raw_msg_ij = MLP(H_i, B_i, r)        gate_ij = f(B_i, rule_type)
                |                                 |  gate_ij in {0.0, 1.0}
                +----------------+----------------+
                                 |
                                 v
                       Gated Message Passing:
                     M_ij = raw_msg_ij * gate_ij
                                 |
                  (Strict 0.0 if gate_ij == 0)
                                 v
   +-------------------------------------------------------------+
   |                    Node j (Target Node)                     |
   |                                                             |
   | 1. Neural State Update:                                     |
   |    agg_M_j = sum_{i} M_ij                                   |
   |    H_j^(t+1) = Norm(H_j^(t) + Gate * MLP([H_j, B_j, agg]))  |
   |                                                             |
   | 2. Lattice Belief Accumulation:                             |
   |    prop_true_j = max_{i} (gate_ij * is_pos_cons)            |
   |    prop_false_j = max_{i} (gate_ij * is_neg_cons)           |
   |    B_j^(t+1) = LatticeAccumulate(B_j^(t), prop_true, prop_false)|
   +-------------------------------------------------------------+
```

---

## 1. Rule Types and Polarity Formulation

CR-LDT V4.1 natively represents four signed first-order implication rules:

| Rule Code | Formal Notation | Semantics | Antecedent Requirement | Consequent Produced |
| :---: | :---: | :--- | :--- | :--- |
| `0` | $A \implies B$ | Positive Antecedent $\to$ Positive Consequent | $A = \text{TRUE}$ | $B = \text{TRUE}$ |
| `1` | $A \implies \neg B$ | Positive Antecedent $\to$ Negative Consequent | $A = \text{TRUE}$ | $B = \text{FALSE}$ |
| `2` | $\neg A \implies B$ | Negative Antecedent $\to$ Positive Consequent | $A = \text{FALSE}$ | $B = \text{TRUE}$ |
| `3` | $\neg A \implies \neg B$ | Negative Antecedent $\to$ Negative Consequent | $A = \text{FALSE}$ | $B = \text{FALSE}$ |

---

## 2. Logical Rule Gate Mathematical Specification

Given source node belief distribution $B_{\text{src}} \in [0, 1]^4$ over states $[\text{UNKNOWN}, \text{TRUE}, \text{FALSE}, \text{CONFLICT}]$:

### Hard Gating Mode (Production Default)
$$g_{ij} = \begin{cases}
1.0 & \text{if } (r_{ij} \in \{0, 1\} \land B_{\text{src}}[\text{TRUE}] \ge \tau) \\
1.0 & \text{if } (r_{ij} \in \{2, 3\} \land B_{\text{src}}[\text{FALSE}] \ge \tau) \\
1.0 & \text{if } (B_{\text{src}}[\text{CONFLICT}] \ge \tau \land \text{Policy} = \text{EVIDENCE\_PRESERVING}) \\
0.0 & \text{otherwise}
\end{cases}$$
where default threshold $\tau = 0.5$.

### Soft Gating Mode (Differentiable Training)
$$g_{ij} = \begin{cases}
B_{\text{src}}[\text{TRUE}] & \text{if } r_{ij} \in \{0, 1\} \\
B_{\text{src}}[\text{FALSE}] & \text{if } r_{ij} \in \{2, 3\}
\end{cases}$$
In the presence of conflict:
$$g_{ij} \leftarrow \max(g_{ij}, B_{\text{src}}[\text{CONFLICT}]) \quad (\text{Policy A})$$

---

## 3. Strict Message Zeroing Guarantee

Continuous message passing between source $i$ and target $j$ is defined by:
$$M_{ij} = g_{ij} \cdot \text{MLP}\Big(\big[H_i \parallel \text{Embed}(B_i) \parallel \text{Embed}(r_{ij})\big]\Big)$$

When $g_{ij} = 0$:
$$\|M_{ij}\| \equiv 0.00000000$$
This eliminates any continuous gradient or activation leak through un-grounded, non-firing implications.

---

## 4. Vectorized Recurrent Execution (Batch Dimension)

To achieve maximum CUDA throughput on high-end hardware (NVIDIA RTX 5070 Ti), all message passing and lattice aggregation operations are vectorized across batch dimension $B$:

1. **Source Gathering:**
   $$H_{\text{src}} = \text{gather}(H, \text{dim}=1, \text{index}=E_{src})$$
   $$B_{\text{src}} = \text{gather}(B, \text{dim}=1, \text{index}=E_{src})$$
2. **Batched Rule Gating:**
   $$\mathbf{g} = \text{LogicalRuleGate}(B_{\text{src}}, E_{\text{type}}) \odot E_{\text{mask}}$$
3. **Scatter Message Add:**
   $$\text{AggMsg} = \text{scatter\_add}(\text{dim}=1, \text{index}=E_{dst}, \mathbf{M})$$
4. **Scatter Support Reduce:**
   $$\Delta B_{\text{true}} = \text{scatter\_reduce}(\text{dim}=1, \text{index}=E_{dst}, \mathbf{g} \odot \mathbf{1}_{\text{pos\_cons}}, \text{reduce}=\text{"amax"})$$
   $$\Delta B_{\text{false}} = \text{scatter\_reduce}(\text{dim}=1, \text{index}=E_{dst}, \mathbf{g} \odot \mathbf{1}_{\text{neg\_cons}}, \text{reduce}=\text{"amax"})$$

This formulation eliminates Python edge loops and enables parallel evaluation of 128 graphs in a single GPU kernel.
