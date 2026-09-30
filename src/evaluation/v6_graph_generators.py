"""
Graph Generators for CR-LDT V6 Empirical Study.

Generates diverse topological benchmarks:
- Chains of arbitrary depth (1 to 64)
- Multi-antecedent Horn clauses (conjunctions)
- Diamonds, fan-out, fan-in, cycles, dense clusters
- Large-scale worlds (100 to 1,000 nodes) with distractor subgraphs
- Cross-domain structural analogies (Bioreactor, Auth, Power)
"""

from __future__ import annotations
import random
from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass, field

from src.models.incremental_belnap_reasoner import (
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    RULE_POS_POS,
    RULE_POS_NEG,
    RULE_NEG_POS,
    RULE_NEG_NEG,
)


@dataclass
class BenchmarkGraph:
    name: str
    topology_type: str
    num_nodes: int
    entities: List[str]
    evidence: Dict[str, int]                 # entity -> BELIEF_TRUE/FALSE/etc.
    rules: List[SymbolicRule]
    ground_truth_beliefs: Dict[str, int]     # entity -> expected belief
    conjunction_nodes: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


def generate_chain_graph(depth: int, seed: int = 42, use_negation: bool = False) -> BenchmarkGraph:
    """Generates an implication chain: E_0 -> E_1 -> ... -> E_depth."""
    random.seed(seed)
    entities = [f"node_{i:03d}" for i in range(depth + 1)]
    evidence = {entities[0]: BELIEF_TRUE}

    rules = []
    ground_truth = {entities[0]: BELIEF_TRUE}
    curr_state = BELIEF_TRUE

    for i in range(depth):
        src = entities[i]
        dst = entities[i + 1]
        if use_negation and (i % 2 == 1):
            # src -> NOT dst
            pol = BELIEF_FALSE if curr_state == BELIEF_TRUE else BELIEF_TRUE
            curr_state = pol
            rules.append(SymbolicRule(
                id=f"r_{i}",
                antecedents=[(src, BELIEF_TRUE)],
                consequent_entity=dst,
                consequent_polarity=BELIEF_FALSE,
                name=f"{src} -> ~{dst}"
            ))
        else:
            rules.append(SymbolicRule(
                id=f"r_{i}",
                antecedents=[(src, curr_state)],
                consequent_entity=dst,
                consequent_polarity=curr_state,
                name=f"{src} -> {dst}"
            ))
        ground_truth[dst] = curr_state

    return BenchmarkGraph(
        name=f"chain_depth_{depth}{'_neg' if use_negation else ''}",
        topology_type="chain",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=rules,
        ground_truth_beliefs=ground_truth,
    )


def generate_conjunction_graph(num_conjuncts: int = 3, seed: int = 42) -> BenchmarkGraph:
    """Generates a multi-antecedent rule: A_1 AND A_2 AND ... AND A_k -> Target."""
    random.seed(seed)
    ants = [f"ant_{i}" for i in range(num_conjuncts)]
    target = "consequent_goal"
    entities = ants + [target]

    evidence = {a: BELIEF_TRUE for a in ants}
    rule = SymbolicRule(
        id="conj_rule_1",
        antecedents=[(a, BELIEF_TRUE) for a in ants],
        consequent_entity=target,
        consequent_polarity=BELIEF_TRUE,
        name=" AND ".join(ants) + f" -> {target}"
    )

    ground_truth = {a: BELIEF_TRUE for a in ants}
    ground_truth[target] = BELIEF_TRUE

    return BenchmarkGraph(
        name=f"conjunction_{num_conjuncts}_ants",
        topology_type="conjunction",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=[rule],
        ground_truth_beliefs=ground_truth,
    )


def generate_diamond_graph(seed: int = 42) -> BenchmarkGraph:
    """Generates a diamond DAG: A -> B, A -> C, B -> D, C -> D."""
    entities = ["node_A", "node_B", "node_C", "node_D"]
    evidence = {"node_A": BELIEF_TRUE}
    rules = [
        SymbolicRule("r_ab", [("node_A", BELIEF_TRUE)], "node_B", BELIEF_TRUE, "A -> B"),
        SymbolicRule("r_ac", [("node_A", BELIEF_TRUE)], "node_C", BELIEF_TRUE, "A -> C"),
        SymbolicRule("r_bd", [("node_B", BELIEF_TRUE)], "node_D", BELIEF_TRUE, "B -> D"),
        SymbolicRule("r_cd", [("node_C", BELIEF_TRUE)], "node_D", BELIEF_TRUE, "C -> D"),
    ]
    ground_truth = {e: BELIEF_TRUE for e in entities}
    return BenchmarkGraph(
        name="diamond_dag",
        topology_type="diamond",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=rules,
        ground_truth_beliefs=ground_truth,
    )


def generate_fan_out_graph(fan_out: int = 8, seed: int = 42) -> BenchmarkGraph:
    """Generates 1 source node fanning out to N targets."""
    src = "root_node"
    targets = [f"leaf_{i}" for i in range(fan_out)]
    entities = [src] + targets
    evidence = {src: BELIEF_TRUE}
    rules = [
        SymbolicRule(f"r_fan_{i}", [(src, BELIEF_TRUE)], targets[i], BELIEF_TRUE, f"{src} -> {targets[i]}")
        for i in range(fan_out)
    ]
    ground_truth = {e: BELIEF_TRUE for e in entities}
    return BenchmarkGraph(
        name=f"fan_out_{fan_out}",
        topology_type="fan_out",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=rules,
        ground_truth_beliefs=ground_truth,
    )


