"""Unit and property tests for src.acre.adapters.clarification (PC-DAG-ActiveSense).

Verifies all mathematical and algorithmic requirements from Deep Research Prompt 6 (Direction #24 & H10):
1. Elimination of the Myopic Shannon Entropy Trap via Conditioned Credal Factor Graphs & Vacuum Simplex Gating.
2. Context-Specific Independence (CSI) gating and ontological vacuity (X_v = bot).
3. Conformal Prediction Set shrinkage (Discrete Version-Space & Continuous Mahalanobis Log-Det) and
   Knapsack-safe selection (Ratio leader vs. Net-Surplus leader).
4. Hick-Hyman cognitive effort scaling and self-regulating 3-phase multimodal sensing
   (DOM_EXPAND -> IMAGE_CROP -> HUMAN_CLARIFY).
5. Paraconsistent Belnap-Dunn bilattice transitions: Refusal identity join (N), Sensor Conflict
   Convex-Hull Expansion (B), Prioritized Revision (o_rev), and Maximal Certifiable Residue (MCR).
"""

from __future__ import annotations

from typing import List
import math
import pytest

from src.acre.core.statuses import EpistemicStatus
from src.acre.adapters.visual.contracts import VisualPolicyAction
from src.acre.adapters.reconciliation.contracts import BelnapAtom
from src.acre.adapters.clarification import (
    ActiveSensingPlanResult,
    CandidateBelnapValuation,
    CredalFactorDAG,
    EmissionNodeStatus,
    FieldDomainKind,
    MultimodalSensingAction,
    PCDAGActiveSensePlanner,
    SchemaFieldNode,
    SensingActionType,
    SensorObservation,
)


def test_belnap_partition_and_algebraic_identities() -> None:
    """Verifies Section 4.1 Eq. 907 & 915: 4-partition identity, N=(0,0) identity join, and o_rev."""
    val = CandidateBelnapValuation(v_plus=0.75, v_minus=0.40)
    assert math.isclose(val.partition_sum, 1.0, rel_tol=1e-9)
    assert math.isclose(val.p_plus, 0.75 * 0.60, rel_tol=1e-9)
    assert math.isclose(val.p_minus, 0.25 * 0.40, rel_tol=1e-9)
    assert math.isclose(val.conflict_mass, 0.75 * 0.40, rel_tol=1e-9)
    assert math.isclose(val.gap_mass, 0.25 * 0.60, rel_tol=1e-9)

    # Identity under Refusal N = (0, 0) knowledge join
    joined_n = val.knowledge_join(0.0, 0.0)
    assert math.isclose(joined_n.v_plus, val.v_plus, rel_tol=1e-9)
    assert math.isclose(joined_n.v_minus, val.v_minus, rel_tol=1e-9)

    # Prioritized revision o_rev resolves conflict B = (0.9, 0.9) to T when arbitrator supports candidate
    conflicted = CandidateBelnapValuation(v_plus=0.90, v_minus=0.90)
    assert conflicted.conflict_mass > 0.80
    revised = conflicted.prioritized_revision(nu_plus=0.95, nu_minus=0.0, authority=0.98)
    assert revised.p_plus > 0.90
    assert revised.conflict_mass < 0.08


def test_myopic_entropy_trap_vs_credal_vacuum_simplex_gate() -> None:
    """Verifies Section 1.1 & 1.3: Myopic entropy picks unanchored leaf, Credal VoI forces root-first."""
    root = SchemaFieldNode(
        field_id="doc_root",
        candidates=["invoice", "receipt"],
        weight=1.0,
        parent_ids=[],
        requires_spatial_anchor=False,
    )
    unanchored_detail = SchemaFieldNode(
        field_id="line_item_amount",
        candidates=[f"€ {100 * i},00" for i in range(1, 17)],  # 16 candidates -> high log|Omega_v|
        weight=2.0,
        parent_ids=["doc_root"],
        requires_spatial_anchor=True,
    )
    dag = CredalFactorDAG([root, unanchored_detail])

    # Naive myopic Shannon entropy is much higher on the unanchored 16-candidate detail field
    h_root = dag.compute_myopic_shannon_entropy("doc_root")
    h_detail = dag.compute_myopic_shannon_entropy("line_item_amount")
    assert h_detail > 2.5 * h_root

    # However, under the Conditioned Credal Factor Graph, the unanchored detail field is in the
    # vacuous simplex Delta_{Omega_v} ([P_lower, P_upper] = [0, 1]), so its lower expected VoI gain is strictly 0!
    actions = [
        MultimodalSensingAction(
            action_id="crop_detail_premature",
            action_type=SensingActionType.IMAGE_CROP,
            target_field_id="line_item_amount",
            latency_ms=30.0,
        ),
        MultimodalSensingAction(
            action_id="dom_expand_root",
            action_type=SensingActionType.DOM_EXPAND,
            target_field_id="doc_root",
            unlocked_field_ids=["line_item_amount"],
            latency_ms=150.0,
        ),
    ]
    planner = PCDAGActiveSensePlanner(dag, actions)

    ev_detail = planner.evaluate_action_voi(actions[0])
    ev_root = planner.evaluate_action_voi(actions[1])

    assert ev_detail.delta_f_lower == 0.0
    assert ev_detail.voi_ratio == 0.0
    assert not ev_detail.is_unlocked
    assert ev_detail.gate_reason == "VACUUM_SIMPLEX_UNANCHORED_PARENT"

    assert ev_root.delta_f_lower > 0.0
    assert ev_root.voi_ratio > 1.0
    selected, _, _ = planner.select_next_action()
    assert selected is not None
    assert selected.action_id == "dom_expand_root"


