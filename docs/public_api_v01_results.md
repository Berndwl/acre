# ACRE Public Decision API v0.1 results

1. **Canonical contract:** `goal + state + options -> DecisionResponse`, implemented by `AcreDecisionEngine.decide(context)` and exposed as `POST /v1/next`.
2. **Thin wrappers:** `/route`, `/model`, `/should-act`, `/observe-next`, `/verify`, `/freshness`, `/conflict`, `/ask`, `/retry`, `/tool`, `/trust`, `/escalate`, `/check-before-act`, and `/attention` adapt to the canonical context.
3. **One engine for examples:** Yes. All twenty fixtures invoke the same engine.
4. **NO_ACTION:** 2 of 20 examples (10%).
5. **MODEL:** 2 of 20 examples (10%).
6. **OBSERVE:** 7 of 20 examples (35%).
7. **TOOL:** 3 of 20 examples (15%). Retrieval and direct answer account for most of the remainder.
8. **Duplicated decision logic:** No endpoint has its own selector. Route-specific code only normalizes input and shapes output. Verification/freshness/trust adapters compute domain-neutral evidence attributes before delegating.
9. **Stateless use:** Yes, through `/v1/next` and every convenience route.
10. **Stateful use:** Yes, by supplying `session_id` and using `/v1/sessions/{session_id}/next`; existing advanced use-case sessions are preserved.
11. **Can model output self-verify?** No. Model provenance marked `VERIFIED` is downgraded to `PROPOSED`; external evidence is required.
12. **LocalLM Auto routes:** Yes: none/direct answer, small or large model tiers, tools, observations/vision, retrieval, and user questions are representable.
13. **Core change required:** No. The public API is an adapter/service layer; frozen ACRE core and DRIG selector files were not edited.
14. **Simplest website demos:** Order fulfillment (OBSERVE beats MODEL), trash reminder (NO_ACTION), and current delivery status (TOOL beats MODEL).

Result reporting compares expected and observed effects and deliberately does not promote a dispatch or success report to verified state. The developer playground is available at `/acre/api-playground`; complete OpenAPI is at `/docs`.
