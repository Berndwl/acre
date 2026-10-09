# Historical migration draft (superseded)

> Do not follow this guide for new integrations. Use
> `docs/api/migrating-v2-to-goals.md`.

There is no automatic migration and no silent SDK version switch.

- Keep production v1 calls on `client.runs`, `/v1/runs`, and the frozen v1 contract.
- Opt into v2 with `client.v2.runs` and `/v2/runs`.
- Register local capabilities once with `acre.local.register`; both versions use the same capability metadata registry, while each run protocol reports results to its own versioned endpoint.
- Re-express adaptive goals as explicit requirements and dependencies. Do not import v1 trace text as verified state.
- Treat v1 records as v1 records. A future importer may consume trusted v1 evidence as historical evidence, but none is enabled in this alpha.

The v1 runtime, decision routes, selector, and SDK behavior were not rewritten for v2.
