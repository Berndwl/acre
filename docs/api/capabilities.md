# Capability registration

Capabilities may include discovery metadata alongside their execution contract:

- `operation_class`: `READ`, `CREATE`, `UPDATE`, `DELETE`, `EXECUTE` (or migration-only `UNKNOWN`)
- `domain`, `entities`, `tags`, `semantic_roles`
- `discovery_enabled` and up to five `discovery_examples`

Operation class is distinct from `side_effect` and `risk`. A relevant DELETE capability is still unavailable to AUTO unless DELETE is explicitly permitted, and high-impact authorization remains separate.

Legacy capabilities remain valid. Missing operation metadata is inferred as READ only when existing metadata proves the capability is read-only; other legacy mutations are conservatively classified from their existing contract. Newly auto-discoverable registrations should provide a description and explicit operation class.

Register capabilities with `POST /v1/capabilities`. Fields include provider-neutral argument/output schemas, side-effect class, executor operation, preconditions, expected effects, verification capability, authority, idempotency, reversibility, risk, workspace, and metadata.

The frozen CRUD surface is:

- `GET /v1/capabilities`
- `POST /v1/capabilities`
- `GET /v1/capabilities/{capability_id}`
- `PUT /v1/capabilities/{capability_id}`
- `DELETE /v1/capabilities/{capability_id}`

Model-specific prompts do not belong in capability definitions. `READ_ONLY`, `REVERSIBLE`, `SIDE_EFFECT`, and `HIGH_IMPACT` control default verification and authorization behavior. `authoritative_for` distinguishes external facts from model proposals.