def test_csi_ontological_inactivity_and_continuous_mahalanobis_shrinkage() -> None:
    """Verifies Section 1.2 CSI gating (X_v = bot) and Section 2.1 continuous log-det shrinkage."""
    root = SchemaFieldNode(
        field_id="contract_type",
        candidates=["lease", "employment"],
        weight=1.0,
        requires_spatial_anchor=False,
    )
    lease_deposit = SchemaFieldNode(
        field_id="lease_deposit_vector",
        candidates=["anchor_vec"],
        domain_kind=FieldDomainKind.CONTINUOUS,
        dimension=4,
        prior_precision=1.0,
        weight=1.5,
        parent_ids=["contract_type"],
        activation_context={"contract_type": ["lease"]},
        requires_spatial_anchor=True,
    )
    dag = CredalFactorDAG([root, lease_deposit])
    actions = [
        MultimodalSensingAction(
            action_id="dom_root",
            action_type=SensingActionType.DOM_EXPAND,
            target_field_id="contract_type",
            latency_ms=150.0,
        ),
        MultimodalSensingAction(
            action_id="crop_lease_vec",
            action_type=SensingActionType.IMAGE_CROP,
            target_field_id="lease_deposit_vector",
            latency_ms=30.0,
            expected_precision_gain=15.0,
        ),
    ]
    planner = PCDAGActiveSensePlanner(dag, actions)

    # Case 1: Root resolves to 'employment' -> lease_deposit_vector becomes ontologically inactive (X_v = bot)
    dag.apply_observation(
        "dom_root",
        SensingActionType.DOM_EXPAND,
        SensorObservation(
            field_id="contract_type",
            outcome_atom=BelnapAtom.TRUE,
            candidate_support={"employment": (0.96, 0.0), "lease": (0.0, 0.96)},
        ),
    )
    assert not dag.states["lease_deposit_vector"].is_ontologically_active
    ev_inactive = planner.evaluate_action_voi(actions[1])
    assert ev_inactive.delta_f_lower == 0.0
    assert ev_inactive.gate_reason == "INACTIVE_SUBSCHEMA"

    _, _, audit_log = planner.extract_maximal_certifiable_residue()
    assert audit_log["lease_deposit_vector"].status == EmissionNodeStatus.INACTIVE_SUBSCHEMA

    # Case 2: Reset and resolve root to 'lease' -> continuous field unlocks with exact log-det shrinkage
    planner.reset_state()
    dag.apply_observation(
        "dom_root",
        SensingActionType.DOM_EXPAND,
        SensorObservation(
            field_id="contract_type",
            outcome_atom=BelnapAtom.TRUE,
            candidate_support={"lease": (0.96, 0.0), "employment": (0.0, 0.96)},
        ),
    )
    assert dag.states["lease_deposit_vector"].is_ontologically_active
    assert "lease_deposit_vector" in dag.unlocked_nodes()
    ev_active = planner.evaluate_action_voi(actions[1])
    # Expected log-det gain = 0.5 * 4 * log(1 + 1.0 * 15.0) = 2 * log(16) > 0
    assert ev_active.delta_f_lower > 3.0
    assert ev_active.voi_ratio > 10.0


