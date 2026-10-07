# Capability retrieval architecture

Registration, exposure, selection, authorization and verified success are separate boundaries.

```text
registered registry
  → workspace visibility
  → discovery_enabled
  → explicit/group scope
  → operation and risk policy
  → frontier requirement
  → lexical + semantic retrieval
  → optional policy-safe tiny reranking
  → bounded shortlist
  → ACRE selection
  → execution
  → independent verification
```

Hard filters always run before semantic retrieval. Capability text is built deterministically from safe metadata: ID, name, description, domain, entities, tags, operation class, semantic roles and bounded examples. Credentials, handler source and arbitrary secrets are not indexed.

The implementation keeps an in-memory vector cache keyed by a metadata hash. Create, update and delete invalidate the affected vector synchronously. A restarted process deterministically rebuilds vectors from capabilities present in its registry; locally registered callbacks resynchronize metadata after application restart, as in the existing SDK lifecycle.

Retrieval runs at initial scope resolution and again for the current planned frontier requirement. Scores only rank possible capabilities. Existing action authorization, preconditions and verification remain authoritative.

Reranking is an optional escalation after hybrid retrieval. The current product default remains hybrid-only because the frozen v0.1 reranking benchmark did not show aggregate value. When enabled experimentally, a broader safe pool is scored by a cross-encoder and reduced to the existing bounded shortlist. Retrieval and reranker scores remain separate. See [Capability reranking](capability-reranking.md).
