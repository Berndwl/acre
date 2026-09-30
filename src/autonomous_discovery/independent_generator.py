"""
IndependentWorldGenerator: Completely Independent Hidden-World Generator for ACRE Validation.

Built specifically to test A -> B generator transfer and rule out generator-induced bias:
- Completely separate codebase with zero shared helper functions with world_generator.py.
- Distinct structural topologies: Small-World (Watts-Strogatz), Scale-Free (Barabasi-Albert),
  Dense Feedback/Cyclic, and Multi-Cluster Hierarchies.
- Distinct entity naming conventions: 'proc_alpha_xx', 'metric_beta_xx', 'sensor_gamma_xx',
  'sys_delta_xx', 'reg_epsilon_xx', 'signal_zeta_xx'.
- Stochastic activation mechanics and diverse base prior distributions.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional, Set

from src.autonomous_discovery.hidden_world import HiddenWorld, SCMNode


class IndependentWorldGenerator:
    """
    Independent generator constructing structural causal models under
    alternative generative distributions and graph topologies.
    """

    PREFIXES = [
        "proc_alpha",
        "metric_beta",
        "sensor_gamma",
        "sys_delta",
        "reg_epsilon",
        "signal_zeta",
        "flow_theta",
        "core_kappa",
    ]

    @classmethod
    def _generate_variable_names(cls, n: int) -> List[str]:
        names = []
        for i in range(n):
            prefix = cls.PREFIXES[i % len(cls.PREFIXES)]
            idx = i // len(cls.PREFIXES)
            names.append(f"{prefix}_{idx:02d}")
        return names

    @classmethod
    def create_small_world_scm(
        cls,
        num_nodes: int = 25,
        k_neighbors: int = 4,
        rewire_prob: float = 0.25,
        observation_noise: float = 0.0,
        seed: int = 101,
    ) -> HiddenWorld:
        """
        Watts-Strogatz small-world causal topology.
        Creates local ring lattice with probabilistic shortcuts directed downstream.
        """
        rng = random.Random(seed)
        names = cls._generate_variable_names(num_nodes)
        nodes: Dict[str, SCMNode] = {}

        for i, name in enumerate(names):
            # Dynamic priors drawn from Beta-like distribution
            prior = 0.20 + 0.50 * rng.random()
            nodes[name] = SCMNode(name=name, base_prior=round(prior, 3))

        # Build ring lattice edges (strictly directed from lower index to higher index to enforce causal ordering)
        half_k = max(1, k_neighbors // 2)
        for i in range(num_nodes):
            for d in range(1, half_k + 1):
                j = i + d
                if j < num_nodes:
                    if rng.random() < rewire_prob:
                        # Rewire to random downstream node
                        alt_target = rng.randint(i + 1, num_nodes - 1)
                        nodes[names[alt_target]].parents.append((names[i], True))
                    else:
                        nodes[names[j]].parents.append((names[i], True))

        return HiddenWorld(
            name=f"independent_small_world_{num_nodes}",
            domain="Distributed_Autonomous_Mesh",
            nodes=nodes,
            observation_noise=observation_noise,
            seed=seed,
        )

    @classmethod
    def create_scale_free_scm(
        cls,
        num_nodes: int = 25,
        m_edges: int = 2,
        observation_noise: float = 0.0,
        seed: int = 202,
    ) -> HiddenWorld:
        """
        Barabasi-Albert preferential attachment scale-free causal DAG.
        Produces hub-and-spoke topologies with power-law degree distributions.
        """
        rng = random.Random(seed)
        names = cls._generate_variable_names(num_nodes)
        nodes: Dict[str, SCMNode] = {}

        for name in names:
            nodes[name] = SCMNode(name=name, base_prior=0.35)

        # Seed network with first m+1 nodes
        degrees: Dict[str, int] = {names[0]: 1}
        for i in range(1, m_edges + 1):
            nodes[names[i]].parents.append((names[0], True))
            degrees[names[0]] += 1
            degrees[names[i]] = 1

        # Preferential attachment
        for i in range(m_edges + 1, num_nodes):
            current = names[i]
            degrees[current] = 0
            all_existing = names[:i]
            total_deg = sum(degrees[n] for n in all_existing)
            probs = [degrees[n] / total_deg for n in all_existing]

            # Choose m distinct parents with probability proportional to degree
            chosen_parents: Set[str] = set()
            attempts = 0
            while len(chosen_parents) < min(m_edges, len(all_existing)) and attempts < 50:
                attempts += 1
                r = rng.random()
                cum = 0.0
                for node_idx, p in enumerate(probs):
                    cum += p
                    if r <= cum:
                        chosen_parents.add(all_existing[node_idx])
                        break

            for p_name in chosen_parents:
                # 20% chance of inhibitory link
                pol = (rng.random() >= 0.20)
                nodes[current].parents.append((p_name, pol))
                degrees[p_name] += 1
                degrees[current] += 1

        return HiddenWorld(
            name=f"independent_scale_free_{num_nodes}",
            domain="Microservice_Mesh_Orchestration",
            nodes=nodes,
            observation_noise=observation_noise,
            seed=seed,
        )

    @classmethod
    def create_confounded_cluster_scm(
        cls,
        num_nodes: int = 25,
        num_latents: int = 3,
        observation_noise: float = 0.0,
        seed: int = 303,
    ) -> HiddenWorld:
        """
        Dense multi-latent confounding network where unobserved background drivers
        induce spurious observational correlations across multiple observable subsystems.
        """
        rng = random.Random(seed)
        names = cls._generate_variable_names(num_nodes)
        nodes: Dict[str, SCMNode] = {}

        # First num_latents nodes are unobservable background confounders
        latent_names = [f"latent_driver_{k:02d}" for k in range(num_latents)]
        for l_name in latent_names:
            nodes[l_name] = SCMNode(name=l_name, is_latent=True, base_prior=0.45)

        for name in names:
            nodes[name] = SCMNode(name=name, base_prior=0.30)

        # Each latent causes a cluster of 3-5 visible variables
        for l_name in latent_names:
            k_targets = rng.randint(3, min(6, len(names)))
            targets = rng.sample(names, k_targets)
            for t in targets:
                nodes[t].parents.append((l_name, True))

        # Inter-variable visible causal dependencies (sparse DAG)
        for i in range(len(names) - 1):
            if rng.random() < 0.35:
                nodes[names[i + 1]].parents.append((names[i], True))

        return HiddenWorld(
            name=f"independent_confounded_cluster_{num_nodes}",
            domain="Aerospace_Avionics_Telemetry",
            nodes=nodes,
            observation_noise=observation_noise,
            seed=seed,
        )

    @classmethod
    def create_hierarchical_conditional_scm(
        cls,
        num_nodes: int = 25,
        observation_noise: float = 0.0,
        seed: int = 404,
    ) -> HiddenWorld:
        """
        Hierarchical tiered network featuring multi-factor conditional gates (A AND B -> C)
        and feedback-like multi-hop mediation paths.
        """
        rng = random.Random(seed)
        names = cls._generate_variable_names(num_nodes)
        nodes: Dict[str, SCMNode] = {}

        for name in names:
            nodes[name] = SCMNode(name=name, base_prior=0.40)

        # Tiered conditional dependencies
        # Tier 0 (roots): first 4 nodes
        # Tier 1 (conjunctions): nodes 4 to 12
        for i in range(4, min(12, num_nodes)):
            p1 = names[rng.randint(0, 3)]
            p2 = names[rng.randint(0, 3)]
            if p1 != p2:
                nodes[names[i]].conditional_parents.append(([p1, p2], True))
            else:
                nodes[names[i]].parents.append((p1, True))

        # Tier 2: nodes 12+ depend on Tier 1
        for i in range(12, num_nodes):
            p = names[rng.randint(4, 11)]
            pol = (rng.random() > 0.25)
            nodes[names[i]].parents.append((p, pol))

        return HiddenWorld(
            name=f"independent_hierarchical_conditional_{num_nodes}",
            domain="Biochemical_Metabolic_Pathways",
            nodes=nodes,
            observation_noise=observation_noise,
            seed=seed,
        )

    @classmethod
    def create_by_specification(
        cls,
        topology: str,
        scale: int = 25,
        noise: float = 0.0,
        seed: int = 505,
    ) -> HiddenWorld:
        t = topology.lower()
        if "small_world" in t or "mesh" in t:
            return cls.create_small_world_scm(num_nodes=scale, observation_noise=noise, seed=seed)
        elif "scale_free" in t or "power_law" in t:
            return cls.create_scale_free_scm(num_nodes=scale, observation_noise=noise, seed=seed)
        elif "confound" in t or "cluster" in t:
            return cls.create_confounded_cluster_scm(num_nodes=scale, observation_noise=noise, seed=seed)
        elif "hierarch" in t or "conditional" in t:
            return cls.create_hierarchical_conditional_scm(num_nodes=scale, observation_noise=noise, seed=seed)
        else:
            return cls.create_small_world_scm(num_nodes=scale, observation_noise=noise, seed=seed)