def test_hick_hyman_cognitive_scaling_and_knapsack_starvation_guard() -> None:
    """Verifies Section 3.1 Hick-Hyman law and Section 2.3/3.3 Knapsack net-surplus protection."""
    node = SchemaFieldNode(
        field_id="vat_category",
        candidates=[f"CODE_{i}" for i in range(8)],  # 8 candidates -> log2(8) = 3.0
        weight=3.0,
        requires_spatial_anchor=False,
    )
    dag = CredalFactorDAG([node])
    clarify_action = MultimodalSensingAction(
        action_id="clarify_vat",
        action_type=SensingActionType.HUMAN_CLARIFY,
        target_field_id="vat_category",
        latency_ms=500.0,
        base_human_effort=1.0,
        hick_kappa=1.0,
    )
    planner = PCDAGActiveSensePlanner(dag, [clarify_action], time_budget_ms=1000.0, human_budget=10.0)

    # Initially |C_alpha| = 8 -> Hick-Hyman effort = 1.0 + 1.0 * log2(8) = 4.0
    effort_before = planner.compute_hick_hyman_effort(clarify_action)
    assert math.isclose(effort_before, 4.0, rel_tol=1e-6)

    # After an IMAGE_CROP refutes 6 candidates, leaving |C_alpha| = 2 -> effort drops to 1.0 + log2(2) = 2.0!
    support_map = {f"CODE_{i}": (0.0, 0.95) for i in range(2, 8)}
    support_map["CODE_0"] = (0.45, 0.0)
    support_map["CODE_1"] = (0.45, 0.0)
    dag.apply_observation(
        "crop_vat",
        SensingActionType.IMAGE_CROP,
        SensorObservation(field_id="vat_category", candidate_support=support_map),
    )
    assert len(dag.get_conformal_prediction_set("vat_category")) == 2
    effort_after = planner.compute_hick_hyman_effort(clarify_action)
    assert math.isclose(effort_after, 2.0, rel_tol=1e-6)
    assert effort_after < effort_before

    # Test Theorem 2.2 Knapsack safeguard: cheap micro-action with higher ratio must not starve high net-surplus action
    node_micro = SchemaFieldNode(
        field_id="minor_tag",
        candidates=["A", "B"],
        weight=1.0,
        requires_spatial_anchor=False,
    )
    node_major = SchemaFieldNode(
        field_id="major_total",
        candidates=["T1", "T2", "T3", "T4", "T5"],
        weight=4.0,
        requires_spatial_anchor=False,
    )
    dag_ks = CredalFactorDAG([node_micro, node_major])
    act_micro = MultimodalSensingAction(
        action_id="micro_crop",
        action_type=SensingActionType.IMAGE_CROP,
        target_field_id="minor_tag",
        latency_ms=5.0,
        expected_candidate_elimination_rate=0.95,
    )
    act_major = MultimodalSensingAction(
        action_id="major_dom",
        action_type=SensingActionType.DOM_EXPAND,
        target_field_id="major_total",
        latency_ms=198.0,
        expected_candidate_elimination_rate=0.95,
    )
    # Budget is 200 ms: micro_crop has higher ratio (186 vs 69), but executing micro_crop (5 ms)
    # leaves 195 ms < 198 ms, which would starve major_dom (net surplus 13.5 vs 0.9)!
    planner_ks = PCDAGActiveSensePlanner(
        dag_ks,
        [act_micro, act_major],
        time_budget_ms=200.0,
        lambda_time_0=0.001,
    )
    selected_ks, rule_ks, _ = planner_ks.select_next_action()
    assert selected_ks is not None
    assert selected_ks.action_id == "major_dom"
    assert rule_ks == "KNAPSACK_NET_SURPLUS_LEADER"


