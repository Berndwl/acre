# Browser perception

Managed Browser treats page content as untrusted observation data. It does not pass a raw DOM dump to the model and page text cannot modify the goal, authorization, provenance, or control policy.

Each `browser.read_page` observation produces a bounded structured representation:

- page identity: loaded URL, canonical URL, title, main heading, and content hash;
- primary text selected from semantic `main`, `article`, or `role=main` regions, with a bounded body fallback;
- typed fragments from headings, paragraphs, definition lists, tables, code blocks, and notes;
- visible links with stable observation-local candidate IDs, absolute URLs, semantic region, nearby text, heading context, role, and visited state;
- visible controls and perception-size metrics.

The runtime ranks visible same-origin links using main-content membership, target terms, nearby context, heading context, and visited state. At most 20 candidates are exposed to semantic resolution. The model can select only a supplied `candidate_id` or report ambiguity.

For extraction, ACRE selects at most 12 relevant fragments using subject, predicate, attribute, heading, and structure. A semantic extraction must return a `source_fragment_id` and a supporting quote. The quote is checked against that fragment before observed evidence is recorded. Model output alone is never provenance.

Search-control discovery is generic: visible search inputs, searchboxes, search regions, or a visible search trigger that reveals a field. It contains no expected answers, benchmark entities, or site-specific evidence selectors. The only compatibility behavior is generic dynamic-content readiness and semantic-root fallback.

Screenshots are not required by this implementation. `SCREENSHOT_REQUIRED` remained zero because structured DOM perception was sufficient for the evaluated paths.

