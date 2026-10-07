# ACRE browser perception and navigation v0.1 results

## Verdicts

- Page perception: `GENERIC_PAGE_PERCEPTION_PARTIALLY_SUPPORTED`
- Navigation: `GENERIC_BROWSER_NAVIGATION_PARTIALLY_SUPPORTED`
- Disambiguation: `SEMANTIC_ENTITY_RESOLUTION_PARTIALLY_SUPPORTED`
- Multi-hop: `NOT_SUPPORTED`
- Managed Browser: `MANAGED_BROWSER_BETA_SUPPORTED`

Managed Browser meets the stated beta gate exactly: 12/16 verified successes, zero false successes, at least 50% on every domain, no uncontrolled loops, complete provenance for all successes, bounded candidates/model calls, and no task-specific answer logic. The partial component verdicts remain appropriate because direct perception missed 2/17 requirements, target recall missed 1/9 diagnostics, and the only explicit multi-hop task failed safely as ambiguous.

## Baseline and failure forensics

The frozen baseline was 7/16 success: Wikipedia 3/8, Python Docs 4/4, MDN 0/4. The nine failures were analyzed before implementation in `docs/browser_failure_forensics_v01.md`.

Overlapping original failure counts were:

| Failure class | Tasks |
|---|---:|
| Main-content/perception isolation | 3 |
| Candidate discovery | 6 |
| Entity resolution | 2 |
| Semantic selection | 2 |
| DOM/executor binding mismatch | 0 |
| Navigation transition | 3 |
| Semantic extraction | 3 |
| Frontier/persistence integration | 2 |
| Multi-hop continuation | 2 |
| Site compatibility | 4 |

Direct-page baseline extraction succeeded on 13/17 requirements and 5/9 complete failed-task groups. Crucially, all five MDN direct-page requirements passed, proving that MDN's 0/4 baseline was primarily discovery/navigation rather than target-page unreadability.

## Generic changes

The implementation adds no new public operation and no task-specific branch. The generic changes are:

- structured page identity and main-content representation;
- typed, bounded fragments and visible controls;
- at most 20 visible, same-origin, target-relevant link candidates;
- observation-stable candidate IDs with exact DOM index/URL integrity checking;
- explicit frontier-derived navigation targets;
- `SELECT_CANDIDATE` semantics with explicit ambiguity and no first-link fallback;
- verified page transitions using loaded and canonical identities;
- predicate-aware selection of at most 12 fragments;
- extraction grounded to a `source_fragment_id` and quote;
- source URL treated as provenance rather than a standalone evidence requirement;
- unique-temp, retry-safe Investigation State persistence on Windows;
- specific structured trace events and perception/navigation metrics.

The only compatibility behavior is generic readiness/search-control handling. No MDN selectors, expected section IDs, benchmark values, gold URLs, or answer logic entered the actor.

## Diagnostic results

### Direct-page perception

| Metric | Before | After |
|---|---:|---:|
| Requirement-level grounded correctness | 13/17 | 15/17 |
| Complete task-group success | 5/9 | 7/9 |

The remaining direct-page weaknesses were a fragment-ID/support mismatch around Kangchenjunga and semantic confusion between Rust creation/first-appearance dates. The external current-page run later recorded the current Wikipedia `First appeared January 20, 2012` field with provenance; the stale evaluator gold was adjudicated separately as `SITE_CHANGED`.

### Target discovery, selection, and binding

| Metric | Result |
|---|---:|
| Target Recall@5 | 88.9% |
| Target Recall@10 | 88.9% |
| Target Recall@20 | 88.9% |
| Semantic selection accuracy when target present | 100% |
| Candidate-to-executor binding integrity | 100% |
| Bound execution to intended target | 100% |

The remaining recall miss was MDN CSS `position`. The full task consequently failed without guessing.

## Same frozen 16-task rerun

| Metric | Baseline | Final |
|---|---:|---:|
| Verified success | 7 | 12 |
| Verified failure | 9 | 4 |
| False success | 0 | 0 |
| Mean evidence coverage | 53.125% | 75% |
| Total model calls | 73 | 86 |
| Median model calls/task | 4.5 | 4.0 |
| Total browser observations | 117 | 97 |
| Median browser observations/task | 6 | 5 |
| Unique pages (summed per task) | 23 | 30 |
| Page revisits | 1 | 0 |
| Semantic revisits | 0 | 0 |
| Loops detected | 0 | 0 |
| No-progress model calls | 7 | 3 |
| Median latency | 9,543 ms | 10,266 ms |

Model calls rose in total because five additional tasks completed with full evidence, while calls per median task and no-progress calls fell. Final model usage was 86 calls and 213,789 input/output tokens, averaging 2,485.92 tokens per call. There were 29 semantic-selection calls and 28 semantic-extraction calls.

### Per domain

| Domain | Baseline | Final |
|---|---:|---:|
| Wikipedia | 3/8 | 7/8 |
| Python Docs | 4/4 | 2/4 |
| MDN | 0/4 | 3/4 |

Python Docs regressed by two tasks because Gemma/provider output was not valid JSON during grounded extraction, not because target navigation failed. Both correct target pages were reached and normalized before safe failure. This prevents a claim of uniform improvement.

### Per task class

| Class | Success |
|---|---:|
| Cross-page evidence | 2/3 |
| Deterministic comparison | 4/4 |
| Documentation navigation | 5/8 |
| Entity disambiguation | 2/2 |
| Multi-entity collection | 5/5 |
| Multi-hop | 0/1 |
| Semantic nuance | 3/4 |
| Single-source extraction | 6/9 |

### Transition and perception metrics

The final suite recorded 56 navigation attempts: 56 confirmed, zero wrong-target, zero no-transition, and zero verification failures. Across page observations, raw DOM size totaled 42,558,324 characters versus 2,926,623 normalized primary-content characters (6.9%). There were 69,258 raw links, 815 bounded candidates, 4,672 main-content fragments, and 480 model-visible fragments.

## Remaining failures

| Task | Safe terminal reason | Interpretation |
|---|---|---|
| EXT-03 | `ENTITY_AMBIGUOUS` | Current Python page was not confidently accepted/linked for the first hop; no arbitrary choice. |
| EXT-09 | invalid JSON during grounded extraction | Correct `dict.get` page reached; provider/interface extraction failure. |
| EXT-10 | invalid JSON during grounded extraction | Correct `Path.exists` page reached; provider/interface extraction failure. |
| EXT-16 | invalid JSON after reaching a broader MDN Web page | Target discovery/extraction did not produce supported evidence. |

No final task had incomplete evidence presented as success. All 12 successes expose final evidence IDs, browser observation provenance, source URLs, and sufficient frontier completion.

## Integrity and freeze

The first frozen rerun exposed one generic verifier defect: `/3/` loaded successfully while its canonical URL was `/3/index.html`, but only the canonical path was compared. This was fixed generically by accepting the exact loaded URL or canonical identity, re-frozen, and the entire suite rerun. Evaluator-only numeric rounding accepted 0.387098 AU as approximately 0.39 AU. A separate evaluator artifact documents current Wikipedia Rust data as site drift; actor inputs remained unchanged.

ACRE core, decision core, and Verified Action Runtime hashes remained unchanged. The final external runner, task set, runtime, browser executor, and adjudication hashes are recorded in `results/browser_perception_navigation_v01/refrozen_manifest.json`.

The optional plain-Gemma comparator was not run: the repository did not provide a clean, equivalent cross-site repaired model-only condition without new benchmark engineering. Prior malformed-interface model-only results were not reused as a semantic comparison.

