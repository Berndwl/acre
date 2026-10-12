# Local capabilities

Local capabilities let ACRE plan and audit an operation while the application
executes it inside its own process. Registration publishes only metadata and
schemas. The callback, credentials, open connections, and local context stay in
the application.

The lifecycle is:

1. register a capability and callback;
2. start a `BYO_EXECUTOR` Run;
3. ACRE prepares a bounded action;
4. the SDK validates and invokes the matching local callback;
5. the SDK reports the observed result;
6. ACRE records evidence, verifies effects where applicable, and finalizes the
   original request.

For writes, callback success means dispatched or executed, not verified.
Register an independent verification capability and expected effects. For
read-only question answering, request `response.mode = ANSWER` to receive an
evidence-referenced presentation.

See [scoped local execution context](local-context.md),
[TypeScript local capabilities](typescript-local-capabilities.md), and the
[.NET SDK](dotnet.md).

