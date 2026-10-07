# TypeScript capability discovery

Register functions once, then choose how broadly ACRE may find them.

```ts
acre.local.register({
  capability: {
    id: "carrier.get_tracking",
    description: "Retrieve carrier tracking events for a shipment.",
    domain: "logistics",
    entities: ["shipment", "order"],
    operationClass: "READ",
    semanticRoles: ["OBSERVE"]
  },
  groups: ["logistics.shipping"],
  handler: async ({ shipmentId }) => carrier.getTracking(shipmentId)
});

const run = await acre.runs.run({
  goal: "Find out why shipment SH-381 has not arrived.",
  executionMode: "BYO_EXECUTOR",
  capabilityMode: "auto"
});
```

`acre.local.sync()` sends metadata, never callback source. Referenced groups must already exist. Once AUTO selects the capability, the existing BYO callback, result reporting and independent verification loop is used.

Reranking requires no SDK call or callback change. It is an internal discovery experiment and is off by default. Existing `EXPLICIT`, `GROUPS`, `AUTO`, and `HYBRID` requests remain source-compatible. When the server evaluates reranking, the normal run trace reports whether it was used, skipped, or fell back to hybrid retrieval.

```ts
await acre.capabilityGroups.create({
  id: "logistics.shipping",
  name: "Shipping",
  capabilityIds: ["carrier.get_tracking"]
});

const candidates = await acre.capabilities.discover({
  query: "Where is this parcel?",
  groups: ["logistics.shipping"],
  allowedOperations: ["READ"],
  topK: 8
});
```
