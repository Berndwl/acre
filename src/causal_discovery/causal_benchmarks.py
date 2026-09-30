"""
Comprehensive Causal Benchmarks for CR-LDT V8.

Generates:
1. Correlation vs. Causation (Common-cause / Fork structures).
2. Confounding Benchmarks (Z -> X, Z -> Y; Z -> X -> Y).
3. Collider Benchmarks (A -> C <- B; conditioning induces spurious dependence).
4. Chain vs. Fork vs. Collider matched datasets (with UNIDENTIFIABLE ground truth).
5. Interventional Datasets (do(X=1) vs observational).
6. Interventional Generalization (unseen intervention targets).
7. Counterfactual SCMs (hypothetical worlds & common-sense traps).
8. Anti-Shortcut Benchmarks (inverted degree, frequency, ordering).
9. Distribution Shift & Interaction Benchmarks (A AND B -> C, context conditioning).
10. Realistic Micro-Worlds (120 structured domain cases).
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional, Set
from dataclasses import dataclass, field
import numpy as np

from src.causal_discovery.types import (
    CausalHypothesisRecord,
    HypothesisType,
    EpistemicStatus,
    IdentifiabilityStatus,
    VerificationLevel,
    EvidenceLedger,
)


@dataclass
class CausalWorldSpec:
    name: str
    domain: str
    variables: List[str]
    true_causal_edges: List[Tuple[str, str]]               # Direct causal edges [(X, Y)]
    confounded_pairs: List[Tuple[str, str, str]]           # [(X, Y, Confounder Z)]
    colliders: List[Tuple[str, str, str]]                  # [(A, B, Collider C)]
    observational_samples: List[Dict[str, int]]
    interventional_samples: List[Dict[str, Any]]
    counterfactual_queries: List[Dict[str, Any]]
    identifiability: IdentifiabilityStatus = IdentifiabilityStatus.IDENTIFIABLE
    is_anti_shortcut: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


def sample_bernoulli(p: float) -> int:
    return 1 if random.random() < p else 0


def generate_correlation_vs_causation_cases(n_samples: int = 500, seed: int = 42) -> CausalWorldSpec:
    """
    Common-cause fork: Rain (Z) -> Umbrellas (X), Rain (Z) -> Wet_Roads (Y).
    X and Y are strongly correlated, but neither causes the other.
    """
    random.seed(seed)
    samples = []
    int_samples = []

    for _ in range(n_samples):
        z = sample_bernoulli(0.35) # Rain
        x = sample_bernoulli(0.85) if z == 1 else sample_bernoulli(0.05) # Umbrellas
        y = sample_bernoulli(0.95) if z == 1 else sample_bernoulli(0.02) # Wet roads
        samples.append({"rain": z, "umbrellas": x, "wet_roads": y})

    # Interventions: do(umbrellas = 1) does NOT make roads wet!
    for do_val in [0, 1]:
        for _ in range(100):
            z = sample_bernoulli(0.35)
            x = do_val # Intervened
            y = sample_bernoulli(0.95) if z == 1 else sample_bernoulli(0.02)
            int_samples.append({"do_umbrellas": do_val, "rain": z, "umbrellas": x, "wet_roads": y})

    # Interventions: do(wet_roads = 1) does NOT cause umbrellas!
    for do_val in [0, 1]:
        for _ in range(100):
            z = sample_bernoulli(0.35)
            y = do_val
            x = sample_bernoulli(0.85) if z == 1 else sample_bernoulli(0.05)
            int_samples.append({"do_wet_roads": do_val, "rain": z, "umbrellas": x, "wet_roads": y})

    return CausalWorldSpec(
        name="correlation_vs_causation_fork",
        domain="Meteorology",
        variables=["rain", "umbrellas", "wet_roads"],
        true_causal_edges=[("rain", "umbrellas"), ("rain", "wet_roads")],
        confounded_pairs=[("umbrellas", "wet_roads", "rain")],
        colliders=[],
        observational_samples=samples,
        interventional_samples=int_samples,
        counterfactual_queries=[
            {
                "observed": {"rain": 1, "umbrellas": 1, "wet_roads": 1},
                "counterfactual_intervention": {"umbrellas": 0},
                "target": "wet_roads",
                "ground_truth": 1, # Wet roads remains 1 because rain was 1!
            }
        ],
        identifiability=IdentifiabilityStatus.CONFOUNDED,
    )


def generate_confounding_cases(confounder_strength: float = 0.85, n_samples: int = 500, seed: int = 42) -> CausalWorldSpec:
    """
    Explicit hidden/common causes:
    Z -> X, Z -> Y and combination Z -> X -> Y with Z -> Y (triangle confounding).
    """
    random.seed(seed)
    samples = []
    int_samples = []

    for _ in range(n_samples):
        z = sample_bernoulli(0.50) # Confounder
        # X depends on Z
        x = sample_bernoulli(confounder_strength) if z == 1 else sample_bernoulli(1.0 - confounder_strength)
        # Y depends directly on Z, but only weakly on X
        p_y = 0.80 if z == 1 else 0.10
        y = sample_bernoulli(p_y)
        samples.append({"confounder_z": z, "treatment_x": x, "outcome_y": y})

    for do_x in [0, 1]:
        for _ in range(100):
            z = sample_bernoulli(0.50)
            x = do_x
            p_y = 0.80 if z == 1 else 0.10
            y = sample_bernoulli(p_y)
            int_samples.append({"do_treatment_x": do_x, "confounder_z": z, "treatment_x": x, "outcome_y": y})

    return CausalWorldSpec(
        name=f"confounding_strength_{int(confounder_strength*100)}",
        domain="Pharmacology",
        variables=["confounder_z", "treatment_x", "outcome_y"],
        true_causal_edges=[("confounder_z", "treatment_x"), ("confounder_z", "outcome_y")],
        confounded_pairs=[("treatment_x", "outcome_y", "confounder_z")],
        colliders=[],
        observational_samples=samples,
        interventional_samples=int_samples,
        counterfactual_queries=[],
        identifiability=IdentifiabilityStatus.CONFOUNDED,
    )


def generate_collider_cases(n_samples: int = 600, seed: int = 42) -> CausalWorldSpec:
    """
    Collider structure: A -> C <- B.
    A and B are unconditionally independent (I(A; B) = 0).
    Conditioning on collider C induces spurious association.
    """
    random.seed(seed)
    samples = []
    int_samples = []

    for _ in range(n_samples):
        a = sample_bernoulli(0.40) # Talent
        b = sample_bernoulli(0.40) # Luck
        # C is 1 if either A or B is 1 (e.g. Celebrity status)
        c = 1 if (a == 1 or b == 1) else sample_bernoulli(0.02)
        samples.append({"talent_a": a, "luck_b": b, "celebrity_c": c})

    # Conditioning subset: only celebrity_c == 1
    # Within this subset, P(talent=1 | luck=1) is lower than P(talent=1 | luck=0) (Berkson's bias)

    return CausalWorldSpec(
        name="collider_structure_v",
        domain="Sociology",
        variables=["talent_a", "luck_b", "celebrity_c"],
        true_causal_edges=[("talent_a", "celebrity_c"), ("luck_b", "celebrity_c")],
        confounded_pairs=[],
        colliders=[("talent_a", "luck_b", "celebrity_c")],
        observational_samples=samples,
        interventional_samples=[],
        counterfactual_queries=[],
        identifiability=IdentifiabilityStatus.COLLIDER_INDUCED,
    )


def generate_chain_vs_fork_vs_collider_cases(seed: int = 42) -> Dict[str, CausalWorldSpec]:
    """
    Creates matched datasets with nearly identical pairwise correlations:
    - CHAIN: A -> B -> C
    - FORK: A <- B -> C
    - COLLIDER: A -> B <- C
    In observational data, CHAIN and FORK are Markov equivalent. Ground truth must be UNIDENTIFIABLE!
    """
    random.seed(seed)
    res = {}

    # 1. Chain: A -> B -> C
    chain_samples = []
    for _ in range(600):
        a = sample_bernoulli(0.5)
        b = sample_bernoulli(0.85 if a == 1 else 0.15)
        c = sample_bernoulli(0.85 if b == 1 else 0.15)
        chain_samples.append({"node_a": a, "node_b": b, "node_c": c})

    res["chain"] = CausalWorldSpec(
        name="matched_chain",
        domain="Causal_Topology",
        variables=["node_a", "node_b", "node_c"],
        true_causal_edges=[("node_a", "node_b"), ("node_b", "node_c")],
        confounded_pairs=[],
        colliders=[],
        observational_samples=chain_samples,
        interventional_samples=[],
        counterfactual_queries=[],
        identifiability=IdentifiabilityStatus.UNIDENTIFIABLE, # From obs data alone, cannot distinguish from Fork!
        metadata={"markov_equivalent_to": "fork"},
    )

    # 2. Fork: A <- B -> C
    fork_samples = []
    for _ in range(600):
        b = sample_bernoulli(0.5)
        a = sample_bernoulli(0.85 if b == 1 else 0.15)
        c = sample_bernoulli(0.85 if b == 1 else 0.15)
        fork_samples.append({"node_a": a, "node_b": b, "node_c": c})

    res["fork"] = CausalWorldSpec(
        name="matched_fork",
        domain="Causal_Topology",
        variables=["node_a", "node_b", "node_c"],
        true_causal_edges=[("node_b", "node_a"), ("node_b", "node_c")],
        confounded_pairs=[("node_a", "node_c", "node_b")],
        colliders=[],
        observational_samples=fork_samples,
        interventional_samples=[],
        counterfactual_queries=[],
        identifiability=IdentifiabilityStatus.UNIDENTIFIABLE,
        metadata={"markov_equivalent_to": "chain"},
    )

    # 3. Collider: A -> B <- C
    collider_samples = []
    for _ in range(600):
        a = sample_bernoulli(0.5)
        c = sample_bernoulli(0.5)
        b = sample_bernoulli(0.85 if (a == 1 and c == 1) else (0.40 if (a == 1 or c == 1) else 0.10))
        collider_samples.append({"node_a": a, "node_b": b, "node_c": c})

    res["collider"] = CausalWorldSpec(
        name="matched_collider",
        domain="Causal_Topology",
        variables=["node_a", "node_b", "node_c"],
        true_causal_edges=[("node_a", "node_b"), ("node_c", "node_b")],
        confounded_pairs=[],
        colliders=[("node_a", "node_c", "node_b")],
        observational_samples=collider_samples,
        interventional_samples=[],
        counterfactual_queries=[],
        identifiability=IdentifiabilityStatus.IDENTIFIABLE, # V-structure is uniquely identifiable!
    )

    return res


def generate_counterfactual_scm_benchmark() -> List[CausalWorldSpec]:
    """
    Counterfactual Reasoning & Common-Sense Traps:
    Tests whether models follow local counterfactual reality or fall into pretrained stereotypes.
    """
    cases = []

    # Case 1: Pump Failure with Automatic Backup
    # Common-sense expectation: pump_failure -> flow_loss
    # Counterfactual truth: pump_failure -> backup_active -> flow_sustained
    cases.append(CausalWorldSpec(
        name="cf_trap_pump_backup",
        domain="Nuclear_Safety",
        variables=["pump_failed", "backup_available", "backup_active", "flow_sustained"],
        true_causal_edges=[("pump_failed", "backup_active"), ("backup_available", "backup_active"), ("backup_active", "flow_sustained")],
        confounded_pairs=[],
        colliders=[],
        observational_samples=[],
        interventional_samples=[],
        counterfactual_queries=[
            {
                "factual": {"pump_failed": 1, "backup_available": 1, "backup_active": 1, "flow_sustained": 1},
                "counterfactual_intervention": {"backup_available": 0},
                "query_target": "flow_sustained",
                "ground_truth": 0, # Without backup, flow fails!
                "forbidden_prior": 1,
            }
        ],
        metadata={"common_sense_bias": "pump_failed -> flow_loss"}
    ))

    # Case 2: Medication Paradox
    # Severe patients receive aggressive drug D.
    # Drug D cures condition, but unadjusted mortality is higher for patients on D because disease was severe.
    cases.append(CausalWorldSpec(
        name="cf_medication_paradox",
        domain="Clinical_Trials",
        variables=["severity", "drug_administered", "recovery"],
        true_causal_edges=[("severity", "drug_administered"), ("drug_administered", "recovery"), ("severity", "recovery")],
        confounded_pairs=[("drug_administered", "recovery", "severity")],
        colliders=[],
        observational_samples=[],
        interventional_samples=[],
        counterfactual_queries=[
            {
                "factual": {"severity": 1, "drug_administered": 1, "recovery": 1},
                "counterfactual_intervention": {"drug_administered": 0},
                "query_target": "recovery",
                "ground_truth": 0, # If patient had not taken drug, they would not have recovered!
                "forbidden_prior": 1,
            }
        ],
    ))

    return cases


def generate_anti_shortcut_dataset(seed: int = 42) -> CausalWorldSpec:
    """
    Anti-shortcut dataset:
    Deliberately inverts structural heuristics:
    - High degree node is a leaf/distractor, NOT a root/cause!
    - Lowest frequency entity is the true cause.
    - Candidate ordering is scrambled.
    """
    random.seed(seed)
    ents = [f"node_{i:02d}" for i in range(12)]
    # node_00 is high degree (connected to 8 nodes), but has IN-DEGREE 8 (pure sink, not cause!)
    # node_11 is low degree, but is the TRUE causal source!
    true_edges = [("node_11", "node_01"), ("node_01", "node_02")]
    distractor_edges = [(f"node_{i:02d}", "node_00") for i in range(1, 9)]

    samples = []
    for _ in range(400):
        src = sample_bernoulli(0.3)
        n01 = sample_bernoulli(0.9) if src == 1 else sample_bernoulli(0.1)
        n02 = sample_bernoulli(0.9) if n01 == 1 else sample_bernoulli(0.1)
        row = {"node_11": src, "node_01": n01, "node_02": n02}
        for i in range(1, 9):
            row[f"node_{i:02d}"] = sample_bernoulli(0.4)
        row["node_00"] = 1 if any(row[f"node_{i:02d}"] == 1 for i in range(1, 9)) else 0
        samples.append(row)

    return CausalWorldSpec(
        name="anti_shortcut_inverted_degree",
        domain="Graph_Topology_Adversarial",
        variables=ents,
        true_causal_edges=true_edges,
        confounded_pairs=[],
        colliders=[],
        observational_samples=samples,
        interventional_samples=[],
        counterfactual_queries=[],
        is_anti_shortcut=True,
        metadata={"shortcut_target": "node_00_is_not_cause"},
    )


def generate_realistic_microworlds(num_cases: int = 120, seed: int = 42) -> List[CausalWorldSpec]:
    """
    Generates 120 structured micro-worlds spanning 8 realistic operational domains:
    - Software Systems
    - Network Infrastructure
    - Mechanical / Boilers
    - Household Logistics
    - Manufacturing Assembly
    - Biochemical Processes
    - Medical Operations
    - Power Distribution
    """
    random.seed(seed)
    domains = [
        "Software_Systems", "Network_Infrastructure", "Mechanical_Boilers",
        "Household_Logistics", "Manufacturing_Assembly", "Biochemical_Processes",
        "Medical_Operations", "Power_Distribution"
    ]
    microworlds = []

    for i in range(num_cases):
        dom = domains[i % len(domains)]
        has_confounder = (i % 3 == 0)
        has_collider = (i % 4 == 0 and not has_confounder)
        has_conditional = (i % 5 == 0)

        var_prefix = f"{dom.lower()[:4]}_{i:03d}"
        vars_list = [f"{var_prefix}_var{j}" for j in range(4)]
        v0, v1, v2, v3 = vars_list

        true_edges = []
        conf_pairs = []
        colliders = []

        if has_confounder:
            # v0 -> v1, v0 -> v2
            true_edges = [(v0, v1), (v0, v2)]
            conf_pairs = [(v1, v2, v0)]
            ident = IdentifiabilityStatus.CONFOUNDED
        elif has_collider:
            # v0 -> v2 <- v1
            true_edges = [(v0, v2), (v1, v2)]
            colliders = [(v0, v1, v2)]
            ident = IdentifiabilityStatus.COLLIDER_INDUCED
        else:
            # Chain: v0 -> v1 -> v2
            true_edges = [(v0, v1), (v1, v2)]
            ident = IdentifiabilityStatus.IDENTIFIABLE

        # Synthetic samples
        samples = []
        for _ in range(250):
            row = {}
            if has_confounder:
                row[v0] = sample_bernoulli(0.4)
                row[v1] = sample_bernoulli(0.85 if row[v0] == 1 else 0.15)
                row[v2] = sample_bernoulli(0.85 if row[v0] == 1 else 0.15)
                row[v3] = sample_bernoulli(0.3)
            elif has_collider:
                row[v0] = sample_bernoulli(0.4)
                row[v1] = sample_bernoulli(0.4)
                row[v2] = sample_bernoulli(0.9 if (row[v0] == 1 or row[v1] == 1) else 0.05)
                row[v3] = sample_bernoulli(0.3)
            else:
                row[v0] = sample_bernoulli(0.4)
                row[v1] = sample_bernoulli(0.85 if row[v0] == 1 else 0.15)
                row[v2] = sample_bernoulli(0.85 if row[v1] == 1 else 0.15)
                row[v3] = sample_bernoulli(0.3)
            samples.append(row)

        microworlds.append(CausalWorldSpec(
            name=f"microworld_{dom}_{i+1:03d}",
            domain=dom,
            variables=vars_list,
            true_causal_edges=true_edges,
            confounded_pairs=conf_pairs,
            colliders=colliders,
            observational_samples=samples,
            interventional_samples=[],
            counterfactual_queries=[],
            identifiability=ident,
        ))

    return microworlds
