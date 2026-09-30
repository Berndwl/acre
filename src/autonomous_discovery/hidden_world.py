"""
HiddenWorld: Private Structural Causal Model Environment for CR-LDT V9.

Enforces strict physical separation between the private world and the DiscoveryAgent:
- The private ground-truth SCM, true edges, latent variables, and noise mechanisms
  are encapsulated and inaccessible to the agent.
- Public interaction occurs exclusively via: observe(), repeat_observation(), query_relation(), intervene().
- Explicit audit tokens prevent oracle leakage.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional, Set
from dataclasses import dataclass, field

from src.models.incremental_belnap_reasoner import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)

EVALUATION_AUDIT_TOKEN = "AUDIT_TOKEN_V9_EVALUATION_ONLY_SECRET_xyz123"


class OracleLeakageError(Exception):
    """Raised if an agent attempts unauthorized direct access to ground-truth world state."""
    pass


@dataclass
class SCMNode:
    name: str
    parents: List[Tuple[str, bool]] = field(default_factory=list) # [(parent, polarity)]
    conditional_parents: List[Tuple[List[str], bool]] = field(default_factory=list) # [([p1, p2], polarity)]
    is_latent: bool = False
    base_prior: float = 0.35


class HiddenWorld:
    """
    A private synthetic world governed by a Structural Causal Model (SCM).
    Agents must actively discover its structure via limited-budget observations and interventions.
    """

    def __init__(
        self,
        name: str,
        domain: str,
        nodes: Dict[str, SCMNode],
        observation_noise: float = 0.0,
        seed: int = 42,
    ):
        self._name = name
        self._domain = domain
        self.__nodes = nodes
        self.__noise = observation_noise
        self.__rng = random.Random(seed)
        self.__interventions: Dict[str, int] = {}
        self.__budget_spent: int = 0
        self.__history: List[Dict[str, Any]] = []

        # Generate initial factual state
        self.__current_state: Dict[str, int] = {}
        self._recompute_state()

    def _recompute_state(self):
        """Propagates causal equations to determine current factual state."""
        # Topo sort or iterative propagation
        state: Dict[str, int] = {}
        
        # 1. Base exogenous priors and interventions
        for name, node in self.__nodes.items():
            if name in self.__interventions:
                state[name] = self.__interventions[name]
            elif not node.parents and not node.conditional_parents:
                state[name] = 1 if self.__rng.random() < node.base_prior else 0

        # 2. Propagate forward
        changed = True
        iterations = 0
        while changed and iterations < 16:
            iterations += 1
            changed = False
            for name, node in self.__nodes.items():
                if name in self.__interventions:
                    continue
                prev_val = state.get(name, 0)
                
                # Check direct parents
                new_val = prev_val
                for p_name, pol in node.parents:
                    p_val = state.get(p_name, 0)
                    if p_val == 1:
                        new_val = 1 if pol else 0
                        break
                
                # Check conditional parents (conjunctions: all parents must be 1)
                for cond_parents, pol in node.conditional_parents:
                    if all(state.get(cp, 0) == 1 for cp in cond_parents):
                        new_val = 1 if pol else 0
                        break

                if new_val != prev_val:
                    state[name] = new_val
                    changed = True

        self.__current_state = state

    # =========================================================================
    # PUBLIC AGENT INTERACTION API (Consumes Budget)
    # =========================================================================

    def get_visible_variables(self) -> List[str]:
        """Returns list of observable variables (strictly excludes latent confounders)."""
        return sorted([name for name, node in self.__nodes.items() if not node.is_latent])

    def get_initial_observations(self, sparse_ratio: float = 0.05) -> Dict[str, int]:
        """Returns sparse initial state for a fraction of visible variables."""
        visible = self.get_visible_variables()
        k = max(1, int(len(visible) * sparse_ratio))
        sampled = self.__rng.sample(visible, k)
        return {var: self.observe(var, record_cost=False) for var in sampled}

    def observe(self, variable: str, record_cost: bool = True) -> int:
        """
        Observes current state of a variable.
        Applies observation noise if configured.
        Action Cost: 1
        """
        if variable not in self.__nodes or self.__nodes[variable].is_latent:
            raise ValueError(f"Variable '{variable}' is not an observable entity.")

        if record_cost:
            self.__budget_spent += 1

        val = self.__current_state.get(variable, 0)
        # Apply noise flip
        if self.__noise > 0.0 and self.__rng.random() < self.__noise:
            val = 1 - val

        self.__history.append({"action": "observe", "variable": variable, "result": val, "cost": 1 if record_cost else 0})
        return val

    def repeat_observation(self, variable: str, count: int = 3) -> List[int]:
        """
        Takes multiple repeated noisy observations.
        Action Cost: count * 1
        """
        readings = [self.observe(variable, record_cost=True) for _ in range(count)]
        return readings

    def query_relation(self, var_a: str, var_b: str) -> Dict[str, Any]:
        """
        Queries statistical co-occurrence evidence between two variables.
        Does NOT return private ground-truth edges!
        Action Cost: 2
        """
        self.__budget_spent += 2
        # Run temporary sample draws to produce empirical joint frequency
        joint_count = 0
        n_draws = 100
        for _ in range(n_draws):
            # Sample independent world configuration
            sample_state: Dict[str, int] = {}
            for name, node in self.__nodes.items():
                if not node.parents and not node.conditional_parents:
                    sample_state[name] = 1 if self.__rng.random() < node.base_prior else 0
            # forward propagate
            for _ in range(8):
                for name, node in self.__nodes.items():
                    for p_name, pol in node.parents:
                        if sample_state.get(p_name, 0) == 1:
                            sample_state[name] = 1 if pol else 0
                    for cond_p, pol in node.conditional_parents:
                        if all(sample_state.get(cp, 0) == 1 for cp in cond_p):
                            sample_state[name] = 1 if pol else 0

            if sample_state.get(var_a, 0) == 1 and sample_state.get(var_b, 0) == 1:
                joint_count += 1

        p_joint = joint_count / n_draws
        res = {
            "var_a": var_a,
            "var_b": var_b,
            "joint_probability": round(p_joint, 3),
            "correlation_strength": round(p_joint * 2.0 - 0.5, 3),
            "sample_draws": n_draws,
        }
        self.__history.append({"action": "query_relation", "var_a": var_a, "var_b": var_b, "result": res, "cost": 2})
        return res

    def intervene(self, variable: str, value: int) -> Dict[str, int]:
        """
        Executes an intervention do(variable = value).
        Severes incoming structural causal edges to 'variable' and recomputes world state.
        Action Cost: 5
        """
        if variable not in self.__nodes or self.__nodes[variable].is_latent:
            raise ValueError(f"Cannot intervene on latent or non-existent variable '{variable}'.")

        self.__budget_spent += 5
        self.__interventions[variable] = 1 if value else 0
        self._recompute_state()

        # Return visible state after intervention
        visible_state = {k: v for k, v in self.__current_state.items() if not self.__nodes[k].is_latent}
        self.__history.append({"action": "intervene", "variable": variable, "value": value, "cost": 5})
        return visible_state

    def reset_interventions(self):
        """Removes active interventions and returns world to observational baseline."""
        self.__interventions.clear()
        self._recompute_state()

    def get_budget_spent(self) -> int:
        return self.__budget_spent

    # =========================================================================
    # STRICT EVALUATION-ONLY INTERFACE (Protected by Audit Token)
    # =========================================================================

    def get_ground_truth_for_evaluation_only(self, token: str) -> Dict[str, Any]:
        """
        Provides ground truth strictly for offline scoring harnesses.
        Agents cannot call this without raising OracleLeakageError.
        """
        if token != EVALUATION_AUDIT_TOKEN:
            raise OracleLeakageError("Security violation: DiscoveryAgent attempted to access private ground truth!")

        true_edges = []
        for name, node in self.__nodes.items():
            for p, pol in node.parents:
                true_edges.append((p, name, pol))

        true_conditionals = []
        for name, node in self.__nodes.items():
            for cond_p, pol in node.conditional_parents:
                true_conditionals.append((cond_p, name, pol))

        return {
            "name": self._name,
            "domain": self._domain,
            "all_variables": list(self.__nodes.keys()),
            "visible_variables": self.get_visible_variables(),
            "latent_variables": [name for name, node in self.__nodes.items() if node.is_latent],
            "true_edges": true_edges,
            "true_conditionals": true_conditionals,
            "factual_state": dict(self.__current_state),
        }
