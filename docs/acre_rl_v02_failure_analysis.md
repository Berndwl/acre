# ACRE-RL v0.2 Failure Analysis

## Primary result

The v0.1 failure `FALLBACK_TOO_EARLY` was not repaired by the first trust-gate design. T1, T2 and T3 still escalated every rollout decision, giving 0% learned automation despite 100% success. This is `POLICY_UNDERTRUST` / `FALLBACK_TOO_EARLY`.

T4 removed the trust gate and automated 98.6% of decisions, but achieved 0/12 goals in both IID and OOD scenario sets. This is `POLICY_OVERTRUST`.

## Calibration mismatch

Validation-only calibration reported 100% eligibility for T1-T4, but rollout eligibility was 0% for T1-T3. The current familiarity/trust signals are therefore not stable enough across the decision-state representation used by the simulator rollout. The resulting class is `TRUST_SIGNAL_UNINFORMATIVE`, not a justification to widen automation.

## Live gate

The live Mineflayer gate was not executed because the protocol required at least one non-zero automation regime without catastrophic simulator regression. That prerequisite was not met. No v0.2 live automation claim is made.

## Architectural implication

The experiment does not justify a larger RL model, a new ACRE core change, or a v0.5 policy. The next useful work is to improve state/trust calibration only if a concrete, reproducible trust-signal failure is isolated; otherwise the research priority moves to long-lived/continual ACRE.
