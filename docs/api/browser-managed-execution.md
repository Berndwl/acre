# Managed Browser execution

Managed Browser is a capability family behind the normal Runs API. It does not add browser-specific public endpoints.

```text
POST /v1/runs
  capabilities:
    - browser.navigate
    - browser.search
    - browser.read_page
    - browser.click
```

The executor is read-only for the public external profile. Navigation, visible site search, page reading, and link activation are allowed. Login, editing, posting, upload, purchase, deletion, and account mutation are outside this profile.

The run exposes normal Public v1 surfaces: status, trace, SSE, state, evidence, frontier, cancel, input, and persisted resume. Browser observations include structured page identity and bounded candidates. Evidence includes an observation-backed source URL and fragment reference.

Useful trace events include `PAGE_OBSERVED`, `PAGE_NORMALIZED`, `NAVIGATION_TARGET_DERIVED`, `LINK_CANDIDATES_GENERATED`, `ENTITY_RESOLUTION_REQUESTED`, `ENTITY_RESOLUTION_COMPLETED`, `NAVIGATION_TARGET_BOUND`, `NAVIGATION_EXECUTED`, `PAGE_TRANSITION_VERIFIED`, `PAGE_TRANSITION_FAILED`, `EVIDENCE_FRAGMENT_SELECTED`, `SEMANTIC_EXTRACTION_REQUESTED`, and `SEMANTIC_EXTRACTION_COMPLETED`.

Managed Browser v1 is `BETA` for controlled, allowlisted, read-only browsing. It does not promise arbitrary-web autonomy or perfect semantic extraction.
