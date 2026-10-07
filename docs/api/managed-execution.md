# Managed execution

Managed runs resolve a registered capability to an executor and operation. v0.1 includes working `LOCAL_FUNCTION`, `HTTP`, and `CONTROLLED_BROWSER` adapters. `OPENAPI`, `FILESYSTEM`, `MCP`, and `CUSTOM` remain extension types rather than production adapters.

For a state-changing action the sequence is prepare, invoke executor, record `EXECUTED_UNVERIFIED`, invoke the verification capability, compare postconditions, and either stop or repair failed effects. The trace names the executor used. Credentials are represented only through `credential_ref`; configuration responses and traces redact secret-like keys.