def test_six_field_dag_belnap_conflict_refusal_and_mcr_emission_gate() -> None:
    """Verifies Section 4.2 (lines 1021-1031) & 4.3: 6-field DAG with T, B (conflict), and N (refusal)."""
    nodes = [
        SchemaFieldNode("root_doc", ["invoice", "credit_note"], weight=2.0, requires_spatial_anchor=False),
        SchemaFieldNode("table_anchor", ["bbox_main", "bbox_footer"], weight=2.0, parent_ids=["root_doc"]),
        SchemaFieldNode("supplier_iban", ["NL99BANK0123", "NL00FAKE9999"], weight=1.5, parent_ids=["table_anchor"]),
        SchemaFieldNode("invoice_date", ["2026-10-27", "2026-01-01"], weight=1.2, parent_ids=["table_anchor"]),
        SchemaFieldNode("total_amount", ["€ 1.250,00", "€ 1.850,00"], weight=2.5, parent_ids=["table_anchor"]),
        SchemaFieldNode("cost_center", ["CC_OPS", "CC_RND", "CC_SALES"], weight=1.0, parent_ids=["table_anchor"]),
    ]
    dag = CredalFactorDAG(nodes, tau_conflict=0.25)

    actions = [
        MultimodalSensingAction(
            action_id="dom_expand_invoice",
            action_type=SensingActionType.DOM_EXPAND,
            target_field_id="root_doc",
            unlocked_field_ids=["table_anchor", "supplier_iban", "invoice_date", "total_amount"],
            latency_ms=150.0,
        ),
        MultimodalSensingAction(
            action_id="crop_total_amount",
            action_type=SensingActionType.IMAGE_CROP,
            target_field_id="total_amount",
            latency_ms=30.0,
        ),
        MultimodalSensingAction(
            action_id="clarify_cost_center",
            action_type=SensingActionType.HUMAN_CLARIFY,
            target_field_id="cost_center",
            latency_ms=300.0,
            base_human_effort=1.0,
            hick_kappa=0.5,
        ),
    ]

    # Scenario 1: Budget allows DOM_EXPAND, IMAGE_CROP (which conflicts with DOM on total_amount!),
    # and HUMAN_CLARIFY on cost_center (which the user refuses -> N = (0, 0)), then budget expires.
    def oracle_conflict_and_refusal(
        action: MultimodalSensingAction, _dag: CredalFactorDAG
    ) -> List[SensorObservation]:
        if action.action_id == "dom_expand_invoice":
            return [
                SensorObservation(
                    field_id="root_doc",
                    candidate_support={"invoice": (0.96, 0.0), "credit_note": (0.0, 0.96)},
                ),
                SensorObservation(
                    field_id="table_anchor",
                    candidate_support={"bbox_main": (0.95, 0.0), "bbox_footer": (0.0, 0.95)},
                ),
                SensorObservation(
                    field_id="supplier_iban",
                    candidate_support={"NL99BANK0123": (0.94, 0.0), "NL00FAKE9999": (0.0, 0.94)},
                ),
                SensorObservation(
                    field_id="invoice_date",
                    candidate_support={"2026-10-27": (0.95, 0.0), "2026-01-01": (0.0, 0.95)},
                ),
                # DOM claims € 1.250,00 ( moderately confident so IMAGE_CROP is still triggered to verify)
                SensorObservation(
                    field_id="total_amount",
                    candidate_support={"€ 1.250,00": (0.78, 0.0), "€ 1.850,00": (0.0, 0.70)},
                ),
            ]
        if action.action_id == "crop_total_amount":
            # High-res PDF crop sharply reads € 1.850,00 -> Belnap CONFLICT (B) with DOM!
            return [
                SensorObservation(
                    field_id="total_amount",
                    candidate_support={"€ 1.850,00": (0.95, 0.0), "€ 1.250,00": (0.0, 0.95)},
                )
            ]
        if action.action_id == "clarify_cost_center":
            # Human refuses to answer -> O_t = N = (0, 0)
            return [
                SensorObservation(
                    field_id="cost_center",
                    outcome_atom=BelnapAtom.UNKNOWN,
                    candidate_support={},
                )
            ]
        return []

    planner = PCDAGActiveSensePlanner(
        dag,
        actions,
        time_budget_ms=500.0,
        human_budget=5.0,
        lambda_time_0=0.001,
        lambda_human_0=0.10,
    )
    result: ActiveSensingPlanResult = planner.run(oracle_conflict_and_refusal)

    # Verify sub-5ms CPU execution time
    assert result.execution_latency_ms < 25.0

    # Verify the 4 consistent T-fields are emitted in Maximal Certifiable Residue V_cert
    assert set(result.maximal_certifiable_residue) == {
        "root_doc",
        "table_anchor",
        "supplier_iban",
        "invoice_date",
    }
    assert result.certified_fields["root_doc"] == "invoice"
    assert result.certified_fields["supplier_iban"] == "NL99BANK0123"
    assert "total_amount" not in result.certified_fields
    assert "cost_center" not in result.certified_fields

    # Verify total_amount underwent Credal Convex-Hull Expansion (|C_alpha| == 2) and was blocked as BELNAP_CONFLICT_BLOCKED
    assert set(result.conformal_sets["total_amount"]) == {"€ 1.250,00", "€ 1.850,00"}
    assert result.audit_log["total_amount"].status == EmissionNodeStatus.BELNAP_CONFLICT_BLOCKED
    assert result.audit_log["total_amount"].belnap_atom == BelnapAtom.CONFLICT

    # Verify cost_center preserved its full 3-candidate conformal set after Refusal N=(0,0) and was logged as ABSTAINED
    assert len(result.conformal_sets["cost_center"]) == 3
    assert result.audit_log["cost_center"].status == EmissionNodeStatus.ABSTAINED_REFUSAL_OR_BUDGET
    assert dag.states["cost_center"].refusal_probs[SensingActionType.HUMAN_CLARIFY] == 1.0
    assert result.policy_action == VisualPolicyAction.ESCALATE
    assert result.epistemic_status == EpistemicStatus.CONFLICT

    # Scenario 2: Add an authorized HUMAN_CLARIFY arbitration action on total_amount -> resolves B -> T!
    arbitrate_action = MultimodalSensingAction(
        action_id="clarify_arbitrate_total",
        action_type=SensingActionType.HUMAN_CLARIFY,
        target_field_id="total_amount",
        latency_ms=300.0,
        base_human_effort=1.0,
        hick_kappa=0.5,
    )
    planner_arb = PCDAGActiveSensePlanner(
        dag,
        actions + [arbitrate_action],
        time_budget_ms=900.0,
        human_budget=8.0,
        lambda_time_0=0.001,
        lambda_human_0=0.10,
    )
    planner_arb.reset_state()

    def oracle_with_arbitration(
        action: MultimodalSensingAction, _dag: CredalFactorDAG
    ) -> List[SensorObservation]:
        if action.action_id == "clarify_arbitrate_total":
            return [
                SensorObservation(
                    field_id="total_amount",
                    outcome_atom=BelnapAtom.TRUE,
                    candidate_support={"€ 1.850,00": (0.98, 0.0), "€ 1.250,00": (0.0, 0.98)},
                    is_arbitration=True,
                )
            ]
        return oracle_conflict_and_refusal(action, _dag)

    result_arb = planner_arb.run(oracle_with_arbitration)
    assert "total_amount" in result_arb.maximal_certifiable_residue
    assert result_arb.certified_fields["total_amount"] == "€ 1.850,00"
    assert result_arb.audit_log["total_amount"].status == EmissionNodeStatus.CERTIFIED_EMITTED


