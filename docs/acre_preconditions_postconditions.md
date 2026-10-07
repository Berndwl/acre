# Preconditions and postconditions

Preconditions answer whether execution is currently safe and technically possible. Authorization is separate. The controlled benchmark prevented 24 avoidable executions: false readiness, unknown readiness and concurrent-version conflicts.

Postconditions describe observable effects, not executor claims. Multiple required effects allow partial classification. For example, a file move can independently check destination existence, source absence and content identity. If only two hold, status is `VERIFIED_PARTIAL`.

Verification strength is qualitative: `NONE`, `WEAK`, `DIRECT`, `INDEPENDENT` or `MULTI_SOURCE`. The runtime does not translate these labels into invented probabilities.

The evaluated static policy skips read-only actions and verifies side effects. This removed 12 unnecessary observations while preserving zero false-success.

