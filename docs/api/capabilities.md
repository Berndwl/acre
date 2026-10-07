# Capability registration

Register capabilities with `POST /v1/capabilities`. Fields include provider-neutral argument/output schemas, side-effect class, executor operation, preconditions, expected effects, verification capability, authority, idempotency, reversibility, risk, workspace, and metadata.

The frozen CRUD surface is:

- `GET /v1/capabilities`
- `POST /v1/capabilities`
- `GET /v1/capabilities/{capability_id}`
- `PUT /v1/capabilities/{capability_id}`
- `DELETE /v1/capabilities/{capability_id}`

Model-specific prompts do not belong in capability definitions. `READ_ONLY`, `REVERSIBLE`, `SIDE_EFFECT`, and `HIGH_IMPACT` control default verification and authorization behavior. `authoritative_for` distinguishes external facts from model proposals.
