# Verified GUI actions

The native lifecycle is:

```text
READY → EXECUTED_UNVERIFIED → VERIFIED_SUCCESS | VERIFIED_PARTIAL | VERIFIED_FAILURE
```

`SET_TEXT`, `SET_CHECKED`, `CLICK`, and `KEYPRESS` are dispatched only against an allowed window. The executor deliberately returns `verified: false`. The runtime then reads every declared postcondition through the provider.

The five-scenario real smoke run produced three verified successes. It detected both injected non-successes (`partial`, `executor_error`) and recovered `ignore_first` with a bounded second action. No injected failure was promoted to success.
