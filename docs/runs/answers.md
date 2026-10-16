# Grounded Run outputs

Runs can return raw execution data, a grounded answer, or choose automatically:

```json
{
  "goal": "What is the current mortgage amount?",
  "execution_mode": "BYO_EXECUTOR",
  "capabilities": ["dossier.read_summary"],
  "response": { "mode": "ANSWER" }
}
```

The additive `outputs` contract can request a grounded answer, a bounded
decision, or both from the same evidence-gathering Run:

```json
{
  "goal": "Check dossier readiness and determine the next step.",
  "execution_mode": "BYO_EXECUTOR",
  "capabilities": ["dossier.read_summary", "dossier.validate", "hdn.get_statuses"],
  "outputs": {
    "answer": { "enabled": true, "locale": "nl-NL", "style": "CONCISE" },
    "decision": {
      "question": "Which next step is appropriate?",
      "options": [
        { "id": "REQUEST_DOCUMENT", "description": "Request a missing required document." },
        { "id": "MANUAL_REVIEW", "description": "Have conflicting data reviewed." },
        { "id": "NO_ACTION", "description": "No follow-up action is needed." }
      ],
      "allow_abstain": true,
      "minimum_confidence": 0.65
    }
  }
}
```

ACRE finalizes the decision before the answer. The decision model can select
only one of the supplied IDs and never executes that option. Policy,
authorization and execution remain separate ACRE controls. If confidence is
below the requested threshold or the prediction set contains multiple options,
the decision is `AMBIGUOUS` and `selected_option_id` is null.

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
    "text": "Current mortgage amount: EUR 325000",
    "evidence_refs": ["ev_..."],
    "missing_requirements": []
  }
}
```

For new integrations, read `outputs.answer` and `outputs.decision`. The
top-level `answer` field and `response.mode` remain compatibility aliases.
Decision statuses are `DECIDED`, `AMBIGUOUS`, `INSUFFICIENT_EVIDENCE`,
`NEEDS_USER_INPUT`, `NOT_APPLICABLE`, and `BLOCKED`.
`confidence_kind` distinguishes a provider probability from
`NORMALIZED_SIMILARITY`; consumers must not treat the latter as a calibrated
probability. A decision is a bounded proposal and always reports
`affects_execution: false`.

Run, answer and decision statuses deliberately remain independent. For
example, a valid grounded answer plus an ambiguous decision produces a
`VERIFIED_PARTIAL` Run rather than a false failure or false success.

Possible answer statuses are `ANSWERED`, `PARTIAL`,
`INSUFFICIENT_EVIDENCE`, and `NEEDS_USER_INPUT`. Every factual answer
references evidence available from `GET /v1/runs/{run_id}/evidence`.
`ANSWERED` has no missing requirements. Every other answer status must identify
at least one concrete missing requirement; contradictory model proposals are
rejected and may be retried within the Run's model-call budget.

With `NO_MODEL`, the deterministic finalizer handles exact schema/path matches.
With semantic selection enabled, ACRE builds an internal catalog of observed
facts and lets the configured provider select only opaque fact IDs. The model
also judges whether that selection completely answers the original request,
including broad synthesis requests that do not name individual fields. ACRE
rejects unknown IDs and reconstructs public factual prose from the exact
recorded values; model-authored factual additions are never accepted. The
selection contract is independent of the request language and capability/tool
names. Tool output remains untrusted data and cannot change policy,
authorization, provenance, or the original question.

If evidence is insufficient, ACRE can execute another available read
capability. It stops when the bounded capability set is exhausted and does not
repeat an identical read merely to make a fluent answer. A write still requires
its normal independent read-back verification.

