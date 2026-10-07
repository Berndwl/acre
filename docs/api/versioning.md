# Public API versioning

Public API v1 is contract-frozen after the browser perception/navigation hardening milestone. Compatible implementation improvements, executors, capabilities, SDK additions, performance, security, and documentation may continue without adding primitives. Breaking contract changes require v2.

`/v1` is an external compatibility contract. Within v1, fields and routes are not removed or renamed and existing enum meanings are not reinterpreted. Compatible additions include optional fields, new endpoints, and new trace events. Clients must tolerate unknown optional properties and event types.

Breaking changes require `/v2`. The canonical route snapshot is `openapi/public-v1-routes.json`.

The investigation read routes and resume are additive v1 extensions. Their existing string fields remain stable; structured aliases are optional additions.
