# Public API versioning

Public API v1 is the contract generation. v1.1 adds the Goal resource without replacing the existing Run contract. Runs and Goals describe different lifecycles, not old and new product generations.

`/v1` is an external compatibility contract. Within v1, fields and routes are not removed or renamed and existing enum meanings are not reinterpreted. Compatible additions include optional fields, new endpoints, and new trace events. Clients must tolerate unknown optional properties and event types.

The canonical v1.1 route snapshot is `openapi/public-v1-routes.json`; its metadata is frozen in `openapi/public-v1-route-manifest.json`. The unreleased `/v2` alpha is not a canonical surface.

The investigation read routes and resume are additive v1 extensions. Their existing string fields remain stable; structured aliases are optional additions.
