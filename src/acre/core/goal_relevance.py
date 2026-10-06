"""
ACRE Core: Goal-Directed Causal Composition & Relevance Engine (ACRE-GDC).

Distinguishes epistemic value ("What should I learn?") from instrumental value
("What should I do to reach the goal?") by constructing a lightweight causal
relevance graph over current ACRE beliefs, computing the goal frontier via
backward relevance propagation, detecting surplus hoarding, and governing action selection.

Strict Architectural Principles:
- Domain-agnostic: operates on generic GoalSpecs, states, and causal transitions.
- Zero evaluator ground-truth leakage: relies solely on agent-visible beliefs.
- Preserves epistemic lattice, VOI, Skill Contracts v2, and tri-route FAST/MEDIUM/SLOW.
"""

from __future__ import annotations
import math
from typing import Dict, List, Any, Optional, Set, Tuple, Callable
from dataclasses import dataclass, field

from src.acre.core.types import ActionCandidate
from src.acre.core.identity import CanonicalIdentityService


@dataclass
class GoalSpec:
    """Generic goal specification independent of domain semantics."""
    target_predicate: str = "item_acquired"
    target_entity: str = ""
    target_quantity: int = 1
    completion_test: Optional[Callable[[Dict[str, Any]], bool]] = None
    identity_service: Optional[CanonicalIdentityService] = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.identity_service:
            self.target_entity = self.identity_service.canonicalize_entity(self.target_entity)

    def is_satisfied(self, observation: Dict[str, Any]) -> bool:
        if self.identity_service:
            observation = self.identity_service.canonicalize_observation(observation)
        if self.completion_test:
            return self.completion_test(observation)
        inv = observation.get("inventory", {})
        return inv.get(self.target_entity, 0) >= self.target_quantity


@dataclass
class CausalOperation:
    """Represents a causal transition candidate in agent memory."""
    candidate_id: str
    action_type: str
    target: str
    operation_id: str
    inputs: Dict[str, int] = field(default_factory=dict)
    preconditions: Dict[str, Any] = field(default_factory=dict)
    expected_effects: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, int] = field(default_factory=dict)
    confidence: float = 0.5
    belief_state: str = "UNKNOWN" # TRUE, UNKNOWN, CONTRADICTION, FALSE


@dataclass
class PlanNode:
    """Minimal quantity-aware node in the agent-known causal plan skeleton."""
    candidate_id: str
    operation_id: str
    required_inputs: Dict[str, int] = field(default_factory=dict)
    produces: Dict[str, int] = field(default_factory=dict)
    dependencies: Set[str] = field(default_factory=set)
    required_runs: int = 1
    executed_runs: int = 0
    status: str = "UNKNOWN"
    blocked_by: Set[str] = field(default_factory=set)


