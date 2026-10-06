# ACRE-RW: Limitations & Research Boundary Conditions

## 1. Scope & Boundary Conditions

ACRE-RW v0.1 establishes rigorous epistemic safeguards for software investigation, but several boundary conditions apply:

1. **No Production Mutation**: Automatic execution is restricted to `READ_ONLY`, `SANDBOX_MUTATION`, and safe `REVERSIBLE_MUTATION`. Destructive production migrations, schema drops, and irreversible deletions are barred.
2. **Language Coverage**: AST parsing is fully specialized for Python with regex/structural fallbacks for other languages. Deep type inference in dynamically typed or heavily meta-programmed codebases remains approximate.
3. **No Reinforcement Learning in v0.1**: VOI planning relies on analytical information gain rather than learned policy value networks, keeping epistemic credit assignment transparent.
4. **Flaky & Non-Deterministic Tests**: Transient network timeouts and concurrency races require repeated interventional runs to separate statistical noise from deterministic faults.
