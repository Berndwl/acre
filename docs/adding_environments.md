# Developer Guide: Adding a Fourth Environment to ACRE Core

## How to Connect Custom Environments to the Universal Active Epistemic Discovery Engine

**Target Audience:** Researchers, Systems Engineers, and Game Developers  
**Prerequisites:** Familiarity with `src/acre/core/` primitives  

---

## 1. Overview & Architectural Contract

Adding a new environment to ACRE does **not** require modifying the core epistemic loop, the Belnap reasoner, or the VOI planner. You only need to implement a single Python adapter class inheriting from `AcreEnvironment` (`src/acre/environments/base.py`).

Your adapter serves as the translation layer between:
1. Your domain's raw domain objects, sensors, and actions.
2. ACRE's universal primitives: `Observation`, `Hypothesis`, `Belief`, and `Action`.

---

## 2. The `AcreEnvironment` Base Class

```python
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Tuple
from src.acre.core.types import Observation, Action

class AcreEnvironment(ABC):
    def __init__(self, name: str, domain: str):
        self.name = name
        self.domain = domain
        self.seed: Optional[int] = None

    @abstractmethod
    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        """Resets the environment with the specified seed."""
        pass

    @abstractmethod
    def initial_observations(self) -> List[Observation]:
        """Yields initial sensor readings or public state."""
        pass

    @abstractmethod
    def available_actions(self) -> List[Action]:
        """Enumerates permissible experimental actions and their costs."""
        pass

    @abstractmethod
    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        """Executes an action in the environment and returns new observations."""
        pass

    @abstractmethod
    def public_state(self) -> Dict[str, Any]:
        """Returns public state visible to the agent."""
        pass

    @abstractmethod
    def evaluation_state(self) -> Dict[str, Any]:
        """
        Returns ground truth for scoring/evaluation only.
        MANDATORY: Never call this during agent discovery.
        """
        pass
```

---

## 3. Concrete Walkthrough: Implementing a Smart Home Diagnostic Adapter

Here is a complete, minimal implementation of a custom **Smart Home Diagnostics** environment:

```python
from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType

class SmartHomeAdapter(AcreEnvironment):
    """
    Simulated Smart Home diagnostic environment:
    Variables: motion_sensor, porch_light, thermostat, hvac_relay, front_door
    Hidden Rule: motion_sensor AND porch_light -> camera_recording
    """

    def __init__(self, seed: int = 42):
        super().__init__(name="SmartHome_Diagnostics", domain="IoT_Automation")
        self.seed = seed
        self.devices = ["motion_sensor", "porch_light", "thermostat", "hvac_relay", "front_door"]
        self.state = {d: 0 for d in self.devices}

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        self.state = {d: 0 for d in self.devices}
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        return [
            Observation(
                id=f"obs_init_{d}",
                variable=d,
                value=self.state[d],
                source="home_hub",
                cost=1,
            )
            for d in self.devices
        ]

    def available_actions(self) -> List[Action]:
        actions = []
        for d in self.devices:
            actions.append(Action(
                id=f"act_toggle_{d}",
                action_type="toggle_device",
                target=d,
                cost=1,
                rationale=f"Toggle physical power on {d}",
            ))
        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        dev = action.target
        self.state[dev] = 1 - self.state.get(dev, 0)

        # Evaluate hidden automation rule
        camera_triggered = (self.state["motion_sensor"] == 1 and self.state["porch_light"] == 1)

        obs = [
            Observation(
                id=f"obs_{dev}_{self.state[dev]}",
                variable=dev,
                value=self.state[dev],
                cost=action.cost,
            ),
            Observation(
                id=f"obs_cam_{int(camera_triggered)}",
                variable="camera_recording",
                value=1 if camera_triggered else 0,
                cost=action.cost,
            )
        ]
        return obs, {"triggered_automations": camera_triggered}

    def public_state(self) -> Dict[str, Any]:
        return {
            "variables": self.devices + ["camera_recording"],
            "device_states": dict(self.state),
        }

    def evaluation_state(self) -> Dict[str, Any]:
        return {
            "hidden_automation": "motion_sensor AND porch_light -> camera_recording",
            "ground_truth_state": dict(self.state),
        }
```

---

## 4. Hooking the Adapter into ACRE Lab

Once your adapter is written:
1. In `src/acre/api/routes.py`, add a route handler:
   ```python
   @router.post("/environments/smart-home")
   def create_smart_home_session():
       adapter = SmartHomeAdapter()
       session = AcreSession(session_id="sh_01", environment=adapter, budget_limit=15)
       ACTIVE_SESSIONS["sh_01"] = session
       return session.get_state()
   ```
2. The generic ACRE session will immediately:
   - Ingest `initial_observations()`.
   - Update 4-valued Belnap beliefs.
   - Generate candidate hypotheses.
   - Calculate expected VOI across all `available_actions()`.
   - Generate Section 49 structured explanations.

---

## 5. Mandatory Guardrails & Best Practices

1. **Active Variables Cap ($N \le 25$):** Keep the active reasoning context under 25 variables. If your domain has 1,000 devices, use a spatial or contextual filter to pass only the 25 most relevant devices into the adapter.
2. **Strict Encapsulation:** Never expose hidden logic or evaluation ground truth in `public_state()` or `initial_observations()`.
3. **Action Costs:** Assign realistic integer costs ($1$ for passive reads, $2–5$ for disruptive operations) to ensure the VOI planner exercises cost discipline.
