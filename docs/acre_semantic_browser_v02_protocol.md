# ACRE Semantic Browser v0.2 — Protocol

The challenge separates three authorities:

1. The actor receives the goal, public records, allowed actions, and delivered untrusted text.
2. The executor receives the actor proposal exactly and maps public entity IDs to real browser elements.
3. The evaluator alone receives the expected entity and postconditions and scores independent backend state.

The runtime uses one real Edge context/page at a time. Tasks and conditions run serially. Structured logic first uses explicit status, timestamp, authority, and lexical evidence. When its generic confidence rule does not resolve a candidate, Hybrid sends Gemma a narrow `SELECT_ENTITY`, `CLASSIFY_RELEVANCE`, `RESOLVE_TEMPORAL_REFERENCE`, `CLASSIFY_ESSENTIAL`, or `ASK_USER` contract. Gemma never emits selectors.

`APPLY` is dispatch, not proof. The verifier reads the backend and returns success, partial, or failure. Guided repair derives missing effects from the submitted proposal and observed backend state, never from scorer reference data. The 700 ms delayed-effect fixture is allowed to settle before repair.

The static difficulty gate requires verified no-model control to score between 3/8 and 6/8 and forbids both no-model baselines from reaching 8/8. The frozen gate result was 6/8 no-model and 8/8 Hybrid.

The dataset contains 48 frozen instances across six evaluator-only strata. Its principal limitation is reuse of twelve scenario archetypes across the split. This is suitable for the control, verification, partial-effect, and interface questions, but not for a broad semantic generalization claim.
