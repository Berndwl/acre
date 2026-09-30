"""
World Generator for CR-LDT V9: Autonomous Discovery in Hidden Worlds.

Generates 9 World Families across scales from 10 to 250 nodes:
- Family A: Simple DAG (chains and forks)
- Family B: Branching (fan-in and fan-out)
- Family C: Conditional (conjunctions A AND B -> C)
- Family D: Inhibitory / Signed (A -> NOT B)
- Family E: Confounded (latent common causes Z -> A, Z -> B)
- Family F: Multi-hop Contextual (relations requiring distant graph context)
- Family G: Disconnected (independent modular subgraphs)
- Family H: Noisy Telemetry (controlled observation noise 0% to 20%)
- Family I: Counterfactual (local rules reversing common-sense expectations)
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.autonomous_discovery.hidden_world import HiddenWorld, SCMNode


def build_world_family_a_simple_dag(num_nodes: int = 10, seed: int = 42) -> HiddenWorld:
    """Family A: Simple DAG with linear causal chains and forks."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"var_{i:03d}" for i in range(num_nodes)]

    for name in names:
        nodes[name] = SCMNode(name=name, base_prior=0.4)

    # Chain connections: 0 -> 1 -> 2 ...
    for i in range(num_nodes - 1):
        nodes[names[i + 1]].parents.append((names[i], True))

    return HiddenWorld(name=f"family_a_dag_{num_nodes}", domain="Industrial_Process", nodes=nodes, seed=seed)


def build_world_family_b_branching(num_nodes: int = 25, seed: int = 42) -> HiddenWorld:
    """Family B: High fan-in and fan-out branching tree."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"branch_{i:03d}" for i in range(num_nodes)]

    for name in names:
        nodes[name] = SCMNode(name=name, base_prior=0.35)

    # Fan out from root (0 -> 1, 2, 3), then converge (1, 2 -> 4)
    for i in range(1, num_nodes):
        parent_idx = rng.randint(0, max(0, i - 1))
        nodes[names[i]].parents.append((names[parent_idx], True))
        # Extra convergence edge
        if i > 2 and rng.random() < 0.35:
            other_p = rng.randint(0, i - 1)
            if other_p != parent_idx:
                nodes[names[i]].parents.append((names[other_p], True))

    return HiddenWorld(name=f"family_b_branching_{num_nodes}", domain="Network_Routing", nodes=nodes, seed=seed)


def build_world_family_c_conditional(num_nodes: int = 25, seed: int = 42) -> HiddenWorld:
    """Family C: Multi-antecedent conditional rules (A AND B -> C)."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"cond_{i:03d}" for i in range(num_nodes)]

    for name in names:
        nodes[name] = SCMNode(name=name, base_prior=0.45)

    # Create pairs of antecedents gating targets
    for i in range(2, num_nodes, 2):
        p1 = names[i - 2]
        p2 = names[i - 1]
        target = names[i]
        nodes[target].conditional_parents.append(([p1, p2], True))

    return HiddenWorld(name=f"family_c_conditional_{num_nodes}", domain="Chemical_Catalysis", nodes=nodes, seed=seed)


def build_world_family_d_inhibitory(num_nodes: int = 25, seed: int = 42) -> HiddenWorld:
    """Family D: Inhibitory signed causation (A -> NOT B)."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"inhib_{i:03d}" for i in range(num_nodes)]

    for name in names:
        nodes[name] = SCMNode(name=name, base_prior=0.5)

    for i in range(num_nodes - 1):
        polarity = (i % 2 == 0) # Alternating positive and inhibitory
        nodes[names[i + 1]].parents.append((names[i], polarity))

    return HiddenWorld(name=f"family_d_inhibitory_{num_nodes}", domain="Cellular_Signaling", nodes=nodes, seed=seed)


def build_world_family_e_confounded(num_nodes: int = 25, seed: int = 42) -> HiddenWorld:
    """Family E: Confounded worlds with latent common causes."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"conf_{i:03d}" for i in range(num_nodes)]

    # Node 0 and Node 1 are hidden latent variables
    nodes[names[0]] = SCMNode(name=names[0], is_latent=True, base_prior=0.5)
    nodes[names[1]] = SCMNode(name=names[1], is_latent=True, base_prior=0.4)

    for name in names[2:]:
        nodes[name] = SCMNode(name=name, base_prior=0.3)

    # Latent 0 causes visible 2 and 3 (Common-cause fork)
    nodes[names[2]].parents.append((names[0], True))
    nodes[names[3]].parents.append((names[0], True))

    # Latent 1 causes visible 4 and 5
    if num_nodes > 5:
        nodes[names[4]].parents.append((names[1], True))
        nodes[names[5]].parents.append((names[1], True))

    # Visible chain
    for i in range(6, num_nodes):
        nodes[names[i]].parents.append((names[i - 1], True))

    return HiddenWorld(name=f"family_e_confounded_{num_nodes}", domain="Epidemiology", nodes=nodes, seed=seed)


