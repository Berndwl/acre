# ACRE-RW: Value of Information (VOI) Planner v2

## 1. Multi-Component Objective

Rather than collapsing decisions into an opaque scalar metric, `RealWorldVoiPlanner` explicitly computes and records separate epistemic factors:

$$\text{Net VOI} = \text{Expected Information Gain} + 0.5 \cdot \text{Goal Progress} - c_w \cdot \text{Cost} - r_w \cdot \text{Risk} + \text{Reversibility Bonus}$$

- **Information Gain ($IG$)**: Shannon entropy reduction over active hypotheses.
- **Goal Progress**: Pruning fraction of unviable hypotheses.
- **Action Cost**: Execution time, network round trips, tool complexity.
- **Action Risk**: Likelihood of irreversible corruption.
- **Reversibility**: Bonus for actions that leave zero persistent state.

---

## 2. Myopic vs. Lookahead VOI

- **Myopic VOI (Depth 1)**: Evaluates the immediate expected information gain of the next candidate experiment.
- **Lookahead VOI (Depth 2 & 3)**: Implements bounded beam search over action sequences, simulating the posterior belief state of branch outcomes and selecting experiments that unlock high-value subsequent tests.
