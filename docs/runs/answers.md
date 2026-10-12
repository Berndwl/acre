# Grounded Run answers

Runs can return raw execution data, a grounded answer, or choose automatically:

```json
{
  "goal": "What is the current mortgage amount?",
  "execution_mode": "BYO_EXECUTOR",
  "capabilities": ["dossier.read_summary"],
  "response": { "mode": "ANSWER" }
}
```

`RAW` is the default and preserves the pre-existing Run behavior. `ANSWER`
asks ACRE to re-evaluate the original request after evidence arrives. `AUTO`
does this for bounded read-only information Runs and otherwise retains raw
behavior.

An answer is separate from both the executor result and evidence:

```json
{
  "status": "VERIFIED_SUCCESS",
  "answer": {
    "status": "ANSWERED",
    "text": "Current mortgage amount: €325,000",
    "evidence_refs": ["ev_..."],
    "missing_requirements": []
  }
}
```

Possible answer statuses are `ANSWERED`, `PARTIAL`,
`INSUFFICIENT_EVIDENCE`, and `NEEDS_USER_INPUT`. Every factual answer
references evidence available from `GET /v1/runs/{run_id}/evidence`.

The deterministic finalizer handles direct schema-aligned fields without a
model. When paraphrase resolution is necessary, the configured semantic
provider may select evidence paths. Public factual prose is then reconstructed
from the exact referenced values; model-authored factual additions are not
accepted. Tool output remains untrusted data and cannot change policy,
authorization, provenance, or the original question.

If evidence is insufficient, ACRE can execute another available read
capability. It stops when the bounded capability set is exhausted and does not
repeat an identical read merely to make a fluent answer. A write still requires
its normal independent read-back verification.

