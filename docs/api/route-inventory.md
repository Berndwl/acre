# Route inventory and classification

The canonical app mounts 29 `PUBLIC_V1` operations recorded in `openapi/public-v1-routes.json`. The 29th is the backwards-compatible investigation resume addition.

| Classification | Routes |
|---|---|
| PUBLIC_V1 | `/health`; `/v1/runs...`; `/v1/actions...`; `/v1/capabilities...`; `/v1/executors...`; `POST /v1/next` |
| INTERNAL | `/playground`; `/openapi.json`; `/docs`; `/docs/oauth2-redirect`; `/redoc`; hidden rollback/platform helper functions are not mounted by the canonical app |
| RESEARCH | Feature-gated child app: `/research/v4/compile`, `/research/v4/reason`, `/research/v4/solve`, `/research/v5/world`, `/research/benchmarks` and its own docs/OpenAPI |
| BENCHMARK | Repository benchmark routers and dashboards; not mounted in the canonical app |
| DEPRECATED | None in frozen Public v1 |
| REMOVE / absent | Legacy top-level `/compile`, `/reason`, `/solve`, `/world*`, lab, model-profile, platform aliases, and benchmark paths |

The prior standalone developer app documented 50 operations. Public v1 documents 29. The historical monolithic playground remains research code and is not the production entrypoint.
