"""ACRE Adapters: Clarification - Conditioned Credal Factor Graph & Paraconsistent Bilattice Engine.

Implements Sections 1 & 4.1-4.2 of the PC-DAG-ActiveSense specification:
- Kahn topological DAG compilation & 2U / Credal Junction Tree interval propagation [P_lower, P_upper]
- Context-Specific Independence (CSI) gates gamma_v & ontological inactivity (X_v = bot)
- Vacuum Credal Simplex Delta_{Omega_v} on unanchored detail nodes (forcing lower VoI gain = 0)
- Analytical comparison between the Myopic Shannon Entropy Trap and Credal Lower Expectation
- Paraconsistent Belnap-Dunn state updates ((+)_k, Refusal N=(0,0) identity, Convex-Hull Expansion
  CH(K_1 U K_2) under conflict B=(1,1), and prioritized revision o_rev).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
import math
import numpy as np

from src.acre.adapters.reconciliation.contracts import BelnapAtom
from src.acre.adapters.clarification.contracts import (
    CandidateBelnapValuation,
    FieldDomainKind,
    SchemaFieldNode,
    SensingActionType,
    SensorObservation,
)


@dataclass
class NodeCredalState:
    """Mutable epistemic & credal state of a single schema field node X_v during active sensing."""
    node: SchemaFieldNode
    valuations: Dict[str, CandidateBelnapValuation] = field(default_factory=dict)
    lower_probs: Dict[str, float] = field(default_factory=dict)
    upper_probs: Dict[str, float] = field(default_factory=dict)
    posterior_precision: float = 1.0
    is_spatially_anchored: bool = False
    is_ontologically_active: bool = True
    in_conflict_hull: bool = False
    conflicting_candidates: Set[str] = field(default_factory=set)
    conflicting_sources: List[str] = field(default_factory=list)
    refusal_probs: Dict[SensingActionType, float] = field(default_factory=dict)
    executed_actions: List[str] = field(default_factory=list)

    def max_conflict_mass(self) -> float:
        """Maximum Belnap conflict mass C_v(psi) = max_{x in Omega_v} v^+(x) * v^-(x)."""
        if not self.valuations:
            return 0.0
        return max(val.conflict_mass for val in self.valuations.values())

    def leading_candidate(self) -> Tuple[Optional[str], float]:
        """Returns argmax_{x in Omega_v} p^+(x) with deterministic lexicographical tie-breaking."""
        if not self.valuations or not self.is_ontologically_active:
            return None, 0.0
        # Sort by (-p_plus, -lower_prob, candidate_name) for canonical lexicographical tie-breaking
        ranked = sorted(
            self.node.candidates,
            key=lambda x: (
                -round(self.valuations[x].p_plus, 9),
                -round(self.lower_probs.get(x, 0.0), 9),
                str(x),
            ),
        )
        best = ranked[0]
        return best, self.valuations[best].p_plus

    def belnap_atom(self, tau_conflict: float = 0.25, tau_support: float = 0.60) -> BelnapAtom:
        """Classifies the node's aggregate epistemic state in FOUR = {N, T, F, B}."""
        if not self.is_ontologically_active:
            return BelnapAtom.FALSE
        c_max = self.max_conflict_mass()
        if c_max > tau_conflict or self.in_conflict_hull:
            return BelnapAtom.CONFLICT
        lead_x, lead_p_plus = self.leading_candidate()
        if lead_x is not None and lead_p_plus >= tau_support:
            return BelnapAtom.TRUE
        # Check if all candidates are strongly refuted
        if self.valuations and all(v.p_minus >= tau_support for v in self.valuations.values()):
            return BelnapAtom.FALSE
        return BelnapAtom.UNKNOWN


