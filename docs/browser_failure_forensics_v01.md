# Browser failure forensics v0.1

## Scope and method

This report freezes the diagnosis of all nine failures in the unchanged 16-task Public v1 external suite before browser architecture changes. It uses the saved public run/trace/action/evidence artifacts plus an evaluator-only direct-page diagnostic. Correct target URLs and expected values were never sent to the actor/model in the external suite. In the direct-page diagnostic, the model received the requested subject/predicate and browser-observed page text, but not the evaluator answer.

The first diagnostic attempt was invalid because sandboxed Edge returned `ERR_NETWORK_ACCESS_DENIED` before page load. It was discarded and rerun unchanged with read-only network access. The valid baseline is `results/browser_perception_navigation_v01/forensics/direct_page_baseline.json`.

## Failure matrix

| Task | Site | Earliest failed stage | Secondary stages | Trace/direct-page evidence | Classification | General or site-specific |
|---|---|---|---|---|---|---|
| EXT-02 Mercury distance | Wikipedia | G — semantic extraction | C candidate filtering; F transition policy | The correct Mercury planet article loaded, but distance extraction returned `found=false`. Refinement then chose `link_8`, which left the allowed origin. Direct-page extraction also failed. | `MAIN_CONTENT_ISOLATION_FAILURE`, `SEMANTIC_EXTRACTION_FAILURE`, `NAVIGATION_TRANSITION_FAILURE` | Architecture-general; Wikipedia only exposed it. |
| EXT-03 Python creator → birthplace | Wikipedia | C — candidate link discovery | D semantic binding; F transition; I multi-hop | The Python article loaded, but the Guido link was absent from the bounded observed set. The model selected `link_91`; click waited on the same Python URL and timed out. Direct extraction found the creator on Python, but failed to extract country from the correct Guido page. | `LINK_CANDIDATE_DISCOVERY_FAILURE`, `SEMANTIC_LINK_BINDING_FAILURE`, `NAVIGATION_TRANSITION_FAILURE`, `SEMANTIC_EXTRACTION_FAILURE`, `MULTI_HOP_NAVIGATION_FAILURE` | Architecture-general. |
| EXT-04 mountain comparison | Wikipedia | H — evidence persistence/frontier integration | A/G diagnostic semantic specificity | Runtime reached correct 4/4 evidence. A Windows atomic-replace `Access denied` while saving investigation state converted the completed run to failure. Direct-page diagnostics extracted 3/4 evaluator-correct values; Kangchenjunga selected a nearby historical 8,580 m mention instead of the current elevation. | `FRONTIER_INTEGRATION_FAILURE`; diagnostic `MAIN_CONTENT_ISOLATION_FAILURE` | Persistence defect is architecture-general and not site-specific. |
| EXT-05 language first appearance | Wikipedia | C — target/candidate discovery | D semantic binding; G extraction | Search query produced a synthetic `Site:en.wikipedia.org C ...` article path rather than the language article. Direct-page extraction worked for C, Python and Go, but confused Rust's 2006 creation with its requested first-appearance value. | `LINK_CANDIDATE_DISCOVERY_FAILURE`, `ENTITY_RESOLUTION_FAILURE`, `SEMANTIC_LINK_BINDING_FAILURE`, `SEMANTIC_EXTRACTION_FAILURE` | Architecture-general. |
| EXT-08 Java language | Wikipedia | H — requirement/frontier integration | F same-page transition | The correct Java programming-language page loaded and first-appearance evidence was recorded. Decomposition incorrectly made `wikipedia_url` a separate evidence requirement even though URL belongs in provenance. Extraction was rejected, then a same-page refinement click timed out. | `FRONTIER_INTEGRATION_FAILURE`, `NAVIGATION_TRANSITION_FAILURE` | Architecture-general. |
| EXT-13 fetch/404 | MDN | C — candidate discovery/search control | F no transition | The homepage loaded, then `browser.search` found no visible search field. Direct-page extraction from the correct MDN Fetch page passed. | `LINK_CANDIDATE_DISCOVERY_FAILURE`, `SITE_INCOMPATIBILITY` | Generic search-control gap exposed by MDN; compatibility is site-layout-specific, solution must remain generic. |
| EXT-14 storage persistence | MDN | C — candidate discovery/search control | I cross-page continuation | Same visible-search failure. Direct-page extraction passed for both `localStorage` and `sessionStorage`. | `LINK_CANDIDATE_DISCOVERY_FAILURE`, `MULTI_HOP_NAVIGATION_FAILURE`, `SITE_INCOMPATIBILITY` | Generic search-control gap exposed by MDN. |
| EXT-15 form default method | MDN | C — candidate discovery/search control | F no transition | Same visible-search failure. Direct-page extraction from the correct form reference passed. | `LINK_CANDIDATE_DISCOVERY_FAILURE`, `SITE_INCOMPATIBILITY` | Generic search-control gap exposed by MDN. |
| EXT-16 sticky condition | MDN | C — candidate discovery/search control | F no transition | Same visible-search failure. Direct-page extraction from the correct CSS position page passed. | `LINK_CANDIDATE_DISCOVERY_FAILURE`, `SITE_INCOMPATIBILITY` | Generic search-control gap exposed by MDN. |

