# Local capability examples

The executable example is `examples/typescript-local-capabilities/index.ts`. It registers `orders.get` and `orders.mark_shipped`, runs through the real Public API, performs a write once, and lets a separate read handler verify the resulting state.

This pattern is intended for SaaS vendors, internal enterprise platforms, e-commerce, customer support, finance, IT operations and vertical software vendors that already have trusted business functions. SAP, ERP, CRM, filesystem or ticketing credentials remain inside the customer backend; only declared arguments and sanitized structured results cross the ACRE boundary.

This is not ordinary function calling. Function calling usually lets a model select a function and continue after its response. ACRE first decides whether the capability is justified, dispatches through the customer-owned handler, treats the response as unverified execution, observes the real state independently, and then verifies, repairs, stops or asks for input.

The `/examples/byo-order-fulfillment` modal is a live browser tutorial. Its execution uses `acre.local.register` plus `acre.runs.run`; the API tab retains the underlying HTTP contract for developers who prefer low-level BYO.
