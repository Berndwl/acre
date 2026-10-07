# Public API v0.1 baseline

The existing ACRE runtime already had advanced stateful use-case routes under `/v1/sessions`, plus internal provenance, temporal state, provider abstractions, and a frozen DRIG selector. DRIG is an evaluation harness; it is not mounted into the product API.

The product adapter added in v0.1 is isolated in `src/acre/public_api`. It does not rewrite the ACRE core. Existing session, observation, decision, and result routes remain available. Public state can be accumulated by passing a `session_id` to `/v1/next` and then calling `/v1/sessions/{session_id}/next`.

Core and DRIG frozen-file hashes are checked after integration. The public layer treats rich internal epistemic state as an implementation concern and exposes only lightweight facts, candidates, decisions, and provenance summaries.
