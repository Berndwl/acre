# Browser navigation

Navigation is driven by the missing evidence requirement, not by the most recently interesting link.

The internal flow is:

1. derive `{entity, purpose: SATISFY_REQUIREMENT, requirement}` from the frontier;
2. perform read-only site search when the target page is not current;
3. generate at most 20 visible, same-origin candidate links;
4. resolve to current page, one supplied candidate ID, or `AMBIGUOUS`;
5. bind that exact candidate ID to the observed DOM link index and URL;
6. execute the bound node;
7. observe page identity again;
8. classify the transition before extraction.

The invariant is traced explicitly:

`model_selected_candidate_id == action_prepared_candidate_id == executor_target_candidate_id`

If the observed DOM index no longer resolves to the same absolute URL, execution stops with `CONTROL_INTEGRITY_FAILURE`; it does not silently resolve a different link.

Transitions are classified as `TRANSITION_CONFIRMED`, `NO_TRANSITION`, `WRONG_TARGET`, `REDIRECTED`, or `AMBIGUOUS_TRANSITION`. Verification compares both the loaded URL and canonical identity. A successful click or dispatch is not sufficient evidence of reaching the target.

Allowed-origin policy is checked before direct navigation and after search/click. Candidate filtering removes cross-origin targets. Page content remains data and cannot expand the allowlist or authorize an action.

The frozen navigation diagnostic achieved Recall@5/@10/@20 of 88.9%, 100% semantic selection on applicable candidate sets, 100% candidate-to-executor binding, and 100% target transition after a bound selection. The remaining missed candidate was MDN CSS `position` search discovery.