class GoalRelevanceEngine:
    """
    Constructs an internal goal-relevance graph via backward propagation,
    identifies the goal frontier, evaluates surplus states, and computes
    instrumental goal relevance for ActionCandidates.
    """

    def __init__(self, surplus_decay_rate: float = 0.5):
        self.surplus_decay_rate = surplus_decay_rate
        self.consecutive_surplus_repeats: Dict[str, int] = {}
        self.last_frontier_distance: Optional[int] = None
        self.identity_service: Optional[CanonicalIdentityService] = None

    def set_identity_service(self, identity_service: Optional[CanonicalIdentityService]) -> None:
        """Set the adapter-provided identity boundary used by GDC."""
        self.identity_service = identity_service

    def build_causal_operations(
        self,
        candidates: List[ActionCandidate],
        hypotheses: Dict[str, Dict[str, Any]],
        skill_store: Dict[str, Dict[str, Any]],
        alias_map: Optional[Dict[str, str]] = None,
    ) -> List[CausalOperation]:
        """Convert ActionCandidates and persistent memory into unified causal operations."""
        identity = self.identity_service
        ops = []
        for cand in candidates:
            if identity:
                cand = identity.canonicalize_candidate(cand)
            cid = cand.candidate_id
            hyp = hypotheses.get(cid, {})
            skill = skill_store.get(cid, {})

            belief = hyp.get("belnap", "UNKNOWN")
            conf = skill.get("confidence", 0.85 if belief == "TRUE" else 0.5)

            # Determine outputs from candidate parameters, expected effect, or skill
            outputs = {}
            if cand.action_type == "MINE":
                drop = cand.expected_effect.get("drop") or cand.expected_effect.get("drop_item")
                if not drop and skill:
                    post = skill.get("postconditions", {})
                    drop = post.get("drop") or (list(post.keys())[0] if post and list(post.keys())[0] != "success" else None)
                if drop:
                    outputs[drop] = 1
            elif cand.action_type in ("USE_STATION", "TRANSFORM", "CRAFT", "FUSE", "FINAL_SYNTHESIS", "SMELT", "ASSEMBLE"):
                for k, v in cand.expected_effect.items():
                    if k not in ("success", "updated_obs") and isinstance(v, int):
                        outputs[k] = v
                if not outputs and skill:
                    for k, v in skill.get("postconditions", {}).items():
                        if k not in ("success", "updated_obs"):
                            outputs[k] = v if isinstance(v, int) else 1

            # Determine inputs
            inputs = dict(cand.proposed_inputs)
            if not inputs and skill:
                for k, v in skill.get("preconditions", {}).items():
                    if k != "requires_tool":
                        inputs[k] = v if isinstance(v, int) else 1

            preconds = dict(cand.known_preconditions)
            if not preconds and skill:
                if "requires_tool" in skill.get("preconditions", {}):
                    preconds["requires_tool"] = skill["preconditions"]["requires_tool"]

            ops.append(CausalOperation(
                candidate_id=cid,
                action_type=cand.action_type,
                target=cand.target,
                operation_id=cand.operation_id,
                inputs=inputs,
                preconditions=preconds,
                expected_effects=dict(cand.expected_effect),
                outputs=outputs,
                confidence=conf,
                belief_state=belief,
            ))
        return ops

    def compute_backward_relevance(
        self,
        goal: GoalSpec,
        operations: List[CausalOperation],
        observation: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Propagate backward from the goal target to compute:
        - required_resources: maximum quantity of each resource required along plausible paths
        - goal_path_operations: set of candidate_ids lying on backward paths to goal
        - frontier_candidates: currently actionable candidate_ids that advance the goal path
        - path_gaps: required items for which no valid producing operation is currently known
        - internal_frontier_distance: estimated steps remaining along best known path
        """
        if self.identity_service:
            observation = self.identity_service.canonicalize_observation(observation)
        inv = observation.get("inventory", {})
        target = goal.target_entity
        target_qty = goal.target_quantity

        if not target:
            return {
                "required_resources": {},
                "goal_path_operations": set(),
                "frontier_candidates": set(),
                "path_gaps": set(),
                "internal_frontier_distance": 0,
                "regime": "REGIME_C_NO_PATH",
            }

        # Map outputs -> operations producing them
        producers: Dict[str, List[CausalOperation]] = {}
        for op in operations:
            if op.belief_state in ("FALSE",):
                continue
            for out_item in op.outputs:
                producers.setdefault(out_item, []).append(op)

        required_resources: Dict[str, int] = {}
        goal_path_ops: Set[str] = set()
        frontier_candidates: Set[str] = set()
        path_gaps: Set[str] = set()

        # Backward search from goal
        visited_items: Set[str] = set()
        queue = [(target, target_qty, 0)] # (item, quantity_needed, depth)
        max_depth = 0

        while queue:
            curr_item, curr_qty, depth = queue.pop(0)
            max_depth = max(max_depth, depth)
            
            # Record required resource
            required_resources[curr_item] = max(required_resources.get(curr_item, 0), curr_qty)

            # Check if current item is already satisfied in inventory
            held = inv.get(curr_item, 0)
            if held >= curr_qty and curr_item != target:
                # Already have enough of this prerequisite!
                continue

            # Need to produce this item
            producing_ops = producers.get(curr_item, [])
            if not producing_ops:
                if curr_item != target:
                    path_gaps.add(curr_item)
                continue

            for op in producing_ops:
                goal_path_ops.add(op.candidate_id)

                # Record all operation inputs as required resources
                all_inputs_satisfied = True
                for in_item, in_qty in op.inputs.items():
                    required_resources[in_item] = max(required_resources.get(in_item, 0), in_qty)
                    if inv.get(in_item, 0) < in_qty:
                        all_inputs_satisfied = False
                        if in_item not in visited_items:
                            visited_items.add(in_item)
                            queue.append((in_item, in_qty, depth + 1))

                # Check tool preconditions
                tool_req = op.preconditions.get("requires_tool")
                tool_satisfied = True
                if tool_req:
                    required_resources[tool_req] = max(required_resources.get(tool_req, 0), 1)
                    if inv.get(tool_req, 0) < 1:
                        tool_satisfied = False
                        if tool_req not in visited_items:
                            visited_items.add(tool_req)
                            queue.append((tool_req, 1, depth + 1))

                if all_inputs_satisfied and tool_satisfied:
                    # This operation is immediately actionable on the frontier!
                    frontier_candidates.add(op.candidate_id)

        # Also add mining operations that produce an unsatisfied required resource
        for op in operations:
            if op.action_type == "MINE":
                drop = list(op.outputs.keys())[0] if op.outputs else None
                if drop and drop in required_resources:
                    needed = required_resources[drop]
                    if inv.get(drop, 0) < needed:
                        tool_req = op.preconditions.get("requires_tool")
                        if not tool_req or inv.get(tool_req, 0) >= 1:
                            frontier_candidates.add(op.candidate_id)
                            goal_path_ops.add(op.candidate_id)

        # Determine Decision Regime
        if frontier_candidates:
            regime = "REGIME_A_KNOWN_PATH"
        elif path_gaps or goal_path_ops:
            regime = "REGIME_B_PARTIAL_PATH"
        else:
            regime = "REGIME_C_NO_PATH"

        return {
            "target_entity": target,
            "required_resources": required_resources,
            "goal_path_operations": goal_path_ops,
            "frontier_candidates": frontier_candidates,
            "path_gaps": path_gaps,
            "internal_frontier_distance": max_depth if not goal.is_satisfied(observation) else 0,
            "regime": regime,
        }

    def build_plan_skeleton(
        self,
        goal: GoalSpec,
        operations: List[CausalOperation],
        observation: Dict[str, Any],
        execution_counts: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        """Build a small agent-known, quantity-expanded partial-order skeleton.

        This is deliberately not a general planner. It selects one known
        producer per required item, recursively accumulates total demand, and
        expands repeatable producers when multiple downstream consumers need
        the same output.  The result is used only to distinguish READY from
        BLOCKED goal-relevant candidates.
        """
        if self.identity_service:
            observation = self.identity_service.canonicalize_observation(observation)
        inv = observation.get("inventory", {})
        # In environments that expose authoritative resulting-state telemetry,
        # execution history alone is not evidence that an effect is still
        # available. Effects may be consumed or remain pending after an action.
        state_authoritative = bool(
            observation.get("effect_state_authoritative")
            or observation.get("current_state_authoritative")
        )
        pending_effects = observation.get("pending_effects", {}) or {}
        execution_counts = execution_counts or {}

        valid_ops = [op for op in operations if op.belief_state != "FALSE"]
        producers: Dict[str, List[CausalOperation]] = {}
        for op in valid_ops:
            for item in op.outputs:
                producers.setdefault(item, []).append(op)

        # Prefer higher-confidence known operations, then stable operation ID.
        for item in producers:
            producers[item].sort(
                key=lambda op: (-float(op.confidence), op.operation_id, op.candidate_id)
            )

        item_demand: Dict[str, int] = {}
        selected_producers: Dict[str, CausalOperation] = {}
        op_demand: Dict[str, int] = {}
        dependencies: Dict[str, Set[str]] = {}
        path_gaps: Set[str] = set()
        visiting: Set[str] = set()

        def demand_item(item: str, quantity: int) -> None:
            item_demand[item] = item_demand.get(item, 0) + int(quantity)
            if item in visiting:
                path_gaps.add(item)
                return
            producer_list = producers.get(item, [])
            if not producer_list:
                if item != goal.target_entity:
                    path_gaps.add(item)
                return
            producer = producer_list[0]
            selected_producers[item] = producer
            output_quantity = max(int(producer.outputs.get(item, 1)), 1)
            runs = max(1, math.ceil(item_demand[item] / output_quantity))
            previous_runs = op_demand.get(producer.candidate_id, 0)
            if runs <= previous_runs:
                return
            op_demand[producer.candidate_id] = runs
            visiting.add(item)
            for input_item, input_quantity in producer.inputs.items():
                demand_item(input_item, int(input_quantity) * runs)
            tool_req = producer.preconditions.get("requires_tool")
            if tool_req:
                demand_item(str(tool_req), runs)
            visiting.remove(item)

        demand_item(goal.target_entity, goal.target_quantity)

        nodes: Dict[str, PlanNode] = {}
        for op in valid_ops:
            required_runs = op_demand.get(op.candidate_id, 0)
            if required_runs <= 0:
                continue
            node = PlanNode(
                candidate_id=op.candidate_id,
                operation_id=op.operation_id,
                required_inputs={k: int(v) for k, v in op.inputs.items() if isinstance(v, (int, float))},
                produces={k: int(v) for k, v in op.outputs.items() if isinstance(v, (int, float))},
                required_runs=required_runs,
                executed_runs=int(execution_counts.get(op.operation_id, 0)),
            )
            for input_item in node.required_inputs:
                producer = selected_producers.get(input_item)
                if producer and producer.candidate_id != node.candidate_id:
                    node.dependencies.add(producer.candidate_id)
            tool_req = op.preconditions.get("requires_tool")
            if tool_req:
                producer = selected_producers.get(str(tool_req))
                if producer and producer.candidate_id != node.candidate_id:
                    node.dependencies.add(producer.candidate_id)
            nodes[op.candidate_id] = node

        for node in nodes.values():
            # Goal-local execution history is only one source of completion.
            # A new goal instance must also recognize effects already present
            # in the current physical state, without inheriting old counters.
            required_output = {
                item: int(quantity) * max(int(node.required_runs), 1)
                for item, quantity in node.produces.items()
            }
            current_state_satisfies = bool(required_output) and all(
                int(inv.get(item, 0)) >= quantity
                for item, quantity in required_output.items()
            )
            pending_state_satisfies = bool(required_output) and all(
                int(inv.get(item, 0)) + int(pending_effects.get(item, 0) or 0) >= quantity
                for item, quantity in required_output.items()
            )
            if state_authoritative:
                if pending_state_satisfies:
                    node.status = "SATISFIED"
                    continue
            elif node.executed_runs >= node.required_runs:
                node.status = "SATISFIED"
                continue
            if current_state_satisfies:
                node.status = "SATISFIED"
                continue
            missing = {
                item for item, quantity in node.required_inputs.items()
                if inv.get(item, 0) < quantity
            }
            tool_req = next(
                (op.preconditions.get("requires_tool") for op in valid_ops if op.candidate_id == node.candidate_id),
                None,
            )
            if tool_req and inv.get(str(tool_req), 0) < 1:
                missing.add(str(tool_req))
            node.blocked_by = missing
            node.status = "READY" if not missing else "BLOCKED"

        required_resources = dict(item_demand)
        available_resources = {item: int(inv.get(item, 0)) for item in required_resources}
        reserved_resources = {
            item: max(0, quantity - available_resources.get(item, 0))
            for item, quantity in required_resources.items()
        }
        ready = {cid for cid, node in nodes.items() if node.status == "READY"}
        blocked = {cid for cid, node in nodes.items() if node.status == "BLOCKED"}
        satisfied = {cid for cid, node in nodes.items() if node.status == "SATISFIED"}
        edges = sorted(
            (dependency, cid)
            for cid, node in nodes.items()
            for dependency in node.dependencies
        )
        return {
            "nodes": nodes,
            "ready_candidates": ready,
            "blocked_candidates": blocked,
            "satisfied_candidates": satisfied,
            "path_gaps": path_gaps,
            "required_resources": required_resources,
            "available_resources": available_resources,
            "reserved_resources": reserved_resources,
            "edges": edges,
            "recomputed": True,
        }


    def evaluate_candidate_goal_relevance(
        self,
        candidate: ActionCandidate,
        backward_info: Dict[str, Any],
        observation: Dict[str, Any],
    ) -> Tuple[float, str]:
        """
        Computes instrumental GoalRelevance score in [0.0..1.0] and decision reason.
        Enforces surplus suppression and safe-action hoarding decay.
        """
        cid = candidate.candidate_id
        if self.identity_service:
            observation = self.identity_service.canonicalize_observation(observation)
            candidate = self.identity_service.canonicalize_candidate(candidate)
        inv = observation.get("inventory", {})
        required = backward_info["required_resources"]
        frontier = backward_info["frontier_candidates"]
        goal_ops = backward_info["goal_path_operations"]
        gaps = backward_info["path_gaps"]

        # 1. Surplus Check: does this candidate produce an already-sufficient resource?
        produced_item = None
        if candidate.action_type == "MINE":
            produced_item = candidate.expected_effect.get("drop") or candidate.expected_effect.get("drop_item")
        elif candidate.action_type in ("USE_STATION", "TRANSFORM", "CRAFT", "FUSE", "FINAL_SYNTHESIS", "SMELT", "ASSEMBLE"):
            for k, v in candidate.expected_effect.items():
                if k not in ("success", "updated_obs") and isinstance(v, int):
                    produced_item = k
                    break

        if produced_item:
            needed = required.get(produced_item, 0)
            held = inv.get(produced_item, 0)
            if held >= needed and needed > 0:
                # GOAL_IRRELEVANT_SURPLUS: already have enough!
                return 0.0, "SURPLUS_SUPPRESSED"
            if produced_item not in required and produced_item != backward_info.get("target_entity"):
                # Distractor or irrelevant resource
                return 0.0, "IRRELEVANT_RESOURCE"

        # 2. Hoarding Decay Check: repeated identical executions with zero frontier progress
        repeats = self.consecutive_surplus_repeats.get(cid, 0)
        decay = math.pow(self.surplus_decay_rate, repeats)

        # 3. Actionable Frontier Execution
        if cid in frontier:
            relevance = 1.0 * decay
            return round(relevance, 3), "GOAL_FRONTIER_EXECUTION"

        # 4. On Goal Path but not yet actionable (e.g. intermediate station waiting on ingredient)
        if cid in goal_ops:
            relevance = 0.5 * decay
            return round(relevance, 3), "GOAL_PATH_OPERATION"

        # 5. Gap Experimentation (produces or tests something in path_gaps)
        if gaps:
            relevance = 0.4 * decay
            return round(relevance, 3), "GOAL_PATH_GAP_EXPERIMENT"

        # 6. Global fallback
        return 0.05 * decay, "GLOBAL_EPISTEMIC_EXPLORATION"

    def record_step_progress(
        self,
        selected_candidate_id: str,
        frontier_distance_after: int,
        epistemic_change: bool,
    ):
        """Track consecutive executions to penalize safe-action hoarding."""
        if self.last_frontier_distance is not None:
            progress_delta = self.last_frontier_distance - frontier_distance_after
            if progress_delta <= 0 and not epistemic_change:
                # Zero goal advancement and zero epistemic gain: increment hoarding penalty
                self.consecutive_surplus_repeats[selected_candidate_id] = (
                    self.consecutive_surplus_repeats.get(selected_candidate_id, 0) + 1
                )
            else:
                # Real progress made: reset hoarding penalty for this candidate
                self.consecutive_surplus_repeats[selected_candidate_id] = 0

        self.last_frontier_distance = frontier_distance_after
