# SDK parity

| Public feature | TypeScript `@acre/sdk` 0.2.0 | .NET `Acre.Sdk` 0.3.0-beta.1 |
|---|---|---|
| Client creation | SUPPORTED | SUPPORTED |
| Runs | SUPPORTED | SUPPORTED |
| Goals | SUPPORTED | SUPPORTED |
| Capability modes | SUPPORTED | SUPPORTED |
| Capabilities | SUPPORTED | SUPPORTED |
| Capability groups | SUPPORTED | SUPPORTED |
| Local register | SUPPORTED | SUPPORTED |
| Local execution context | SUPPORTED, generic | SUPPORTED, typed object bag |
| BYO execution | SUPPORTED | SUPPORTED |
| Run Answer mode | SUPPORTED | SUPPORTED |
| Raw mode | SUPPORTED | SUPPORTED |
| SSE | SUPPORTED | SUPPORTED |
| Input | SUPPORTED | SUPPORTED |
| Authorization | SUPPORTED | SUPPORTED through Actions |
| Events | SUPPORTED | SUPPORTED for Run SSE; Goal event publishing only |
| Goal knowledge/skills views | SUPPORTED | NOT_SUPPORTED as typed helpers; raw API remains callable |
| Browser entry point | SUPPORTED | NOT APPLICABLE |
| .NET Framework 4.8 | NOT APPLICABLE | SUPPORTED (`netstandard2.0`) |
| .NET 10 | NOT APPLICABLE | SUPPORTED |

The milestone features—local registration, per-Run context, BYO execution and
Run Answer mode—have parity. The table does not hide the pre-existing .NET gap
for Goal knowledge/skills convenience helpers.

Both SDKs keep local context outside the HTTP/model boundary. The TypeScript
package is precompiled to JavaScript with declarations before packing. The
.NET package was validated through a clean local-feed consumer rather than only
through a project reference.