def generate_cycle_graph(length: int = 4, seed: int = 42) -> BenchmarkGraph:
    """Generates a cyclic graph: 0 -> 1 -> ... -> (length-1) -> 0."""
    entities = [f"cycle_node_{i}" for i in range(length)]
    evidence = {entities[0]: BELIEF_TRUE}
    rules = []
    for i in range(length):
        src = entities[i]
        dst = entities[(i + 1) % length]
        rules.append(SymbolicRule(f"r_cycle_{i}", [(src, BELIEF_TRUE)], dst, BELIEF_TRUE, f"{src} -> {dst}"))
    ground_truth = {e: BELIEF_TRUE for e in entities}
    return BenchmarkGraph(
        name=f"cycle_length_{length}",
        topology_type="cycle",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=rules,
        ground_truth_beliefs=ground_truth,
    )


def generate_conflict_graph() -> BenchmarkGraph:
    """Generates contradictory paths leading to CONFLICT on target node."""
    entities = ["source_pos", "source_neg", "target_node"]
    evidence = {"source_pos": BELIEF_TRUE, "source_neg": BELIEF_TRUE}
    rules = [
        SymbolicRule("r_pos", [("source_pos", BELIEF_TRUE)], "target_node", BELIEF_TRUE, "pos -> target"),
        SymbolicRule("r_neg", [("source_neg", BELIEF_TRUE)], "target_node", BELIEF_FALSE, "neg -> NOT target"),
    ]
    ground_truth = {
        "source_pos": BELIEF_TRUE,
        "source_neg": BELIEF_TRUE,
        "target_node": BELIEF_CONFLICT,
    }
    return BenchmarkGraph(
        name="contradiction_conflict",
        topology_type="conflict",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=rules,
        ground_truth_beliefs=ground_truth,
    )


def generate_large_scale_world(
    total_nodes: int = 500,
    num_subgraphs: int = 10,
    relevant_subgraph_idx: int = 0,
    seed: int = 42,
) -> BenchmarkGraph:
    """
    Generates a large world containing multiple disconnected subgraphs.
    Only one subgraph contains active evidence and is relevant.
    """
    random.seed(seed)
    entities = []
    rules = []
    ground_truth = {}
    evidence = {}

    nodes_per_sub = total_nodes // num_subgraphs

    for s_idx in range(num_subgraphs):
        sub_ents = [f"sub_{s_idx}_n_{i}" for i in range(nodes_per_sub)]
        entities.extend(sub_ents)

        # Build random DAG inside subgraph
        for i in range(nodes_per_sub - 1):
            src = sub_ents[i]
            # Edge to next or next-next
            dst = sub_ents[i + 1]
            rules.append(SymbolicRule(
                id=f"r_s{s_idx}_{i}",
                antecedents=[(src, BELIEF_TRUE)],
                consequent_entity=dst,
                consequent_polarity=BELIEF_TRUE,
                name=f"{src} -> {dst}"
            ))

        if s_idx == relevant_subgraph_idx:
            # Active evidence in this subgraph
            evidence[sub_ents[0]] = BELIEF_TRUE
            for e in sub_ents:
                ground_truth[e] = BELIEF_TRUE
        else:
            for e in sub_ents:
                ground_truth[e] = BELIEF_UNKNOWN

    return BenchmarkGraph(
        name=f"large_scale_{total_nodes}_nodes",
        topology_type="large_scale_distractor",
        num_nodes=len(entities),
        entities=entities,
        evidence=evidence,
        rules=rules,
        ground_truth_beliefs=ground_truth,
        metadata={"relevant_subgraph": relevant_subgraph_idx, "nodes_per_subgraph": nodes_per_sub}
    )


def generate_cross_domain_analogies() -> Dict[str, BenchmarkGraph]:
    """Generates 3 structurally identical causal chains across different domains."""
    # Topology: Cause -> Intermediate -> Failure
    domains = {
        "Bioreactor": {
            "entities": ["coolant_pump_failure", "coolant_flow_halted", "reactor_core_overheating"],
            "names": ["Pump Off -> Flow Off", "Flow Off -> Temp Rises"]
        },
        "Authentication": {
            "entities": ["auth_service_unreachable", "token_refresh_failed", "user_session_expired"],
            "names": ["Auth Down -> Token Failed", "Token Failed -> Session Expired"]
        },
        "Industrial_Power": {
            "entities": ["main_breaker_tripped", "conveyor_motor_depowered", "assembly_line_stopped"],
            "names": ["Breaker Tripped -> Motor Depowered", "Motor Depowered -> Line Stopped"]
        },
    }

    result = {}
    for d_name, d_data in domains.items():
        ents = d_data["entities"]
        rules = [
            SymbolicRule(f"r_{d_name}_0", [(ents[0], BELIEF_TRUE)], ents[1], BELIEF_TRUE, d_data["names"][0]),
            SymbolicRule(f"r_{d_name}_1", [(ents[1], BELIEF_TRUE)], ents[2], BELIEF_TRUE, d_data["names"][1]),
        ]
        ev = {ents[0]: BELIEF_TRUE}
        gt = {e: BELIEF_TRUE for e in ents}
        result[d_name] = BenchmarkGraph(
            name=f"analogy_{d_name.lower()}",
            topology_type="chain_3",
            num_nodes=3,
            entities=ents,
            evidence=ev,
            rules=rules,
            ground_truth_beliefs=gt,
            metadata={"domain": d_name}
        )
    return result
