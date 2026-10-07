# Investigation runtime

The Investigation Runtime is a tool-independent layer in the Developer Platform. It leaves the ACRE decision core, Verified Action Runtime, capability registry, and browser executor intact.

The loop is:

1. Derive explicit evidence requirements from a supported comparison or collection goal.
2. Select the first missing requirement from the frontier.
3. Observe an authoritative source with an allowed capability.
4. Ask a model only for narrow entity resolution or attribute extraction when needed.
5. Normalize the value deterministically and retain source/observation provenance.
6. Update coverage and persist state atomically.
7. Detect duplicate sources, repeated semantic transitions, conflicts, and no-progress sequences.
8. Synthesize only after complete evidence coverage; comparisons use deterministic `MIN` or `MAX`.

The state model is independent of Playwright. Browser navigation is the first real external validation, while controlled tests cover deduplication, conflict, progress, loop signatures, and restart reconstruction.

