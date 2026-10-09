# Runs or Goals?

ACRE has two execution entrypoints.

Use a **Run** when you need a bounded task executed now. A Run discovers or
uses capabilities, executes within a fixed budget, verifies effects, and then
terminates.

```ts
const result = await acre.runs.run({
  goal: "Check invoice INV-2044.",
  capabilities: ["invoices.get"]
});
```

Use a **Goal** when an objective must eventually become true or remain true as
the world changes. A Goal persists its frontier, plan, hypotheses, evidence,
knowledge references and event history. It makes progress by creating ordinary
bounded Runs.

```ts
const goal = await acre.goals.create({
  objective: "Keep shipment SH-381 progressing until delivered.",
  capabilityMode: "auto",
  attentionPolicy: { event_types: ["shipment.updated"] }
});

for await (const event of goal.events()) console.log(event);
```

| Execute now (Run) | Maintain over time (Goal) |
|---|---|
| Check whether the back door is locked | Keep the house secure while nobody is home |
| Investigate a shipment delay | Keep the shipment moving until delivery is verified |
| Check invoice INV-2044 | Keep open invoices moving through approval |

A standalone Run never creates a Goal. A Goal child is still a normal Run and
is available at `/v1/runs/{run_id}` with additive `parent_goal_id`,
`goal_revision`, `origin`, `trigger_event_id` and `target_requirement_ids`.

Run frontier and Goal frontier are different: the former is bounded
investigation state; the latter persists requirements across child Runs.
