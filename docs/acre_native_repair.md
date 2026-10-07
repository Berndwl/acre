# Native repair

Repair begins from independently observed failed postconditions. It does not replay the entire skill by default.

Current repair output is deliberately bounded:

- `NONE` when no failed effect exists;
- `REOBSERVE_OR_TARGETED_REPAIR` with the exact failed postcondition ids;
- `blind_retry: false` in every repair proposal.

The controlled `ignore_first` scenario demonstrates a justified repeat after the first click produced new evidence (`status_text=unchanged`). The partial and executor-error scenarios stop as failures instead of claiming completion.

Stale semantic skills are checked against required element ids before execution. Missing controls yield `STALE_SKILL` and `may_execute: false`.