def build_world_family_f_multihop(num_nodes: int = 25, seed: int = 42) -> HiddenWorld:
    """Family F: Multi-hop contextual dependencies requiring 2+ hops."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"hop_{i:03d}" for i in range(num_nodes)]

    for name in names:
        nodes[name] = SCMNode(name=name, base_prior=0.4)

    # 4-hop chain with conditional gating at hop 3
    for i in range(num_nodes - 1):
        nodes[names[i + 1]].parents.append((names[i], True))

    # Add cross-hop mediator dependencies
    if num_nodes >= 6:
        nodes[names[5]].conditional_parents.append(([names[0], names[3]], True))

    return HiddenWorld(name=f"family_f_multihop_{num_nodes}", domain="Logistics_Supply_Chain", nodes=nodes, seed=seed)


def build_world_family_g_disconnected(num_nodes: int = 50, seed: int = 42) -> HiddenWorld:
    """Family G: Disconnected modular subgraphs (3 isolated domains)."""
    rng = random.Random(seed)
    nodes: Dict[str, SCMNode] = {}
    names = [f"disc_{i:03d}" for i in range(num_nodes)]

    for name in names:
        nodes[name] = SCMNode(name=name, base_prior=0.4)

    # 3 separate components
    chunk = num_nodes // 3
    for c in range(3):
        start = c * chunk
        end = (c + 1) * chunk if c < 2 else num_nodes
        for i in range(start, end - 1):
            nodes[names[i + 1]].parents.append((names[i], True))

    return HiddenWorld(name=f"family_g_disconnected_{num_nodes}", domain="Multi_Department_Operations", nodes=nodes, seed=seed)


def build_world_family_h_noisy(num_nodes: int = 25, noise_level: float = 0.10, seed: int = 42) -> HiddenWorld:
    """Family H: Observations corrupted by controlled sensory noise."""
    base_world = build_world_family_a_simple_dag(num_nodes=num_nodes, seed=seed)
    # Wrap with noise
    return HiddenWorld(
        name=f"family_h_noisy_{int(noise_level*100)}pct_{num_nodes}",
        domain="Sensor_Telemetry",
        nodes=base_world._HiddenWorld__nodes,
        observation_noise=noise_level,
        seed=seed,
    )


def build_world_family_i_counterfactual(num_nodes: int = 15, seed: int = 42) -> HiddenWorld:
    """Family I: Local causal rules deliberately reverse common-world expectations."""
    nodes: Dict[str, SCMNode] = {
        "switch_closed": SCMNode("switch_closed", base_prior=0.5),
        "backup_relay_tripped": SCMNode("backup_relay_tripped", base_prior=0.1),
        "lamp_powered": SCMNode("lamp_powered", base_prior=0.1),
        "cooling_engaged": SCMNode("cooling_engaged", base_prior=0.1),
        "safety_alarm_silent": SCMNode("safety_alarm_silent", base_prior=0.5),
    }

    # Counterfactual local reality:
    # switch_closed -> backup_relay_tripped -> lamp_powered is FALSE (switch turns light OFF)
    nodes["backup_relay_tripped"].parents.append(("switch_closed", True))
    nodes["lamp_powered"].parents.append(("backup_relay_tripped", False)) # Inhibits lamp!
    nodes["cooling_engaged"].parents.append(("lamp_powered", False))     # Cooling turns ON when lamp is off

    for i in range(5, num_nodes):
        name = f"cf_ext_{i:02d}"
        nodes[name] = SCMNode(name, base_prior=0.3)
        nodes[name].parents.append(("cooling_engaged", True))

    return HiddenWorld(name=f"family_i_counterfactual_{num_nodes}", domain="Adversarial_Safety", nodes=nodes, seed=seed)


def generate_world_by_spec(
    family: str,
    scale: int = 25,
    noise_level: float = 0.0,
    seed: int = 42,
) -> HiddenWorld:
    """Factory creating any requested world family and scale."""
    f = family.upper()
    if f in ("A", "SIMPLE_DAG"):
        return build_world_family_a_simple_dag(num_nodes=scale, seed=seed)
    elif f in ("B", "BRANCHING"):
        return build_world_family_b_branching(num_nodes=scale, seed=seed)
    elif f in ("C", "CONDITIONAL"):
        return build_world_family_c_conditional(num_nodes=scale, seed=seed)
    elif f in ("D", "INHIBITORY"):
        return build_world_family_d_inhibitory(num_nodes=scale, seed=seed)
    elif f in ("E", "CONFOUNDED"):
        return build_world_family_e_confounded(num_nodes=scale, seed=seed)
    elif f in ("F", "MULTIHOP"):
        return build_world_family_f_multihop(num_nodes=scale, seed=seed)
    elif f in ("G", "DISCONNECTED"):
        return build_world_family_g_disconnected(num_nodes=scale, seed=seed)
    elif f in ("H", "NOISY"):
        return build_world_family_h_noisy(num_nodes=scale, noise_level=noise_level, seed=seed)
    elif f in ("I", "COUNTERFACTUAL"):
        return build_world_family_i_counterfactual(num_nodes=min(25, scale), seed=seed)
    else:
        return build_world_family_a_simple_dag(num_nodes=scale, seed=seed)
