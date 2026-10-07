# Executor registration

Register an executor with `POST /v1/executors`. List, read, replace, and delete it with `GET /v1/executors`, `GET /v1/executors/{executor_id}`, `PUT /v1/executors/{executor_id}`, and `DELETE /v1/executors/{executor_id}`.

Working local adapters are `LOCAL_FUNCTION`, `HTTP`, and the controlled browser adapter used by the managed benchmark. Custom registered handlers use the same registry. Raw secrets must not appear in configuration. Supply only `credential_ref`; API responses expose `credential_configured: true` rather than its value. OpenAPI, MCP, and filesystem executor adapters are not claimed as implemented in this release.

Managed execution records `executor_id` in every execution trace. BYO execution records `BYO_CLIENT` and never invokes a server executor for the customer's action.
