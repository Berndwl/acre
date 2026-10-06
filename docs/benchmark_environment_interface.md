# Generic Benchmark Environment Contract & Adapter Specification

## 1. Domain-Neutral Abstraction Architecture

The ACRE Generic Environment Framework decouples epistemic planning, belief updating, and skill consolidation from any concrete runtime domain (such as Minecraft, operating systems, REST APIs, or puzzle simulators).

```
                      ┌────────────────────────────────────────┐
                      │          FROZEN ACRE CORE              │
                      │  Belnap Beliefs | Hypotheses | VOI     │
                      │  Skill Contracts v2 | Adaptive Router  │
                      └────────────────────────────────────────┘
                                    ▲            │
     GenericObservationEnvelope[]   │            │  GenericActionEnvelope
                                    │            ▼
                      ┌────────────────────────────────────────┐
                      │          OBSERVATION & ACTION          │
                      │                ADAPTERS                │
                      │    ObservationAdapter | ActionAdapter  │
                      └────────────────────────────────────────┘
                                    ▲            │
                       raw_state    │            │  execute(raw_action)
                                    │            ▼
                      ┌────────────────────────────────────────┐
                      │          BenchmarkEnvironment          │
                      │  (Unknown Machine, API Discovery,      │
                      │   Incident Lab, Mineflayer, etc.)      │
                      └────────────────────────────────────────┘
```

---

## 2. Core Python Abstract Base Class

The base interface is defined in [`src/acre/benchmarks/core/environment.py`](file:///c:/Users/Gebruiker/Documents/playground/src/acre/benchmarks/core/environment.py):

```python
class BenchmarkEnvironment(abc.ABC):
    def __init__(self, metadata: EnvironmentMetadata):
        self.metadata = metadata
        self.seed: Optional[int] = None
        self.mode: EvaluationMode = EvaluationMode.SEMANTIC
        self.step_count: int = 0
        self.is_done: bool = False
        self._ground_truth_revealed: bool = False

    @abc.abstractmethod
    def reset(
        self,
        seed: Optional[int] = None,
        mode: EvaluationMode = EvaluationMode.SEMANTIC,
        options: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Resets the environment for a new episode."""
        pass

    @abc.abstractmethod
    def observe(self) -> Any:
        """Returns the public, partially observed state visible to agents."""
        pass

    @abc.abstractmethod
    def available_actions(self) -> List[Any]:
        """Returns currently executable actions."""
        pass

    @abc.abstractmethod
    def execute(self, action: Any) -> Tuple[Any, float, bool, Dict[str, Any]]:
        """Executes an action, returning (obs, reward_or_cost, is_terminal, info)."""
        pass

    @abc.abstractmethod
    def is_terminal(self) -> bool:
        """Returns True if episode has reached a terminal condition."""
        pass

    @abc.abstractmethod
    def score(self) -> float:
        """Returns a normalized scientific score in [0.0, 1.0]."""
        pass

    @abc.abstractmethod
    def _get_private_ground_truth(self) -> Dict[str, Any]:
        """Privileged ground truth variables."""
        pass

    def reveal_ground_truth(self) -> Dict[str, Any]:
        """Developer-only quarantined inspection."""
        self._ground_truth_revealed = True
        return self._get_private_ground_truth()
```

---

## 3. Observation & Action Envelopes

To prevent leaky abstractions across different environments, observations and actions are wrapped in standardized dataclasses:

### `GenericObservationEnvelope`
- `observation_type`: Semantic tag (e.g. `SERVICE_HEALTH`, `STATE_TRANSITION`, `BLOCK_SURFACE`).
- `subject`: Entity name or coordinate identifier.
- `value`: Discrete value, numeric reading, or token state.
- `details`: Rich payload dictionary.
- `reliability`: Epistemic reliability tag (`HIGH`, `MEDIUM`, `UNRELIABLE`).

### `GenericActionEnvelope`
- `action_type`: High-level verb (e.g. `QUERY_LOGS`, `PRESS_BUTTON`, `MINE_BLOCK`).
- `target`: Subject identifier.
- `parameters`: Key-value arguments.
- `estimated_cost`: Nominal step / latency cost.
- `reasoning`: Provenance rationale from the agent's VOI evaluator.

---

## 4. Evaluation Modes

Environments must declare which evaluation modes they support via `EnvironmentMetadata`:

1. **`SEMANTIC`**:
   Natural domain names (e.g. `power_switch`, `cart_service`, `/login`). Tests semantic prior exploitation and LLM world knowledge.
2. **`ANONYMOUS`**:
   Abstract synthetic identifiers (e.g. `entity_01`, `op_04`, `node_gamma`). Prevents surface semantic memorization; isolates pure epistemic reasoning.
3. **`REMAPPED`**:
   Structural isomorphic permutation (e.g. swapping node labels or inverting topological indices). Evaluates structural abstraction and skill contract transfer.

---

## 5. Quarantined Ground Truth Isolation

A foundational scientific rule of the Benchmark Lab:

> **Ground truth is strictly isolated and NEVER injected into agent context, prompt memory, or evaluation observation spaces.**

- `BenchmarkEnvironment.observe()` returns strictly public, partially observed state.
- `BenchmarkEnvironment.reveal_ground_truth()` is a developer-only method quarantined behind explicit confirmation. When invoked, it sets `episode.ground_truth_revealed = True` for auditability, but never touches agent state.
