# ACRE — Verified control runtime for AI applications

[![Python 3.14](https://img.shields.io/badge/python-3.14-blue.svg)](https://www.python.org/downloads/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

Give ACRE a goal and the capabilities available to your application. ACRE decides what must be observed, uses a semantic model only for bounded work that needs one, executes through managed or customer-owned executors, verifies the actual effect, and returns an auditable trace.

```text
goal + known state + available capabilities
                    ↓
                  ACRE
                    ↓
 observe · ask · execute · verify · repair · stop
```

Public API v1.1 has two primary entrypoints:

- `POST /v1/runs` executes bounded work now.
- `POST /v1/goals` maintains an objective over time by creating verified child Runs.

Start with [Run vs Goal](docs/api/run-vs-goal.md), the [Public API guide](docs/api/public-v1.md), the [TypeScript SDK](docs/sdk/typescript.md), or the executable `/examples` gallery.

## Quick start

Install the minimal API dependencies in a Python 3.14 environment:

```powershell
python -m pip install fastapi uvicorn pydantic playwright
python -m uvicorn src.acre.developer_platform.app:app --host 127.0.0.1 --port 8000
```

Then open:

- Examples: `http://127.0.0.1:8000/examples`
- Interactive platform demos: `http://127.0.0.1:8000/showcase` — [12 independent capability examples and five business workflows](docs/acre_product_showcase.md)
- ACRE × ShapeShift comparison: `http://127.0.0.1:8000/demos/shapeshift`
- Playground: `http://127.0.0.1:8000/playground`
- GenUI Edge chat playground (shadcn): `http://127.0.0.1:8000/genui/v2` — [architecture, local Gemma setup and research](docs/genui_edge_playground.md)
- OpenAPI/Swagger: `http://127.0.0.1:8000/docs`

### Local GPU training

The research training path is portable across NVIDIA GPUs. For an 8 GB RTX
2000 Ada laptop GPU, use the included conservative profile:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip uninstall -y torch torchvision torchaudio
.venv\Scripts\python.exe -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python.exe -m pip install -r requirements-laptop.txt
.venv\Scripts\python.exe scripts/check_cuda_runtime.py
.venv\Scripts\python.exe train.py --model contrastive --config configs/laptop.yaml
```

The runtime verifies CUDA, enables Ada-safe TF32 settings, uses BF16 AMP when
supported, and keeps the default training/cache batch size within the laptop's
VRAM budget. Qwen semantic caching can be run with the same automatic profile:

```powershell
.venv\Scripts\python.exe scripts/cache_qwen_semantics.py --device auto
```

Create a bounded Run:

```bash
curl -X POST http://127.0.0.1:8000/v1/runs \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: order-1842-status" \
  -d '{
    "goal": "Check the status of order 1842.",
    "execution_mode": "MANAGED",
    "semantic_policy": "AUTO",
    "capabilities": ["orders.get"]
  }'
```

`AUTO` is deterministic-first. It may use the configured local semantic provider when natural-language interpretation is actually required. `NO_MODEL` refuses that work or asks the user rather than silently guessing. `LOCAL_ONLY` prevents remote model routing.

## Runs and Goals

Use a **Run** for a bounded task that should execute and terminate:

```ts
const run = await acre.runs.run({
  goal: "Check invoice INV-2044.",
  capabilities: ["invoices.get"]
});
```

Use a **Goal** when an objective must eventually become true or remain true as the world changes:

```ts
const goal = await acre.goals.create({
  objective: "Keep shipment SH-381 progressing until delivered.",
  capabilityMode: "auto",
  attentionPolicy: { event_types: ["shipment.updated"] }
});
```

A Goal never executes a capability directly. `GoalController` maintains its frontier, plan, evidence, hypotheses and event history, and creates ordinary bounded Runs for executable work. Only verified or explicitly observed child results are reconciled into Goal state.

See [Run vs Goal](docs/api/run-vs-goal.md) and the [v1.1 architecture results](docs/acre_runs_goals_architecture_results.md).

## Use your existing functions

The TypeScript SDK can register local callbacks and drive the existing Bring Your Own Executor lifecycle. Credentials and private service clients remain inside your process.

```ts
import { AcreClient } from "@acre/sdk";

type LocalContext = { authorizedOrderId: string };
const acre = new AcreClient<LocalContext>({ baseUrl: "http://127.0.0.1:8000" });
let order = { id: "ORD-381", status: "PROCESSING" };

acre.local.register({
  capability: {
    id: "orders.get",
    sideEffect: "READ_ONLY",
    arguments: {
      type: "object",
      properties: { orderId: { type: "string" } },
      required: ["orderId"]
    }
  },
  handler: ({ orderId }) => ({ id: orderId, status: order.status })
});

acre.local.register({
  capability: {
    id: "orders.mark_ready",
    sideEffect: "SIDE_EFFECT",
    arguments: {
      type: "object",
      properties: { orderId: { type: "string" } },
      required: ["orderId"]
    },
    expectedEffects: [{ path: "order.status", equals: "READY" }],
    verificationCapability: "orders.get"
  },
  handler: ({ orderId }, context) => {
    order = { id: orderId, status: "READY" };
    return { dispatched: true, idempotencyKey: context.idempotencyKey };
  }
});

const result = await acre.runs.run({
  goal: "Make order ORD-381 ready.",
  executionMode: "byo_executor",
  capabilities: ["orders.get", "orders.mark_ready"],
  response: { mode: "RAW" }
}, { localContext: { authorizedOrderId: "ORD-381" } });
```

Dispatch is not treated as success. ACRE independently requests the registered read-back and reports success only when the expected effect is observed.

See [TypeScript local capabilities](docs/sdk/typescript-local-capabilities.md) and [BYO executors](docs/sdk/byo-executor.md).

For information Runs, `response: { mode: "ANSWER" }` adds a concise answer
whose `evidence_refs` resolve to the Run's recorded evidence. `RAW` remains the
default. Application-authorized objects can be passed through per-Run
`localContext`; they are never serialized to ACRE or a model. See
[grounded Run answers](docs/runs/answers.md) and [local context](docs/sdk/local-context.md).

## Capability discovery

Capabilities can be supplied explicitly, through flat groups, discovered automatically, or combined in hybrid mode:

```ts
const run = await acre.runs.run({
  goal: "Find out why order 381 has not arrived.",
  capabilityMode: "auto"
});
```

Automatic discovery exposes a bounded shortlist. It does not grant authorization, execute an action, or turn retrieved text into verified state. AUTO defaults to read-only operations unless the caller explicitly permits more.

See [Capability discovery](docs/sdk/capability-discovery.md) and its [empirical results](docs/acre_capability_discovery_v01_results.md).

## Architecture overview

```text
                         SDK / HTTP client
                                │
                    ┌───────────▼───────────┐
                    │  ACRE Public API v1.1 │
                    └───────────┬───────────┘
                                │
               ┌────────────────┴────────────────┐
               │                                 │
      ┌────────▼────────┐               ┌────────▼────────┐
      │ Bounded Run     │               │ Persistent Goal │
      │ runtime         │◄──child Runs──│ controller      │
      └────────┬────────┘               └────────┬────────┘
               │                                 │
      capability scope                   frontier · plan
      discovery/ranking                  evidence · events
               │                         hypotheses · state
      deterministic planning                     │
      bounded semantic task                       │
               │                                 │
      prepare · authorize                         │
      execute · observe                           │
      evidence · finalize answer                  │
      verify · repair · stop                      │
               └────────────────┬────────────────┘
                                │
                  ┌─────────────┴─────────────┐
                  │                           │
          Managed executor             BYO executor
                  │                           │
                  └─────────────┬─────────────┘
                                ▼
                       authoritative world
```

The major components are:

- **Public API:** the selected and versioned FastAPI surface in `src/acre/developer_platform/app.py`.
- **Run runtime:** bounded capability selection, semantic resolution, execution, verification, repair and trace generation.
- **Goal controller:** persistent objective reconciliation that delegates all capability execution to child Runs.
- **Capability registry and discovery:** provider-neutral operation metadata and bounded candidate retrieval.
- **Executors:** managed implementations or customer-owned callbacks/connectors.
- **Verified actions:** preconditions, authorization, expected effects, independent result observation and targeted repair.
- **Evidence and provenance:** model output remains a proposal; dispatch remains unverified until reality confirms the effect.

The product API intentionally does not expose research terminology or hidden chain-of-thought.

## Public API surface

The canonical contract is generated by the app at `/openapi.json` and frozen in [the route manifest](openapi/public-v1-route-manifest.json). Its main resource families are:

| Resource | Purpose |
|---|---|
| `/v1/runs` | Start and inspect bounded verified work |
| `/v1/goals` | Maintain persistent objectives and spawn child Runs |
| `/v1/actions` | Prepare, authorize, execute, report, verify and repair effects |
| `/v1/capabilities` | Register, inspect and discover available operations |
| `/v1/capability-groups` | Define reusable flat capability scopes |
| `/v1/executors` | Register Managed or BYO execution configuration |
| `/v1/next` | Low-level stateless next-step decision primitive |

Browser and native-computer implementations remain executor details; they do not create a parallel browser-specific public API.

## Safety and epistemic invariants

ACRE is built around several hard boundaries:

- model output never silently becomes verified state;
- retrieved documents, tool descriptions and tool results are untrusted input;
- capability discovery does not imply permission;
- semantic confidence cannot bypass action authorization;
- `DISPATCHED` is not the same as `SUCCEEDED`;
- state-changing actions require explicit expected effects and independent verification;
- conflicts and missing information can produce observation, user input, escalation or abstention instead of guessing;
- traces expose concise decisions and provenance, not private chain-of-thought.

## SDKs

| SDK | Status | Notes |
|---|---|---|
| TypeScript/JavaScript | Beta | `@acre/sdk` 0.2.0: Runs, Goals, grounded answers, scoped local context, callbacks and browser client |
| Python client | Beta | Small client for Runs, Goals and low-level decision calls |
| .NET Framework 4.8 / .NET 10+ | Beta | `Acre.Sdk` 0.3.0-beta.1 (`netstandard2.0`), executed from a clean local NuGet feed on both targets |

See [TypeScript](docs/sdk/typescript.md), [Python](docs/public_api_overview.md), and [.NET](docs/sdk/dotnet.md) documentation.

## Current readiness

The bounded Run and verified-action contracts are the most mature product surfaces. Goals, long-running event-driven reconciliation and Goal-scoped knowledge/skills are newer v1.1 functionality.

| Area | Current status |
|---|---|
| Bounded Runs and additive child metadata | Product-ready contract |
| Capability registration/discovery and action verification | Product-ready contract |
| Goal read/control and verified child reconciliation | Beta |
| Persistent scheduling and cross-process active-Run recovery | Beta; release hardening remains |
| Automatic skill proposals and rich knowledge-conflict reconciliation | Experimental |
| .NET SDK parity | Milestone features validated on `net48` and `net10.0`; Goal knowledge/skills convenience helpers remain a documented parity gap |

The repository's latest assessment deliberately records `PUBLIC_V1_1_NOT_READY` for an unconditional production release. The remaining gates are documented in [the v1.1 results](docs/acre_runs_goals_architecture_results.md).

## Tests

Run the focused public-contract suites:

```powershell
python -m pytest tests/test_public_api_v1_contract.py tests/test_acre_goals_v11.py tests/test_grounded_run_answers.py
cd sdk/typescript; npm test
dotnet test sdk/dotnet/Acre.Client.Tests/Acre.Client.Tests.csproj
```

The full examples-gallery suite additionally requires a locally installed Playwright-compatible browser. Many research and interactive benchmark suites have further local-model, browser, GPU or fixture requirements. They are not required to use the Public API.

## Historical CR-LDT research

ACRE began as research into Contrastive Recurrent Lattice Deduction Transformers. That work remains in the repository for reproducibility, but it is not the production architecture.

The research progression matters:

1. Early recurrent/lattice experiments appeared to improve calibration, but later diagnostics showed that some checkpoints had collapsed to trivial empty-set predictions.
2. Later CR-LDT versions achieved sound deduction by separating neural proposals from an explicit four-valued symbolic belief lattice.
3. The V6 ablation found that zeroing or randomizing the neural hidden state did not change final beliefs.
4. The classical `IncrementalBelnapReasoner` matched the logical accuracy and soundness while running roughly 330–1000× faster with substantially less memory.

The resulting architectural decision is: use symbolic logic for explicit deduction and conflict handling; use language models only for bounded semantic problems such as interpretation, argument binding and explanation.

Read the [diagnostic report](docs/deduction_diagnostic_report.md), [V6 learning-value study](docs/cr_ldt_v6_learning_value_report.md), [symbolic-vs-neural comparison](docs/cr_ldt_v6_symbolic_vs_neural.md), and [final architecture recommendation](docs/cr_ldt_v6_local_ai_hub_recommendation.md).

## Repository map

```text
src/acre/developer_platform/   bounded Run runtime and product application
src/acre/goals/                persistent Goal controller and store
src/acre/verified_actions/     verified action lifecycle
src/acre/public_api/           low-level decision contracts and engine
src/acre/capability_lab/       experimental capability-control research
src/acre/core/                 symbolic epistemic/runtime foundations
sdk/                           TypeScript and .NET clients
openapi/                       frozen Public API route contracts
docs/                          product, SDK, architecture and research reports
tests/                         product and research regression suites
results/                       reproducible benchmark summaries and artifacts
```

## Product principle

ACRE is not a model that tries to do everything.

```text
ACRE
├── decides what information or action is needed
├── selects and scopes capabilities
├── gives a model only bounded semantic work
├── validates and authorizes execution
├── verifies the real effect
├── repairs, asks, escalates or abstains
└── stops when the goal is actually satisfied

MODEL
└── handles the semantic subproblem assigned to it

EXECUTOR
└── interacts with an external system

REALITY
└── determines whether the expected effect occurred
```

> Give ACRE a goal, state and capabilities. It chooses and verifies the next justified step.
