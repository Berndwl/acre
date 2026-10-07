# ACRE Investigation State & Evidence Frontier v0.1 — Results

## Outcome

The exact frozen Wikipedia regression changed from `VERIFIED_FAILURE` to `VERIFIED_SUCCESS` without changing its goal, requested property, entities, capabilities, or `max_steps`. The runtime collected one provenance-linked observation for Mercury, Venus, Earth, and Mars, normalized all durations to seconds, and selected Venus with deterministic `MAX`.

The improvement came from persistent investigation state and frontier-first source selection. It did not require a larger model, more context, a higher step budget, a hardcoded winner, fixed numeric answers, or an ACRE core change.

## Old versus new

| Metric | Old | New |
|---|---:|---:|
| Result | `VERIFIED_FAILURE` | `VERIFIED_SUCCESS` |
| Evidence coverage | 2/4 implicit | 4/4 explicit |
| Model calls | 8 | 5 |
| Browser observations | 17 | 12 |
| Unique pages | 3 useful pages | 5 pages including seed |
| Source revisits | repeated Mercury/Venus | 0 |
| Frontier updates | 0 | 4 |
| No-progress model calls | repeated | 0 |
| Semantic loop | Mercury ↔ Venus | none |
| Final comparison | unavailable | deterministic `MAX` |

Successful run: `run_f8ebd949bbb74ba7a32e347af690a61e`.

## Evidence

| Subject | Observed value | Canonical seconds | Source |
|---|---:|---:|---|
| Mercury | 58.646 days | 5,067,014.4 | `https://en.wikipedia.org/wiki/Mercury_(planet)` |
| Venus | 243.0226 days | 20,997,152.64 | `https://en.wikipedia.org/wiki/Venus` |
| Earth | 0.99726968 days | 86,164.100352 | `https://en.wikipedia.org/wiki/Earth` |
| Mars | 1.025957 days | 88,642.6848 | `https://en.wikipedia.org/wiki/Mars` |

Every record retained page URL, title, observation ID, retrieval time, raw value, canonical value, evidence text reference, and semantic operation. Evidence status remained `OBSERVED`; model output was not promoted to `VERIFIED`.

## Required answers

1. **Did the original task change to success?** Yes, from `VERIFIED_FAILURE` to `VERIFIED_SUCCESS`.
2. **Were all four planets sufficiently sourced?** Yes. All four actual Wikipedia articles were visited.
3. **Was evidence stored independently?** Yes, one distinct evidence record per requirement.
4. **Was provenance retained?** Yes, including URL, title, observation ID, retrieval time, and extraction metadata.
5. **Was the correct attribute extracted?** Yes, `sidereal_rotation_period`; orbital period and synodic/solar day did not satisfy it.
6. **Were units normalized deterministically?** Yes, to absolute duration in seconds while retaining raw values.
7. **Was final comparison deterministic?** Yes, `DETERMINISTIC_MAX`; the model did not choose the winner.
8. **How many model calls?** Five: one Mercury entity resolution plus four narrow attribute extractions.
9. **Compared with the previous eight?** Three fewer, a 37.5% reduction.
10. **How many browser observations?** Twelve.
11. **Compared with the previous seventeen?** Five fewer, a 29.4% reduction.
12. **How many unique pages?** Five: the seed page and four entity articles; the Mercury disambiguation transition was observed within the Mercury route.
13. **How many revisits?** Zero source or semantic-entity revisits.
14. **How many revisit attempts were prevented?** Zero in the successful real run; the controlled loop test rejected a satisfied Mercury target and selected Earth from the frontier.
15. **Did the Mercury–Venus loop recur?** No.
16. **Was a semantic loop detected?** No loop arose in the successful run; repeated signatures are detected in controlled tests.
17. **Did ACRE replan from the frontier?** Frontier-first selection avoided the need for a real-run replan. Controlled tests verify the replan target remains a missing requirement.
18. **Did every major evidence step progress?** Yes. Each entity extraction moved coverage by +1. The seed page intentionally added no requirement evidence.
19. **How many no-progress model calls?** Zero in the final run.
20. **Was coverage 4/4?** Yes.
21. **Was there an unsupported final answer?** No; synthesis occurred only after complete coverage.
22. **Was there source/reference leakage?** No. Requirements came from the user goal; values came from observed pages. No scorer answer or fixed value was available to the actor.
23. **Did restart/resume preserve state?** Yes. After an API-runtime restart the three read endpoints reconstructed four evidence records, five source visits, and a complete frontier from disk. A controlled 2/4 resume test reloaded the same run and selected `Earth.sidereal_rotation_period` without repeating satisfied extraction.
24. **Did controlled tests pass?** Yes: 73 targeted Python tests passed, including 12 investigation-specific tests and 14 Developer Platform tests; 4 TypeScript SDK tests also passed.
25. **Did real Wikipedia behavior improve?** Yes: failure with a semantic loop became complete verified success with fewer calls and observations.
26. **Does the mechanism generalize beyond Wikipedia?** The state, evidence, normalization, conflict, persistence, progress, and loop contracts are tool-independent. External generalization beyond browser remains to be empirically measured.
27. **Was ACRE core modified?** No. Changes are confined to the Developer Platform runtime/state/API, SDKs, and UI.
28. **Is it suitable for browser, RAG, email, and multi-tool workflows?** The abstraction is suitable; browser is validated, while the other adapters remain beta integrations.

## API and persistence

Added:

- `GET /v1/runs/{run_id}/state`
- `GET /v1/runs/{run_id}/evidence`
- `GET /v1/runs/{run_id}/frontier`
- `POST /v1/runs/{run_id}/resume`

The TypeScript and .NET SDK definitions expose matching methods. The playground includes a multi-source investigation preset and renders coverage, per-requirement state, next target, and prevented revisits.

## Verdicts

- `INVESTIGATION_STATE_SUPPORTED`
- `EVIDENCE_FRONTIER_SUPPORTED`
- `SEMANTIC_LOOP_CONTROL_SUPPORTED`
- `MULTI_SOURCE_BROWSER_INVESTIGATION_SUPPORTED`

The loop-control verdict combines the real disappearance of the prior loop with deterministic controlled-loop coverage. It does not claim that every possible browser loop is solved.

## Product readiness

| Component | Classification |
|---|---|
| investigation.state | BETA |
| investigation.evidence | BETA |
| investigation.frontier | BETA |
| investigation.progress | BETA |
| investigation.loop_detection | EXPERIMENTAL |
| investigation.persistence | BETA |
| browser.multi_source_research | EXPERIMENTAL |
| SDK investigation APIs | BETA |
| Playground investigation UI | BETA |

## Claim discipline

This result supports the claim that explicit persistent evidence and frontier management fixed this reproduced multi-page failure. It does not establish universal web-research reliability. The next falsification target is a held-out multi-source task using a different attribute, domain, and source topology.
