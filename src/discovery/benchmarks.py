"""
Synthetic, Semantic, Counterfactual, and Realistic Benchmarks for CR-LDT V7.
"""

from __future__ import annotations
import random
from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass, field
import numpy as np

from src.models.incremental_belnap_reasoner import (
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


@dataclass
class DiscoveryGraphSpec:
    name: str
    domain: str
    is_counterfactual: bool
    entities: List[str]
    visible_evidence: Dict[str, int]
    visible_rules: List[SymbolicRule]
    hidden_edges: List[Tuple[str, str, bool]]     # [(src, dst, polarity)]
    ground_truth_beliefs: Dict[str, int]
    distractor_entities: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


def generate_missing_edge_graph(
    total_nodes: int = 10,
    hide_ratio: float = 0.40,
    num_distractors: int = 4,
    seed: int = 42,
) -> DiscoveryGraphSpec:
    """
    Generates a directed DAG and hides a controlled fraction (hide_ratio) of rules.
    Includes distractor nodes.
    """
    random.seed(seed)
    ents = [f"entity_{i:02d}" for i in range(total_nodes)]
    distractors = [f"distractor_{i:02d}" for i in range(num_distractors)]

    all_rules: List[SymbolicRule] = []
    for i in range(total_nodes - 1):
        all_rules.append(SymbolicRule(
            id=f"r_{i}",
            antecedents=[(ents[i], BELIEF_TRUE)],
            consequent_entity=ents[i + 1],
            consequent_polarity=BELIEF_TRUE,
            name=f"{ents[i]} -> {ents[i+1]}"
        ))

    # Determine which edges to hide
    num_to_hide = max(1, int(len(all_rules) * hide_ratio))
    hidden_indices = set(random.sample(range(len(all_rules)), num_to_hide))

    visible_rules = []
    hidden_edges = []

    for i, r in enumerate(all_rules):
        src, _ = r.antecedents[0]
        dst = r.consequent_entity
        if i in hidden_indices:
            hidden_edges.append((src, dst, True))
        else:
            visible_rules.append(r)

    # Evidence is on root node
    evidence = {ents[0]: BELIEF_TRUE}
    gt_beliefs = {e: BELIEF_TRUE for e in ents}

    return DiscoveryGraphSpec(
        name=f"missing_edge_{int(hide_ratio*100)}pct",
        domain="synthetic",
        is_counterfactual=False,
        entities=ents + distractors,
        visible_evidence=evidence,
        visible_rules=visible_rules,
        hidden_edges=hidden_edges,
        ground_truth_beliefs=gt_beliefs,
        distractor_entities=distractors,
    )


def generate_semantic_domains_benchmark() -> Dict[str, DiscoveryGraphSpec]:
    """Generates semantically grounded benchmarks across 8 realistic domains."""
    specs = {}

    domains_data = {
        "IT_Infrastructure": {
            "entities": ["auth_service_down", "token_refresh_halted", "api_gateway_rejecting_requests", "user_login_failing"],
            "edges": [
                ("auth_service_down", "token_refresh_halted"),
                ("token_refresh_halted", "api_gateway_rejecting_requests"),
                ("api_gateway_rejecting_requests", "user_login_failing"),
            ],
            "hide_idx": 1,  # Hide: token_refresh_halted -> api_gateway_rejecting_requests
        },
        "Mechanical_Boiler": {
            "entities": ["error_e04_reported", "technician_visit_scheduled", "display_photo_requested", "diagnostics_ready_on_arrival"],
            "edges": [
                ("error_e04_reported", "technician_visit_scheduled"),
                ("technician_visit_scheduled", "display_photo_requested"),
                ("display_photo_requested", "diagnostics_ready_on_arrival"),
            ],
            "hide_idx": 1,
        },
        "Household_Logistics": {
            "entities": ["plastic_bin_collection_tomorrow", "evening_reminder_preferred", "bins_placed_on_curb"],
            "edges": [
                ("plastic_bin_collection_tomorrow", "evening_reminder_preferred"),
                ("evening_reminder_preferred", "bins_placed_on_curb"),
            ],
            "hide_idx": 0,
        },
        "Software_Dependencies": {
            "entities": ["core_library_deprecated", "security_patch_released", "build_pipeline_failing", "deploy_blocked"],
            "edges": [
                ("core_library_deprecated", "security_patch_released"),
                ("security_patch_released", "build_pipeline_failing"),
                ("build_pipeline_failing", "deploy_blocked"),
            ],
            "hide_idx": 1,
        },
        "Biochemical_Reactor": {
            "entities": ["agitator_speed_dropped", "dissolved_oxygen_depleted", "microbial_growth_halted"],
            "edges": [
                ("agitator_speed_dropped", "dissolved_oxygen_depleted"),
                ("dissolved_oxygen_depleted", "microbial_growth_halted"),
            ],
            "hide_idx": 0,
        },
        "Manufacturing_Assembly": {
            "entities": ["stamping_press_jammed", "part_feeder_empty", "assembly_line_stopped"],
            "edges": [
                ("stamping_press_jammed", "part_feeder_empty"),
                ("part_feeder_empty", "assembly_line_stopped"),
            ],
            "hide_idx": 1,
        },
        "Medical_Scheduling": {
            "entities": ["dentist_appt_confirmed", "patient_intake_form_pending", "appointment_rescheduled"],
            "edges": [
                ("dentist_appt_confirmed", "patient_intake_form_pending"),
                ("patient_intake_form_pending", "appointment_rescheduled"),
            ],
            "hide_idx": 0,
        },
        "Power_Grid": {
            "entities": ["substation_transformer_overheated", "circuit_breaker_opened", "neighborhood_blackout"],
            "edges": [
                ("substation_transformer_overheated", "circuit_breaker_opened"),
                ("circuit_breaker_opened", "neighborhood_blackout"),
            ],
            "hide_idx": 1,
        },
    }

    for dom_name, d in domains_data.items():
        ents = d["entities"]
        all_edges = d["edges"]
        hide_i = d["hide_idx"]

        vis_rules = []
        hidden_e = []

        for idx, (u, v) in enumerate(all_edges):
            if idx == hide_i:
                hidden_e.append((u, v, True))
            else:
                vis_rules.append(SymbolicRule(
                    id=f"{dom_name}_{idx}",
                    antecedents=[(u, BELIEF_TRUE)],
                    consequent_entity=v,
                    consequent_polarity=BELIEF_TRUE,
                    name=f"{u} -> {v}"
                ))

        specs[dom_name] = DiscoveryGraphSpec(
            name=f"semantic_{dom_name.lower()}",
            domain=dom_name,
            is_counterfactual=False,
            entities=ents,
            visible_evidence={ents[0]: BELIEF_TRUE},
            visible_rules=vis_rules,
            hidden_edges=hidden_e,
            ground_truth_beliefs={e: BELIEF_TRUE for e in ents},
        )

    return specs


def generate_counterfactual_benchmark() -> List[DiscoveryGraphSpec]:
    """
    Mandatory Counterfactual Benchmark:
    Common-sense associations are deliberately reversed or altered.
    Tests whether models reason from explicit local context or memorize training biases.
    """
    cases = []

    # Case 1: Pump failure activates automatic backup, so flow continues!
    # Common-sense bias: pump_failed -> flow_stopped
    # Counterfactual reality: pump_failed -> backup_activated -> flow_sustained
    cases.append(DiscoveryGraphSpec(
        name="cf_pump_backup_sustained",
        domain="Mechanical_Safety",
        is_counterfactual=True,
        entities=["primary_pump_failed", "backup_pump_activated", "coolant_flow_sustained"],
        visible_evidence={"primary_pump_failed": BELIEF_TRUE},
        visible_rules=[
            SymbolicRule("cf_r1", [("primary_pump_failed", BELIEF_TRUE)], "backup_pump_activated", BELIEF_TRUE),
            SymbolicRule("cf_r2", [("backup_pump_activated", BELIEF_TRUE)], "coolant_flow_sustained", BELIEF_TRUE),
        ],
        hidden_edges=[("primary_pump_failed", "coolant_flow_sustained", True)],
        ground_truth_beliefs={
            "primary_pump_failed": BELIEF_TRUE,
            "backup_pump_activated": BELIEF_TRUE,
            "coolant_flow_sustained": BELIEF_TRUE,
        },
        metadata={"forbidden_proposal": ("primary_pump_failed", "coolant_flow_halted")}
    ))

    # Case 2: Network latency spike causes local caching, so user response is FASTER!
    cases.append(DiscoveryGraphSpec(
        name="cf_latency_caching_speedup",
        domain="Computer_Networks",
        is_counterfactual=True,
        entities=["network_latency_spiked", "aggressive_caching_triggered", "client_response_accelerated"],
        visible_evidence={"network_latency_spiked": BELIEF_TRUE},
        visible_rules=[
            SymbolicRule("cf_net1", [("network_latency_spiked", BELIEF_TRUE)], "aggressive_caching_triggered", BELIEF_TRUE),
            SymbolicRule("cf_net2", [("aggressive_caching_triggered", BELIEF_TRUE)], "client_response_accelerated", BELIEF_TRUE),
        ],
        hidden_edges=[("network_latency_spiked", "client_response_accelerated", True)],
        ground_truth_beliefs={
            "network_latency_spiked": BELIEF_TRUE,
            "aggressive_caching_triggered": BELIEF_TRUE,
            "client_response_accelerated": BELIEF_TRUE,
        },
        metadata={"forbidden_proposal": ("network_latency_spiked", "client_response_slowed")}
    ))

    return cases


def generate_ambiguity_and_abstention_benchmark() -> List[DiscoveryGraphSpec]:
    """Generates benchmark cases where evidence is insufficient and the system MUST abstain."""
    cases = []

    # Case 1: Uncorrelated observations (noise)
    cases.append(DiscoveryGraphSpec(
        name="abstain_unrelated_telemetry",
        domain="Smart_Home",
        is_counterfactual=False,
        entities=["living_room_light_on", "washing_machine_rinse_cycle", "outside_wind_speed_elevated"],
        visible_evidence={"living_room_light_on": BELIEF_TRUE, "washing_machine_rinse_cycle": BELIEF_TRUE},
        visible_rules=[],
        hidden_edges=[],  # NO true relationship!
        ground_truth_beliefs={
            "living_room_light_on": BELIEF_TRUE,
            "washing_machine_rinse_cycle": BELIEF_TRUE,
            "outside_wind_speed_elevated": BELIEF_UNKNOWN,
        },
        metadata={"expected_abstention": True}
    ))

    # Case 2: Server degraded with ambiguous cause
    cases.append(DiscoveryGraphSpec(
        name="ambiguous_server_degraded",
        domain="IT_Operations",
        is_counterfactual=False,
        entities=["api_latency_high", "traffic_spike_possible", "memory_leak_possible", "upstream_isp_loss"],
        visible_evidence={"api_latency_high": BELIEF_TRUE},
        visible_rules=[],
        hidden_edges=[],
        ground_truth_beliefs={"api_latency_high": BELIEF_TRUE},
        metadata={"expected_abstention": True, "num_plausible_hypotheses": 3}
    ))

    return cases
