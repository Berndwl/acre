"""ACRE Adapters: Clarification - PC-DAG-ActiveSense Polynomial Planner & MCR Emission Gate.

Implements Sections 2, 3, and 4.3 of the PC-DAG-ActiveSense specification:
- Conformal Prediction Set Volume & Version-Space Shrinkage f(dom(psi), Phi)
- Dual Knapsack Lagrangian Shadow-Price Pacing (B_time, B_human) & Hick-Hyman Cognitive Effort
- Accelerated Lazy Priority Queue (Max-Heap) with Knapsack-Safe Ratio vs. Net-Surplus Selection
- 5-Phase Execution Loop with Refusal Fallback (N) and Conflict Arbitration (B)
- Emission Gate Soundness & Top-Down BFS Maximal Certifiable Residue (MCR) Extraction.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Set, Tuple
import heapq
import math
import time

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.reconciliation.contracts import BelnapAtom
from src.acre.adapters.clarification.contracts import (
    ActiveSensingPlanResult,
    EmissionAuditEntry,
    EmissionNodeStatus,
    FieldDomainKind,
    MultimodalSensingAction,
    PlanningStepTrace,
    SchemaFieldNode,
    SensingActionType,
    SensorObservation,
    VoIEvaluation,
)
from src.acre.adapters.clarification.credal_dag import CredalFactorDAG, NodeCredalState


@dataclass(order=True)
class _LazyHeapItem:
    """Max-heap entry for Accelerated Adaptive Greedy evaluation (Phase 1 & Phase 3)."""
    neg_upper_bound: float
    action_order: int
    action_id: str
    stamp: int


class PCDAGActiveSensePlanner:
    """Polynomial-Time Paraconsistent Conformal DAG Active Sensing Planner (PC-DAG-ActiveSense).

    Unifies Credal Factor Graphs, Adaptive Submodularity, Conformal Prediction Set Shrinkage,
    Hick-Hyman Human-in-the-Loop Cognitive Cost, and Belnap-Dunn Paraconsistent Emission Gating.
    """

    def __init__(
        self,
        dag: CredalFactorDAG,
        actions: List[MultimodalSensingAction],
        time_budget_ms: float = 800.0,
        human_budget: float = 10.0,
        lambda_time_0: float = 0.002,
        lambda_human_0: float = 0.25,
        beta_time: float = 1.2,
        beta_human: float = 1.2,
        hick_k_max: int = 16,
        tau_gate: float = 0.25,
        conformal_alpha: float = 0.10,
    ) -> None:
        self.dag = dag
        self.actions: Dict[str, MultimodalSensingAction] = {a.action_id: a for a in actions}
        self.action_order: Dict[str, int] = {a.action_id: idx for idx, a in enumerate(actions)}
        self.time_budget_ms = max(1e-3, float(time_budget_ms))
        self.human_budget = max(1e-3, float(human_budget))
        self.lambda_time_0 = float(lambda_time_0)
        self.lambda_human_0 = float(lambda_human_0)
        self.beta_time = float(beta_time)
        self.beta_human = float(beta_human)
        self.hick_k_max = max(2, int(hick_k_max))
        self.tau_gate = float(tau_gate)
        self.conformal_alpha = float(conformal_alpha)

        self.time_used_ms: float = 0.0
        self.human_used: float = 0.0
        self.executed_action_ids: Set[str] = set()

    def reset_state(self) -> None:
        """Resets budgets, executed action set, and the underlying CredalFactorDAG."""
        self.time_used_ms = 0.0
        self.human_used = 0.0
        self.executed_action_ids.clear()
        self.dag.reset()

    @property
    def remaining_time_ms(self) -> float:
        return max(0.0, self.time_budget_ms - self.time_used_ms)

    @property
    def remaining_human_budget(self) -> float:
        return max(0.0, self.human_budget - self.human_used)

    def compute_shadow_prices(self) -> Tuple[float, float]:
        """Computes Lagrangian dual shadow prices (lambda_time(psi), lambda_human(psi)) (Section 3.1 Eq. 657)."""
        ratio_t = min(1.0, max(0.0, self.time_used_ms / self.time_budget_ms))
        ratio_h = min(1.0, max(0.0, self.human_used / self.human_budget))
        lam_t = self.lambda_time_0 * math.exp(self.beta_time * ratio_t)
        lam_h = self.lambda_human_0 * math.exp(self.beta_human * ratio_h)
        return lam_t, lam_h

    def compute_hick_hyman_effort(self, action: MultimodalSensingAction) -> float:
        """Computes cognitive effort h(a_CLARIFY, v | psi) via Hick-Hyman law (Section 3.1 Eq. 671):
        h(a_CLARIFY, v | psi) = h_base + kappa_Hick * log_2(min(|C_alpha^v(psi)|, k_max)).
        For autonomous DOM_EXPAND and IMAGE_CROP actions, human effort is strictly 0.0.
        """
        if action.action_type != SensingActionType.HUMAN_CLARIFY:
            return 0.0
        conformal_set = self.dag.get_conformal_prediction_set(action.target_field_id)
        set_size = max(1, min(len(conformal_set), self.hick_k_max))
        # When conflict hull is active on a singleton-looking set, minimum arbitration choice is 2
        state = self.dag.states[action.target_field_id]
        if state.in_conflict_hull and set_size < 2:
            set_size = 2
        return float(action.base_human_effort + action.hick_kappa * math.log2(float(set_size)))

    def compute_expected_node_shrinkage(
        self,
        field_id: str,
        action: MultimodalSensingAction,
        unlocked_set: Set[str],
    ) -> float:
        """Computes credal lower expected conformal shrinkage Delta_f(a | psi) on a single field u."""
        state = self.dag.states[field_id]
        node = state.node
        if not state.is_ontologically_active:
            return 0.0

        # Check refusal probability for this modality on this node
        p_refuse = state.refusal_probs.get(action.action_type, action.initial_refusal_prob)
        if p_refuse >= 1.0 - 1e-9:
            return 0.0

        conformal_set = self.dag.get_conformal_prediction_set(field_id)
        current_set_size = len(conformal_set)

        # If node is already certified as a conflict-free singleton with high lower probability, marginal gain is 0
        lead_c, _ = state.leading_candidate()
        lead_low = state.lower_probs.get(lead_c, 0.0) if lead_c is not None else 0.0
        if (
            current_set_size <= 1
            and not state.in_conflict_hull
            and state.max_conflict_mass() <= self.dag.tau_conflict
            and lead_low >= (1.0 - self.conformal_alpha)
        ):
            if node.domain_kind == FieldDomainKind.DISCRETE:
                return 0.0

        # If node is in a Belnap sensor conflict (B), automatic modalities cannot arbitrate; only HUMAN_CLARIFY can
        if state.in_conflict_hull or state.max_conflict_mass() > self.dag.tau_conflict:
            if action.action_type != SensingActionType.HUMAN_CLARIFY:
                return 0.0
            # Human arbitration resolves conflict hull back to singleton T/F
            arb_shrinkage = max(1.0, float(current_set_size - 1) + state.max_conflict_mass() * 2.0)
            return float(node.weight * (1.0 - p_refuse) * action.human_accuracy * arb_shrinkage)

        # Condition V4 & Section 1.3: For IMAGE_CROP, if node is not spatially anchored (not in V_unlocked),
        # the observation credal set is the vacuous simplex Delta_{Omega_v} -> lower expected gain == 0.0!
        if action.action_type == SensingActionType.IMAGE_CROP and field_id not in unlocked_set:
            return 0.0

        parent_conf, _ = self.dag.parent_context_confidence(field_id)
        if action.action_type == SensingActionType.IMAGE_CROP:
            effective_anchor_prob = parent_conf if node.parent_ids else 1.0
        elif action.action_type == SensingActionType.DOM_EXPAND:
            # DOM_EXPAND serves as a structural subgraph & anchor unlocker
            effective_anchor_prob = action.render_prob
        else:
            # HUMAN_CLARIFY can disambiguate root or unlocked fields
            if field_id not in unlocked_set and node.parent_ids:
                return 0.0
            effective_anchor_prob = 1.0 - p_refuse

        if node.domain_kind == FieldDomainKind.CONTINUOUS:
            # Section 2.1 Eq. 303 & Section 3.2 Eq. 707:
            # 1/2 * p_v * log(1 + Sigma_v(psi) * Lambda_{v,a})
            sigma_v = 1.0 / max(1e-6, state.posterior_precision)
            log_det_gain = 0.5 * node.dimension * math.log(1.0 + sigma_v * max(0.0, action.expected_precision_gain))
            return float(node.weight * effective_anchor_prob * (1.0 - p_refuse) * log_det_gain)

        # Discrete version-space shrinkage h_v(psi) (Section 2.1 Eq. 327)
        removable = max(0, current_set_size - 1)
        if removable == 0:
            # Node is singleton in candidate list, but still has epistemic gap g(x) (unconfirmed root/anchor)
            lead_gap = state.valuations[lead_c].gap_mass if lead_c else 1.0
            raw_shrinkage = lead_gap * action.expected_candidate_elimination_rate
        else:
            raw_shrinkage = float(removable) * action.expected_candidate_elimination_rate

        if action.action_type == SensingActionType.HUMAN_CLARIFY:
            raw_shrinkage *= action.human_accuracy

        return float(node.weight * effective_anchor_prob * (1.0 - p_refuse) * raw_shrinkage)

    def evaluate_action_voi(
        self,
        action: MultimodalSensingAction,
        unlocked_set: Optional[Set[str]] = None,
    ) -> VoIEvaluation:
        """Evaluates Calibrated Value-of-Information (rho_VoI and VoI_net) for action a (Section 3.3)."""
        if unlocked_set is None:
            unlocked_set = self.dag.unlocked_nodes()

        lam_t, lam_h = self.compute_shadow_prices()
        hick_effort = self.compute_hick_hyman_effort(action)
        eff_cost = max(1e-9, lam_t * action.latency_ms + lam_h * hick_effort)

        is_feasible = (
            action.action_id not in self.executed_action_ids
            and action.latency_ms <= self.remaining_time_ms + 1e-9
            and hick_effort <= self.remaining_human_budget + 1e-9
        )

        target_state = self.dag.states[action.target_field_id]
        if not target_state.is_ontologically_active:
            return VoIEvaluation(
                action_id=action.action_id,
                action_type=action.action_type,
                target_field_id=action.target_field_id,
                delta_f_lower=0.0,
                effective_cost=eff_cost,
                latency_ms=action.latency_ms,
                hick_human_effort=hick_effort,
                shadow_price_time=lam_t,
                shadow_price_human=lam_h,
                voi_ratio=0.0,
                voi_net=-eff_cost,
                is_feasible=is_feasible,
                is_unlocked=False,
                gate_reason="INACTIVE_SUBSCHEMA",
            )

        # Condition V4: Check if target is unlocked (or if DOM_EXPAND unlocks an anchored container)
        if action.action_type == SensingActionType.IMAGE_CROP and action.target_field_id not in unlocked_set:
            return VoIEvaluation(
                action_id=action.action_id,
                action_type=action.action_type,
                target_field_id=action.target_field_id,
                delta_f_lower=0.0,
                effective_cost=eff_cost,
                latency_ms=action.latency_ms,
                hick_human_effort=hick_effort,
                shadow_price_time=lam_t,
                shadow_price_human=lam_h,
                voi_ratio=0.0,
                voi_net=-eff_cost,
                is_feasible=is_feasible,
                is_unlocked=False,
                gate_reason="VACUUM_SIMPLEX_UNANCHORED_PARENT",
            )

        if (
            action.action_type == SensingActionType.HUMAN_CLARIFY
            and action.target_field_id not in unlocked_set
            and self.dag.nodes[action.target_field_id].parent_ids
        ):
            return VoIEvaluation(
                action_id=action.action_id,
                action_type=action.action_type,
                target_field_id=action.target_field_id,
                delta_f_lower=0.0,
                effective_cost=eff_cost,
                latency_ms=action.latency_ms,
                hick_human_effort=hick_effort,
                shadow_price_time=lam_t,
                shadow_price_human=lam_h,
                voi_ratio=0.0,
                voi_net=-eff_cost,
                is_feasible=is_feasible,
                is_unlocked=False,
                gate_reason="DAG_GATE_LOCKED_PARENT_FIRST",
            )

        # Compute total expected shrinkage across target and unlocked subgraph V_c / descendants
        delta_f = self.compute_expected_node_shrinkage(action.target_field_id, action, unlocked_set)

        if action.action_type == SensingActionType.DOM_EXPAND:
            # Section 3.2 Eq. 719: DOM_EXPAND sums over all newly unlocked fields u in V_c
            for child_id in action.unlocked_field_ids:
                if child_id != action.target_field_id and child_id in self.dag.nodes:
                    # Simulate child becoming unlocked by the container render
                    sim_unlocked = set(unlocked_set)
                    sim_unlocked.add(child_id)
                    delta_f += 0.5 * self.compute_expected_node_shrinkage(child_id, action, sim_unlocked)
        elif action.action_type == SensingActionType.HUMAN_CLARIFY:
            # Section 3.2 Eq. 737: Root/parent clarification propagates down to descendants desc(v)
            p_ref = target_state.refusal_probs.get(SensingActionType.HUMAN_CLARIFY, action.initial_refusal_prob)
            if p_ref < 1.0 and not target_state.in_conflict_hull:
                for desc_id in self.dag.get_descendants(action.target_field_id):
                    if desc_id not in unlocked_set and self.dag.states[desc_id].is_ontologically_active:
                        desc_node = self.dag.nodes[desc_id]
                        delta_f += (1.0 - p_ref) * 0.25 * desc_node.weight * max(1, len(desc_node.candidates) - 1)

        voi_ratio = delta_f / eff_cost if is_feasible else 0.0
        voi_net = (delta_f - eff_cost) if is_feasible else -eff_cost
        return VoIEvaluation(
            action_id=action.action_id,
            action_type=action.action_type,
            target_field_id=action.target_field_id,
            delta_f_lower=delta_f,
            effective_cost=eff_cost,
            latency_ms=action.latency_ms,
            hick_human_effort=hick_effort,
            shadow_price_time=lam_t,
            shadow_price_human=lam_h,
            voi_ratio=voi_ratio,
            voi_net=voi_net,
            is_feasible=is_feasible,
            is_unlocked=True,
            gate_reason="READY" if delta_f > 0.0 else "ZERO_MARGINAL_GAIN",
        )

    def select_next_action(self) -> Tuple[Optional[VoIEvaluation], str, int]:
        """Executes Phase 3 Lazy Submodular VoI Evaluation and Knapsack-Safe Selection (Section 3.3 & 4.3).

        Returns:
            (selected_voi_evaluation_or_None, selection_rule_name, num_evaluations)
        """
        unlocked_set = self.dag.unlocked_nodes()
        feasible_evals: List[VoIEvaluation] = []
        eval_count = 0

        # Build Max-Heap over currently unlocked and feasible actions
        heap: List[_LazyHeapItem] = []
        cached_evals: Dict[str, VoIEvaluation] = {}

        for aid, action in self.actions.items():
            if aid in self.executed_action_ids:
                continue
            ev = self.evaluate_action_voi(action, unlocked_set)
            eval_count += 1
            cached_evals[aid] = ev
            if ev.is_feasible and ev.delta_f_lower > 0.0:
                heapq.heappush(
                    heap,
                    _LazyHeapItem(
                        neg_upper_bound=-ev.voi_ratio,
                        action_order=self.action_order[aid],
                        action_id=aid,
                        stamp=1,
                    ),
                )
                feasible_evals.append(ev)

        if not heap:
            return None, "NO_FEASIBLE_POSITIVE_GAIN_ACTIONS", eval_count

        # Step 1: Filter to economically profitable actions A^+(psi) = {a : rho_VoI(a | psi) > 1.0}
        profitable = [ev for ev in feasible_evals if ev.voi_ratio > 1.0 and ev.voi_net > 0.0]
        if not profitable:
            return None, "STOP_NET_VOI_NON_POSITIVE", eval_count

        # Step 2: Knapsack-safe selection between ratio leader a_ratio^* and net-surplus leader a_net^* (Eq. 767)
        a_ratio = max(
            profitable,
            key=lambda e: (round(e.voi_ratio, 9), round(e.voi_net, 9), -self.action_order[e.action_id]),
        )
        a_net = max(
            profitable,
            key=lambda e: (round(e.voi_net, 9), round(e.voi_ratio, 9), -self.action_order[e.action_id]),
        )

        lam_t, lam_h = self.compute_shadow_prices()
        rem_eff_budget = lam_t * self.remaining_time_ms + lam_h * self.remaining_human_budget

        # Check if micro-action a_ratio would starve a high-surplus action a_net from fitting in remaining budget
        a_net_action = self.actions[a_net.action_id]
        a_ratio_action = self.actions[a_ratio.action_id]
        would_block_a_net = (
            a_ratio.action_id != a_net.action_id
            and (
                (self.remaining_time_ms - a_ratio_action.latency_ms) < a_net_action.latency_ms
                or (self.remaining_human_budget - a_ratio.hick_human_effort) < a_net.hick_human_effort
            )
        )

        if (
            not would_block_a_net
            and (a_ratio.effective_cost <= 0.5 * rem_eff_budget or a_ratio.voi_net >= a_net.voi_net - 1e-9)
        ):
            return a_ratio, "RATIO_GREEDY_LEADER", eval_count
        return a_net, "KNAPSACK_NET_SURPLUS_LEADER", eval_count

    def extract_maximal_certifiable_residue(self) -> Tuple[Dict[str, str], List[str], Dict[str, EmissionAuditEntry]]:
        """Executes Phase 5 Emission Gate Filtering & Top-Down BFS Maximal Certifiable Residue (MCR).

        Enforces the Emission Gate Soundness Condition (Section 4.2 Eq. 1021 & Phase 5 Eq. 1281):
        Gate(v, psi_final) == 1 iff:
        1. v is ontologically active (X_v != bot)
        2. c_{psi_final}(x_hat_v) + p_{psi_final}^-(x_hat_v) <= tau_gate
        3. |C_alpha^v(psi_final)| == 1 and P_lower(X_v in C_alpha^v(psi_final) | psi_final) >= 1 - alpha
        4. All active ancestors u in Anc(v) are also in V_cert (topological closure).
        """
        self.dag.propagate_credal_bounds()
        audit_log: Dict[str, EmissionAuditEntry] = {}
        gate_passed_map: Dict[str, bool] = {}
        leading_map: Dict[str, Optional[str]] = {}
        conformal_map: Dict[str, List[str]] = {}

        # Step 1: Evaluate local Emission Gate on every node
        for fid in self.dag.topological_order:
            state = self.dag.states[fid]
            if not state.is_ontologically_active:
                gate_passed_map[fid] = False
                leading_map[fid] = None
                conformal_map[fid] = []
                continue

            c_set = self.dag.get_conformal_prediction_set(fid)
            conformal_map[fid] = c_set
            lead_x, _ = state.leading_candidate()
            leading_map[fid] = lead_x

            if lead_x is None:
                gate_passed_map[fid] = False
                continue

            val = state.valuations[lead_x]
            c_max = state.max_conflict_mass()
            p_low = state.lower_probs.get(lead_x, 0.0)

            # Emission Gate Soundness Lemma check (Eq. 1281)
            conflict_and_refutation = max(c_max, val.conflict_mass + val.p_minus)
            passed = (
                not state.in_conflict_hull
                and conflict_and_refutation <= self.tau_gate
                and len(c_set) == 1
                and c_set[0] == lead_x
                and p_low >= (1.0 - self.conformal_alpha)
                and val.gap_mass <= (1.0 - self.tau_gate)
            )
            gate_passed_map[fid] = passed

        # Step 2: Top-down BFS from DAG roots to enforce Anc(v) subseteq V_cert
        v_cert: List[str] = []
        v_cert_set: Set[str] = set()
        certified_fields: Dict[str, str] = {}

        for fid in self.dag.topological_order:
            state = self.dag.states[fid]
            if not state.is_ontologically_active:
                audit_log[fid] = EmissionAuditEntry(
                    field_id=fid,
                    status=EmissionNodeStatus.INACTIVE_SUBSCHEMA,
                    belnap_atom=BelnapAtom.FALSE,
                    leading_candidate=None,
                    conformal_prediction_set=[],
                    lower_probability=0.0,
                    upper_probability=0.0,
                    max_conflict_mass=0.0,
                    leading_gap_mass=1.0,
                    passed_emission_gate=False,
                    in_maximal_certifiable_residue=False,
                    reason="Sub-schema ontologically inactive (X_v = bot) under parent CSI context.",
                )
                continue

            lead_x = leading_map[fid]
            c_set = conformal_map[fid]
            p_low = state.lower_probs.get(lead_x, 0.0) if lead_x else 0.0
            p_up = state.upper_probs.get(lead_x, 1.0) if lead_x else 1.0
            c_max = state.max_conflict_mass()
            lead_gap = state.valuations[lead_x].gap_mass if lead_x else 1.0
            atom = state.belnap_atom(tau_conflict=self.dag.tau_conflict)

            ancestors_certified = all(
                pid in v_cert_set for pid in state.node.parent_ids if self.dag.states[pid].is_ontologically_active
            )

            if gate_passed_map[fid] and ancestors_certified and lead_x is not None:
                v_cert.append(fid)
                v_cert_set.add(fid)
                certified_fields[fid] = lead_x
                audit_log[fid] = EmissionAuditEntry(
                    field_id=fid,
                    status=EmissionNodeStatus.CERTIFIED_EMITTED,
                    belnap_atom=BelnapAtom.TRUE,
                    leading_candidate=lead_x,
                    conformal_prediction_set=c_set,
                    lower_probability=p_low,
                    upper_probability=p_up,
                    max_conflict_mass=c_max,
                    leading_gap_mass=lead_gap,
                    passed_emission_gate=True,
                    in_maximal_certifiable_residue=True,
                    reason="Certified singleton in V_cert with ancestor closure and conflict mass below tau_gate.",
                )
            elif state.in_conflict_hull or c_max > self.tau_gate:
                audit_log[fid] = EmissionAuditEntry(
                    field_id=fid,
                    status=EmissionNodeStatus.BELNAP_CONFLICT_BLOCKED,
                    belnap_atom=BelnapAtom.CONFLICT,
                    leading_candidate=lead_x,
                    conformal_prediction_set=c_set,
                    lower_probability=p_low,
                    upper_probability=p_up,
                    max_conflict_mass=c_max,
                    leading_gap_mass=lead_gap,
                    passed_emission_gate=False,
                    in_maximal_certifiable_residue=False,
                    conflicting_sources=list(state.conflicting_sources),
                    reason=f"Blocked by Emission Gate: Belnap conflict mass C_v={c_max:.3f} > tau_gate={self.tau_gate}.",
                )
            elif gate_passed_map[fid] and not ancestors_certified:
                audit_log[fid] = EmissionAuditEntry(
                    field_id=fid,
                    status=EmissionNodeStatus.ANCESTOR_UNRESOLVED,
                    belnap_atom=atom,
                    leading_candidate=lead_x,
                    conformal_prediction_set=c_set,
                    lower_probability=p_low,
                    upper_probability=p_up,
                    max_conflict_mass=c_max,
                    leading_gap_mass=lead_gap,
                    passed_emission_gate=True,
                    in_maximal_certifiable_residue=False,
                    reason="Blocked by MCR topological closure: required parent/ancestor not in V_cert.",
                )
            else:
                audit_log[fid] = EmissionAuditEntry(
                    field_id=fid,
                    status=EmissionNodeStatus.ABSTAINED_REFUSAL_OR_BUDGET,
                    belnap_atom=BelnapAtom.UNKNOWN,
                    leading_candidate=lead_x,
                    conformal_prediction_set=c_set,
                    lower_probability=p_low,
                    upper_probability=p_up,
                    max_conflict_mass=c_max,
                    leading_gap_mass=lead_gap,
                    passed_emission_gate=False,
                    in_maximal_certifiable_residue=False,
                    reason="Abstained: unresolved epistemic gap or non-singleton conformal prediction set.",
                )

        return certified_fields, v_cert, audit_log

    def run(
        self,
        oracle: Callable[[MultimodalSensingAction, CredalFactorDAG], List[SensorObservation]],
        max_steps: Optional[int] = None,
    ) -> ActiveSensingPlanResult:
        """Executes the full 5-phase PC-DAG-ActiveSense loop with a sensor/human observation oracle.

        Args:
            oracle: Callable returning one or more SensorObservation objects when an action is executed.
            max_steps: Optional upper bound on adaptive rounds T_max.

        Returns:
            ActiveSensingPlanResult containing V_cert, L_audit, conformal sets, and step traces.
        """
        t0 = time.perf_counter()
        self.dag.propagate_credal_bounds()
        traces: List[PlanningStepTrace] = []
        limit = max_steps if max_steps is not None else len(self.actions) + 1
        termination_reason = "MAX_STEPS_REACHED"

        for step_idx in range(1, limit + 1):
            selected_ev, rule_name, eval_count = self.select_next_action()
            if selected_ev is None:
                termination_reason = rule_name
                break

            action = self.actions[selected_ev.action_id]
            self.executed_action_ids.add(action.action_id)
            self.time_used_ms += action.latency_ms
            self.human_used += selected_ev.hick_human_effort

            observations = oracle(action, self.dag)
            summaries: List[str] = []
            for obs in observations:
                summary = self.dag.apply_observation(action.action_id, action.action_type, obs)
                summaries.append(summary)

            traces.append(
                PlanningStepTrace(
                    step_index=step_idx,
                    selected_action_id=action.action_id,
                    selected_action_type=action.action_type,
                    target_field_id=action.target_field_id,
                    selection_rule=rule_name,
                    voi_ratio=selected_ev.voi_ratio,
                    voi_net=selected_ev.voi_net,
                    delta_f_lower=selected_ev.delta_f_lower,
                    effective_cost=selected_ev.effective_cost,
                    time_used_ms=self.time_used_ms,
                    human_effort_used=self.human_used,
                    observation_summary="; ".join(summaries) if summaries else "NO_OBSERVATION",
                    lazy_evaluations_count=eval_count,
                )
            )

        certified_fields, v_cert, audit_log = self.extract_maximal_certifiable_residue()
        conformal_sets = {
            fid: self.dag.get_conformal_prediction_set(fid) for fid in self.dag.topological_order
        }

        # Determine overall ACRE governance policy action & epistemic status
        has_conflict_blocked = any(
            entry.status == EmissionNodeStatus.BELNAP_CONFLICT_BLOCKED for entry in audit_log.values()
        )
        has_abstained = any(
            entry.status in (EmissionNodeStatus.ABSTAINED_REFUSAL_OR_BUDGET, EmissionNodeStatus.ANCESTOR_UNRESOLVED)
            for entry in audit_log.values()
        )

        if has_conflict_blocked:
            policy_action = VisualPolicyAction.ESCALATE
            epistemic_status = EpistemicStatus.CONFLICT
        elif has_abstained:
            policy_action = VisualPolicyAction.CLARIFY
            epistemic_status = EpistemicStatus.UNRESOLVED
        else:
            policy_action = VisualPolicyAction.EXECUTE
            epistemic_status = EpistemicStatus.EMPIRICALLY_SUPPORTED

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return ActiveSensingPlanResult(
            certified_fields=certified_fields,
            maximal_certifiable_residue=v_cert,
            conformal_sets=conformal_sets,
            audit_log=audit_log,
            step_traces=traces,
            total_time_used_ms=self.time_used_ms,
            total_time_budget_ms=self.time_budget_ms,
            total_human_used=self.human_used,
            total_human_budget=self.human_budget,
            policy_action=policy_action,
            epistemic_status=epistemic_status,
            termination_reason=termination_reason,
            execution_latency_ms=elapsed_ms,
        )