class CredalFactorDAG:
    """Conditioned Credal Factor Graph & Rooted Polytree/Junction-Tree Propagation Engine.

    Enforces:
    1. Context-Specific Independence (CSI): If parent assignments violate gamma_v, X_v -> bot.
    2. Spatial Frame Fixing: If parent anchor is unresolved (< 1 - delta), X_v remains in the
       vacuous credal simplex Delta_{Omega_v} where [P_lower(x), P_upper(x)] = [0, 1].
    3. Conformal Prediction Set Maintenance: C_alpha^v(psi) = {x : 1 - P_lower(x | psi) <= q_{1-alpha}^v}.
    4. Paraconsistent Convex-Hull Expansion under conflicting multimodal observations.
    """

    def __init__(
        self,
        nodes: List[SchemaFieldNode],
        anchor_confidence_delta: float = 0.20,
        tau_conflict: float = 0.25,
    ) -> None:
        self.nodes: Dict[str, SchemaFieldNode] = {n.field_id: n for n in nodes}
        self.anchor_confidence_delta = float(anchor_confidence_delta)
        self.tau_conflict = float(tau_conflict)

        # Build adjacency lists and compute topological order via Kahn's algorithm
        self.children_map: Dict[str, List[str]] = {n.field_id: [] for n in nodes}
        for n in nodes:
            for pid in n.parent_ids:
                if pid not in self.nodes:
                    raise ValueError(f"Parent node '{pid}' of '{n.field_id}' is not in the DAG.")
                self.children_map[pid].append(n.field_id)

        self.topological_order: List[str] = self._compute_kahn_topological_order()
        self.states: Dict[str, NodeCredalState] = {}
        self.reset()

    def _compute_kahn_topological_order(self) -> List[str]:
        in_degree: Dict[str, int] = {fid: len(node.parent_ids) for fid, node in self.nodes.items()}
        queue = deque(sorted([fid for fid, deg in in_degree.items() if deg == 0]))
        order: List[str] = []
        while queue:
            u = queue.popleft()
            order.append(u)
            for v in sorted(self.children_map[u]):
                in_degree[v] -= 1
                if in_degree[v] == 0:
                    queue.append(v)
        if len(order) != len(self.nodes):
            raise ValueError("SchemaFieldNode graph contains a directed cycle; must be a valid DAG.")
        return order

    def reset(self) -> None:
        """Initializes all nodes to N = (0, 0) and unanchored children to the vacuous simplex."""
        self.states.clear()
        for fid in self.topological_order:
            node = self.nodes[fid]
            is_root = len(node.parent_ids) == 0
            anchored = is_root or (not node.requires_spatial_anchor)
            valuations = {c: CandidateBelnapValuation(0.0, 0.0) for c in node.candidates}
            # In vacuous simplex Delta_{Omega_v}, P_lower = 0.0 and P_upper = 1.0 for every candidate
            lower_probs = {c: 0.0 for c in node.candidates}
            upper_probs = {c: 1.0 for c in node.candidates}
            self.states[fid] = NodeCredalState(
                node=node,
                valuations=valuations,
                lower_probs=lower_probs,
                upper_probs=upper_probs,
                posterior_precision=float(node.prior_precision),
                is_spatially_anchored=anchored,
                is_ontologically_active=True,
                refusal_probs={
                    SensingActionType.DOM_EXPAND: 0.02,
                    SensingActionType.IMAGE_CROP: 0.02,
                    SensingActionType.HUMAN_CLARIFY: 0.05,
                },
            )
        self.propagate_credal_bounds()

    def get_descendants(self, field_id: str) -> List[str]:
        """Returns all topological descendants desc(v) of field_id."""
        visited: Set[str] = set()
        queue = deque(self.children_map.get(field_id, []))
        result: List[str] = []
        while queue:
            curr = queue.popleft()
            if curr not in visited:
                visited.add(curr)
                result.append(curr)
                for nxt in self.children_map.get(curr, []):
                    if nxt not in visited:
                        queue.append(nxt)
        return result

    def get_ancestors(self, field_id: str) -> List[str]:
        """Returns all ancestors Anc(v) of field_id."""
        visited: Set[str] = set()
        queue = deque(self.nodes[field_id].parent_ids)
        result: List[str] = []
        while queue:
            curr = queue.popleft()
            if curr not in visited:
                visited.add(curr)
                result.append(curr)
                for p in self.nodes[curr].parent_ids:
                    if p not in visited:
                        queue.append(p)
        return result

    def parent_context_confidence(self, field_id: str) -> Tuple[float, bool]:
        """Computes lower probability P_lower(Pa(X_v) |= gamma_v | psi) and ontological activity.

        Returns:
            (lower_prob_unlocked, is_ontologically_active)
        """
        node = self.nodes[field_id]
        if not node.parent_ids:
            return 1.0, True

        min_parent_conf = 1.0
        for pid in node.parent_ids:
            p_state = self.states[pid]
            if not p_state.is_ontologically_active:
                return 0.0, False

            # If parent is in unresolved Belnap conflict, it cannot unlock spatial anchor safely
            if p_state.in_conflict_hull or p_state.max_conflict_mass() > self.tau_conflict:
                min_parent_conf = 0.0
                continue

            allowed_vals = node.activation_context.get(pid)
            if allowed_vals:
                # Sum of lower probabilities of allowed parent candidates
                active_lower = sum(p_state.lower_probs.get(val, 0.0) for val in allowed_vals)
                # Check if parent is resolved to a value outside allowed_vals
                lead_val, _ = p_state.leading_candidate()
                conformal_set = self.get_conformal_prediction_set(pid)
                if len(conformal_set) == 1 and conformal_set[0] not in allowed_vals:
                    return 0.0, False
                min_parent_conf = min(min_parent_conf, min(1.0, active_lower))
            else:
                # Requires any single parent anchor candidate to be resolved with confidence
                best_lower = max(p_state.lower_probs.values()) if p_state.lower_probs else 0.0
                min_parent_conf = min(min_parent_conf, best_lower)

        return min_parent_conf, True

    def propagate_credal_bounds(self) -> None:
        """Executes Phase 2 top-down and bottom-up credal interval and CSI gate propagation."""
        # Top-down pass: update CSI activity, spatial anchoring, and credal intervals [P_lower, P_upper]
        threshold = 1.0 - self.anchor_confidence_delta
        for fid in self.topological_order:
            state = self.states[fid]
            node = state.node
            parent_conf, is_active = self.parent_context_confidence(fid)
            state.is_ontologically_active = is_active

            if not is_active:
                # Node degenerates to X_v = bot
                state.is_spatially_anchored = False
                for c in node.candidates:
                    state.lower_probs[c] = 0.0
                    state.upper_probs[c] = 0.0
                continue

            if not node.parent_ids or not node.requires_spatial_anchor:
                state.is_spatially_anchored = True
            else:
                state.is_spatially_anchored = parent_conf >= threshold

            if not state.is_spatially_anchored and all(
                v.v_plus == 0.0 and v.v_minus == 0.0 for v in state.valuations.values()
            ):
                # Vacuum credal set Delta_{Omega_v}: [0, 1]
                for c in node.candidates:
                    state.lower_probs[c] = 0.0
                    state.upper_probs[c] = 1.0
                continue

            # Compute credal interval from Belnap support/refutation valuations
            self._update_node_credal_intervals(state)

    def _update_node_credal_intervals(self, state: NodeCredalState) -> None:
        """Computes [P_lower(x | psi), P_upper(x | psi)] from Belnap valuations and conflict hull."""
        candidates = state.node.candidates
        if state.in_conflict_hull and state.conflicting_candidates:
            # Section 4.2 Eq. 985: Credal Convex-Hull Expansion CH(K_1 U K_2)
            # Lower probability drops and upper probability rises for conflicting candidates,
            # so non-conformity score s_v(psi, x) = 1 - P_lower(x) or 1 - P_upper-weighted stays small
            # and C_alpha^v(psi) expands to contain all conflicting candidates.
            for c in candidates:
                val = state.valuations[c]
                if c in state.conflicting_candidates:
                    # Under CH(K_1 U K_2), each conflicting hypothesis has lower bound near 0
                    # and upper bound near 1, keeping it inside the conformal prediction set.
                    state.lower_probs[c] = max(0.05, 0.5 * val.p_plus)
                    state.upper_probs[c] = min(1.0, max(0.85, val.v_plus))
                else:
                    state.lower_probs[c] = max(0.0, val.p_plus * (1.0 - state.max_conflict_mass()))
                    state.upper_probs[c] = max(0.0, 1.0 - val.v_minus)
            return

        # Standard consistent credal interval induced by (p^+(x), p^-(x), g(x)):
        # Lower probability is bounded by undisputed support p^+(x) normalized against refuted alternatives;
        # Upper probability is bounded by plausibility 1 - p^-(x).
        plausibilities = {c: max(0.0, 1.0 - state.valuations[c].p_minus) for c in candidates}
        supports = {c: state.valuations[c].p_plus for c in candidates}
        total_plaus = sum(plausibilities.values())

        for c in candidates:
            other_plaus = total_plaus - plausibilities[c]
            # Lower probability increases both when c has direct support p^+(c) AND when alternatives are refuted
            refutation_boost = max(0.0, 1.0 - other_plaus) if len(candidates) > 1 else supports[c]
            p_low = max(supports[c], refutation_boost)
            p_up = min(1.0, plausibilities[c])
            if total_plaus > 0.0 and supports[c] > 0.0:
                # Normalize support relative to remaining plausible mass
                norm_support = supports[c] / max(1.0, supports[c] + other_plaus * (1.0 - supports[c]))
                p_low = max(p_low, norm_support)
            p_low = max(0.0, min(1.0, p_low))
            p_up = max(p_low, min(1.0, p_up))
            state.lower_probs[c] = p_low
            state.upper_probs[c] = p_up

    def get_conformal_prediction_set(self, field_id: str) -> List[str]:
        """Computes split-conformal prediction set C_alpha^v(psi) (Section 2.1 & 4.2).

        For a candidate x in Omega_v:
        - If the node is in a Belnap conflict hull CH(K_1 U K_2) for x, x is forcibly retained in
          C_alpha^v(psi) to preserve coverage under contradictory evidence (Section 4.2).
        - Otherwise, non-conformity score s_v(psi, x) = 1 - P_upper_plausibility_adjusted(x | psi)
          is compared against q_{1-alpha}^v.
        """
        state = self.states[field_id]
        if not state.is_ontologically_active:
            return []

        node = state.node
        q = node.conformal_quantile
        conformal_set: List[str] = []

        for c in node.candidates:
            if state.in_conflict_hull and c in state.conflicting_candidates:
                conformal_set.append(c)
                continue

            val = state.valuations[c]
            # Candidate is rejected from version space R_v(a, Phi(a)) when refutation / non-conformity > q_{1-alpha}^v
            # Specifically, non-conformity score s_v(psi, x) increases with refutation v^-(x) and rival support
            other_max_support = max(
                (state.valuations[o].p_plus for o in node.candidates if o != c),
                default=0.0,
            )
            non_conformity = max(val.p_minus, other_max_support * (1.0 - val.p_plus))
            if non_conformity <= q:
                conformal_set.append(c)

        # Conformal validity safeguard: never return an empty set for an active node
        if not conformal_set and node.candidates:
            lead_c, _ = state.leading_candidate()
            conformal_set = [lead_c] if lead_c is not None else [node.candidates[0]]

        return conformal_set

    def unlocked_nodes(self) -> Set[str]:
        """Returns V_unlocked(psi) = {v in V : P_lower(Pa(X_v) |= gamma_v | psi) >= 1 - delta} (Phase 2)."""
        unlocked: Set[str] = set()
        threshold = 1.0 - self.anchor_confidence_delta
        for fid in self.topological_order:
            state = self.states[fid]
            if not state.is_ontologically_active:
                continue
            parent_conf, _ = self.parent_context_confidence(fid)
            if not state.node.parent_ids or not state.node.requires_spatial_anchor or parent_conf >= threshold:
                unlocked.add(fid)
        return unlocked

    def apply_observation(
        self,
        action_id: str,
        action_type: SensingActionType,
        observation: SensorObservation,
    ) -> str:
        """Executes Phase 4 Paraconsistent Bilattice State Transition for observation O_t.

        Handles:
        - Scenario C (Refusal / NMAR O_t = N = (0,0)): identity join (+)_k (0,0), sets p_refuse(v, class(a)) = 1.0.
        - Scenario A/B (Consistent Informative O_t in {T, F}): knowledge join (+)_k and PSD precision update.
        - Scenario D (Sensor Conflict C_v(psi_t) > tau_conflict):
            - If observation.is_arbitration: applies prioritized belief revision o_rev to resolve conflict.
            - Otherwise: triggers Credal Convex-Hull Expansion CH(K_old U K_new) and expands C_alpha^v(psi_t).
        """
        fid = observation.field_id
        state = self.states[fid]
        state.executed_actions.append(action_id)

        # Scenario C: Refusal or NMAR abstention O_t = N = (0, 0)
        if observation.outcome_atom == BelnapAtom.UNKNOWN and not observation.candidate_support:
            for c in state.node.candidates:
                state.valuations[c] = state.valuations[c].knowledge_join(0.0, 0.0)
            state.refusal_probs[action_type] = 1.0
            self.propagate_credal_bounds()
            return f"REFUSAL_N_IDENTITY_JOIN(field={fid}, modality={action_type.value})"

        # Informative observation or arbitration
        if observation.is_arbitration and (state.in_conflict_hull or state.max_conflict_mass() > self.tau_conflict):
            # Apply prioritized belief revision operator o_rev (Section 4.2)
            for c in state.node.candidates:
                nu_p, nu_m = observation.candidate_support.get(c, (0.0, 0.0))
                state.valuations[c] = state.valuations[c].prioritized_revision(nu_p, nu_m, authority=0.98)
            state.in_conflict_hull = False
            state.conflicting_candidates.clear()
            if observation.precision_delta > 0.0:
                state.posterior_precision += float(observation.precision_delta)
            self.propagate_credal_bounds()
            return f"ARBITRATION_REVISION_RESOLVED(field={fid}, action={action_id})"

        # Standard knowledge join (+)_k across candidates
        previously_supported = {
            c for c, val in state.valuations.items() if val.v_plus >= 0.60 and val.v_minus <= 0.30
        }
        newly_supported = {
            c for c, (nu_p, _) in observation.candidate_support.items() if nu_p >= 0.60
        }

        for c in state.node.candidates:
            nu_p, nu_m = observation.candidate_support.get(c, (0.0, 0.0))
            state.valuations[c] = state.valuations[c].knowledge_join(nu_p, nu_m)

        # Check for inter-sensor conflict (either on the same candidate or disjoint singletons)
        disjoint_conflict = bool(previously_supported and newly_supported and previously_supported.isdisjoint(newly_supported))
        if disjoint_conflict:
            # Mutual exclusion onOmega_v induces negative evidence against the rival candidate
            all_rival = previously_supported.union(newly_supported)
            for c in all_rival:
                v_curr = state.valuations[c]
                state.valuations[c] = CandidateBelnapValuation(
                    v_plus=max(v_curr.v_plus, 0.85),
                    v_minus=max(v_curr.v_minus, 0.85),
                )

        c_max = state.max_conflict_mass()
        if c_max > self.tau_conflict or disjoint_conflict:
            state.in_conflict_hull = True
            for c, val in state.valuations.items():
                if val.conflict_mass > self.tau_conflict or c in previously_supported or c in newly_supported:
                    state.conflicting_candidates.add(c)
            if action_id not in state.conflicting_sources:
                state.conflicting_sources.append(action_id)
            self.propagate_credal_bounds()
            return f"BELNAP_CONFLICT_CONVEX_HULL_EXPANSION(field={fid}, C_v={c_max:.3f})"

        # Consistent observation -> additive PSD precision update (Condition V1)
        if observation.precision_delta > 0.0:
            state.posterior_precision += float(observation.precision_delta)
        state.is_spatially_anchored = True
        self.propagate_credal_bounds()
        return f"CONSISTENT_KNOWLEDGE_JOIN(field={fid}, action={action_id})"

    def compute_myopic_shannon_entropy(self, field_id: str, background_noise_dispersion: float = 1.5) -> float:
        """Computes unconditioned myopic Shannon entropy H(X_v) = H(X_v | X_u) + I(X_v; X_u) (Section 1.1).

        Demonstrates the Myopic Entropy Trap: unanchored detail fields with larger domain size |Omega_v|
        exhibit high marginal mixture entropy log(|Omega_v|) + background dispersion, misleading naive
        entropy heuristics into selecting unanchored leaf nodes before the root/anchor!
        """
        state = self.states[field_id]
        node = state.node
        n_cand = max(1, len(node.candidates))
        if state.node.domain_kind == FieldDomainKind.CONTINUOUS:
            # Differential entropy of Gaussian in R^{p_v} scales with dimension and log variance
            var = 1.0 / max(1e-6, state.posterior_precision)
            base_h = 0.5 * node.dimension * math.log(2.0 * math.pi * math.e * var)
            if not state.is_spatially_anchored:
                base_h += node.dimension * background_noise_dispersion
            return max(0.0, base_h)

        conformal_set = self.get_conformal_prediction_set(field_id)
        k = max(1, len(conformal_set))
        if k == 1 and state.is_spatially_anchored and not state.in_conflict_hull:
            return 0.0
        # Mixture entropy over unanchored spatial regions scales with log(|Omega_v|) + epistemic mixing I(X_v; X_u)
        local_h = math.log(float(k))
        if not state.is_spatially_anchored:
            return math.log(float(n_cand)) + background_noise_dispersion
        return local_h