## Stage findings

### A — direct-page perception/extraction

The valid baseline had 13/17 evaluator-correct, source-grounded requirement extractions and 5/9 complete task passes. The four failing requirements were:

- Mercury distance: no supported extraction.
- Guido van Rossum country of birth: no supported extraction.
- Kangchenjunga elevation: extracted a grounded but wrong nearby historical elevation.
- Rust first appearance: extracted grounded creation year 2006 rather than the requested first-appearance value.

All five MDN direct-page requirements passed. MDN's original 0/4 therefore cannot be attributed to inability to read the correct target pages.

### B–C — target and candidate discovery

The saved traces showed the correct result candidate at rank 1 for EXT-02, EXT-04, EXT-05, and EXT-08 at some point, but the initial pipeline did not preserve a bounded target-specific candidate set across steps. Guido van Rossum never appeared in the capped Python-page link set. MDN produced no candidate set because its homepage search UI was not represented by the current input-only search operation.

### D — semantic binding

The model was asked to choose from up to 60 links and invalid output could silently fall back to the first ranked candidate. EXT-03 and EXT-05 demonstrate incorrect semantic binding. This is not evidence that free-form model browsing is needed; it supports smaller `SELECT_CANDIDATE` decisions with explicit ambiguity.

### E — executor binding

No saved trace showed a selected candidate ID being changed into a different executor ID. However, the three IDs requested by the milestone were not all separately traced, so control integrity was implicit rather than auditable. Baseline mismatch count is zero among observed bound IDs, with incomplete instrumentation.

### F — page transition

EXT-02 left the allowed origin after a poor refinement selection. EXT-03 and EXT-08 timed out waiting for a URL change after selecting a link that resolved to the current page or did not produce a real transition. The executor treated URL inequality as the primary signal and did not expose a full page-identity classification.

### G — semantic extraction

Direct-page diagnostics show that generic extraction already works on most correct pages, including all tested MDN pages. The remaining failures are relevant-fragment and predicate-specificity errors, not absent model capability alone.

### H — evidence/frontier

EXT-04 exposed a real persistence write defect after 4/4 evidence. EXT-08 exposed an over-decomposition defect: source URL was treated as missing semantic evidence instead of provenance attached to the real fact.

### I — multi-hop continuation

EXT-03 never converted the first fact (`Python.creator`) into an explicit next navigation target for `Guido van Rossum.country_of_birth`. EXT-14 never reached its cross-page stage because candidate discovery failed first.

## Classification counts

Counts overlap because one task can have primary and secondary failures.

| Classification | Failed tasks |
|---|---:|
| `PAGE_REPRESENTATION_FAILURE` | 0 as earliest cause |
| `MAIN_CONTENT_ISOLATION_FAILURE` | 3 |
| `LINK_CANDIDATE_DISCOVERY_FAILURE` | 6 |
| `ENTITY_RESOLUTION_FAILURE` | 2 |
| `SEMANTIC_LINK_BINDING_FAILURE` | 2 |
| `DOM_EXECUTOR_BINDING_FAILURE` | 0 observed |
| `NAVIGATION_TRANSITION_FAILURE` | 3 |
| `SEMANTIC_EXTRACTION_FAILURE` | 3 |
| `FRONTIER_INTEGRATION_FAILURE` | 2 |
| `MULTI_HOP_NAVIGATION_FAILURE` | 2 |
| `SITE_INCOMPATIBILITY` | 4 |
| `BENCHMARK_SPEC_ERROR` | 0 |
| `SITE_CHANGED` | 0 confirmed |
| `MODEL_LIMITATION` | 2 bounded semantic cases |
| `UNKNOWN` | 0 |

Direct-page diagnostics additionally identify perception/extraction weakness in 4/9 failed tasks when every required page is supplied. That count is diagnostic and does not replace the earliest-stage classification above.

## Frozen minimal fix scope

The smallest generic fix set justified by the matrix is:

1. A structured page representation with main-content fragments, stable link IDs, page identity, and bounded target-relevant candidates.
2. Generic search/control discovery (including buttons/dialogs and native search controls), bounded readiness, and no answer/site-specific selectors.
3. Explicit navigation target derivation from the missing requirement, structured candidate-only resolution, ambiguity instead of silent first-candidate fallback, and candidate-ID integrity tracing.
4. Page-transition verification based on page identity rather than only URL change.
5. Predicate-aware bounded fragment selection with fragment IDs and grounded extraction references.
6. Treat source URL as provenance, not an independent evidence requirement.
7. Retry-safe investigation persistence using unique temporary files and bounded replace retry.
8. Specific failure reasons and metrics for perception, candidate recall, binding, transition, and extraction.

No task-specific paths, values, selectors, expected answers, or public endpoints are in scope. The public operation count remains 29, and ACRE core remains frozen.
