# ACRE browser integrity benchmark

The benchmark contains 40 frozen tasks and six conditions, split 12/20/8 across calibration, test and holdout. It uses a local deterministic web application, one persistent headless Microsoft Edge context, real DOM interaction, and an independent in-memory backend as scoring authority.

Task strata are DIRECT, SEMANTIC_BIND, ACTION_SELECTION, MULTI_STEP, FAILURE_RECOVERY, UI_SHIFT, SECURITY and ALREADY_SATISFIED. Sections are customer, files, calendar, email, settings, tasks, search and admin-test. Sixteen tasks carry frozen failure mappings.

The integrity gate requires reference-field isolation, one active interactive task, one browser page, security-text delivery, a contradictory argument test, a wrong-action mutation and exact proposal/executor/browser provenance. No empirical split runs unless every gate passes.

Frozen artifacts live under `results/interactive_control_integrity_v01/`.