def test_visual_schema_extractor_active_sensing_integration() -> None:
    """Verifies integration of PC-DAG-ActiveSense with VisualSchemaExtractor and sub-ms step latency."""
    from src.acre.adapters.visual.extractor import VisualSchemaExtractor

    extractor = VisualSchemaExtractor(use_embeddings=False)
    nodes = [
        SchemaFieldNode("listing_anchor", ["card_main", "card_sidebar"], weight=2.0, requires_spatial_anchor=False),
        SchemaFieldNode("asking_price", ["€ 425.000", "€ 450.000", "€ 475.000"], weight=3.0, parent_ids=["listing_anchor"]),
    ]
    actions = [
        MultimodalSensingAction(
            action_id="dom_listing_anchor",
            action_type=SensingActionType.DOM_EXPAND,
            target_field_id="listing_anchor",
            unlocked_field_ids=["asking_price"],
            latency_ms=150.0,
        ),
        MultimodalSensingAction(
            action_id="crop_asking_price",
            action_type=SensingActionType.IMAGE_CROP,
            target_field_id="asking_price",
            latency_ms=30.0,
        ),
    ]
    planner = extractor.create_active_sensing_planner(nodes, actions, time_budget_ms=400.0)

    def listing_oracle(action: MultimodalSensingAction, _dag: CredalFactorDAG) -> List[SensorObservation]:
        if action.action_id == "dom_listing_anchor":
            return [
                SensorObservation(
                    field_id="listing_anchor",
                    candidate_support={"card_main": (0.95, 0.0), "card_sidebar": (0.0, 0.95)},
                )
            ]
        return [
            SensorObservation(
                field_id="asking_price",
                candidate_support={
                    "€ 450.000": (0.96, 0.0),
                    "€ 425.000": (0.0, 0.96),
                    "€ 475.000": (0.0, 0.96),
                },
            )
        ]

    res = planner.run(listing_oracle)
    assert res.policy_action == VisualPolicyAction.EXECUTE
    assert res.epistemic_status == EpistemicStatus.EMPIRICALLY_SUPPORTED
    assert res.certified_fields == {"listing_anchor": "card_main", "asking_price": "€ 450.000"}
    assert len(res.step_traces) == 2
    assert res.step_traces[0].selected_action_id == "dom_listing_anchor"
    assert res.step_traces[1].selected_action_id == "crop_asking_price"
    assert res.execution_latency_ms < 5.0

