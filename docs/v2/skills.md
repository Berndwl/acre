# Transparent skills

A skill is a persisted, versioned requirement graph with a goal pattern, prerequisites, steps, allowed capabilities, verification requirements, provenance, validation report, and lifecycle status.

Lifecycle: `DRAFT → VALIDATING → VALIDATED`. Validation requires an explicit held-out-success result and failure-injection pass. Only `VALIDATED` skills are eligible for automatic discovery and reuse.

Reuse expands the skill into ordinary run requirements and plan nodes. The expansion is visible in the trace; a skill never becomes an opaque privileged executor. Nested skill references are checked for cycles and bounded to depth eight.

The alpha supports create/read/replace/delete, validation, discovery, transparent expansion, and cycle prevention. Automatic proposal/learning, held-out generalization metrics, and empirical step/model-call savings remain research work.
