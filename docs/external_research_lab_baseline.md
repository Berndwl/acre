# External Research Lab Baseline

Baseline captured 2026-10-05 before external-research integration.

## Frozen ACRE core

Core files currently present:

`src/acre/core/explain.py`, `goal_relevance.py`, `identity.py`, `reasoner.py`, `session.py`, `statuses.py`, `types.py`, `voi.py`.

Current SHA-256 hashes:

```text
explain.py        2DCEEB00ABA35F7444955FF6BFF3DCDDC814BFE8577DB9E227FD3D55F2E21D41
goal_relevance.py 3948C848755555AD0984B225C5C036AD7E51A30E2BD73B8750CD4D82C0BC42F5
identity.py       2EE42DC3D6375D7C090C3BD2BFF87979FCD62A05C4069E403DF8B9795B2D24A9
reasoner.py       20C8B8A9FC40E375CEE23116C28C3EEEC0D382EEF67AC0DD1398F4779C73C523
session.py        EAF811BB0E5846E53082675598A3B695A632C7BE32E1D0324D6D7140C00E2F3D
statuses.py       8040308FED490BA157711B330AE8A149DCDC7F62B06CE0C6527A9BC9B39D4AA7
types.py          F48162DB593DE459244662CF5B04851B05CB424C001257876DDC62A74BAA2771
voi.py            95C63995788DD65EC4CCF1AE13E2432121336A81821A8AFCEC9682F7B6C045CD
```

The workspace contains 38 `test_*.py` files at capture time. This baseline records the current working tree rather than claiming all suites passed in one runtime.

## Existing research surfaces

Existing surfaces include ACRE core/API, benchmark lab, Mineflayer/live research, real-world investigation, Use-Case Lab and Systems Lab. The External Research Lab is mounted separately at `/external-research`.

## Known providers and adapters

Existing providers: `accounting.py`, `deterministic_provider.py`, `interface.py` and `qwen_provider.py`. New external adapters are metadata-first and provider-neutral. No official LongMemEval, OSWorld, Synthetic Hospital, HealthAgentBench or SWE-bench checkout/data was present locally at baseline.

## Freeze rule

`src/acre/core/` is not modified by this phase. A reproduced external failure must be documented before any core change is considered.
