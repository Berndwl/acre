# ACRE-RW: Predictive World Model

## 1. Principles of Predictive Epistemics

In traditional agent systems, observations are consumed reactively without prior expectations. In ACRE-RW:
1. Every diagnostic intervention is preceded by explicit **testable predictions**.
2. Hypotheses that accurately predict future observations gain higher planning weight.
3. Hypotheses that fail to predict future observations trigger `PREDICTION_MISMATCH` events and are demoted or contradicted.

---

## 2. Prediction Schema

```python
@dataclass
class Prediction:
    id: str
    hypothesis_id: str
    experiment_id: str
    statement: str
    predicted_outcome: Dict[str, Any]  # e.g. {"status": "PASS"}
    outcome_if_false: Dict[str, Any]   # e.g. {"status": "FAIL"}
    status: PredictionStatus           # PENDING, CONFIRMED, MISMATCH
```

---

## 3. Prediction Mismatch Handling

When an observation contradicts a prediction:
1. A first-class `PredictionMismatchRecord` is logged.
2. The affected hypothesis receives counter-evidence and is demoted or set to `CONTRADICTED`.
3. Predictive reliability scores for the hypothesis, provider, and applied skills are updated downwards.
4. The `HypothesisSpaceMonitor` checks whether the consecutive mismatch threshold has been reached to trigger search broadening.
