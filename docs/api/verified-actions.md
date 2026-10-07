# Verified actions

Low-level routes are available for developers who own orchestration:

- `POST /v1/actions/prepare` never executes.
- `POST /v1/actions/{id}/execute` is Managed-only.
- `POST /v1/actions/{id}/result` accepts BYO results without granting verified provenance.
- `POST /v1/actions/{id}/verify` compares independent observation with expected effects.
- `POST /v1/actions/{id}/repair` prepares failed-effect repair.
- `POST /v1/actions/{id}/authorize` separates high-impact authorization from semantic confidence.

Idempotency keys are accepted on run creation and managed execution. Existing Verified Action Runtime contracts remain the underlying action representation.
