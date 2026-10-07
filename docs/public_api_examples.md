# Public API examples

The executable product gallery is available at `/examples`, with stable deep links such as `/examples/crm-false-success`, `/examples/wikipedia-planet-comparison`, and `/examples/byo-order-fulfillment`. The page imports the official `@acre/sdk/browser` entrypoint and uses its Runs, Actions, Trace, Events, State, Evidence, and Frontier helpers for live execution. The SDK still calls the canonical `POST /v1/runs` contract; there is no demo-only runtime. Each modal keeps the equivalent TypeScript SDK, browser SDK, cURL, Fetch API, and .NET examples visible.

The executable fixtures in `src/acre/public_api/examples.py` cover twenty practical categories with the same `DecisionContext` and engine:

1. Smart home — observe boiler state.
2. Proactive reminder — no action when the bin is already outside.
3. Package detection — request independent observation.
4. Document version — retrieve the current plan.
5. Inventory — refresh stale stock.
6. Meeting preparation — retrieve only the missing current document.
7. Model routing — use the smallest local model for formatting.
8. Model avoidance — answer verified battery state directly.
9. Semantic interpretation — use a model.
10. User-question avoidance — act from already-known constraints.
11. User question required — ask for unavailable food restrictions.
12. Failed action — inspect the unknown precondition, not blind retry.
13. Conflicting sensors — choose a discriminating observation.
14. Preference freshness — inspect recent behavior.
15. Workflow completion — verify budget before submission.
16. Travel — refresh stale travel duration.
17. Informational message — no action without goal impact.
18. Personal file search — retrieve the current document.
19. Device maintenance — read usage rather than infer from calendar age.
20. World model — prefer a real observation when simulation reliability degraded.

Current expected distribution: 2 `NO_ACTION`, 2 `MODEL`, 7 `OBSERVE`, 3 `TOOL`, 3 `RETRIEVE`, 2 `ANSWER`, and 1 `ASK_USER`.
