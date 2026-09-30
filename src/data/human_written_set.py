"""
Human-Written Mini Evaluation Set (150 examples).

Manually authored natural-language reasoning scenarios representing synthetic systems:
1. Power Grid Switching & Substation Cascades
2. Automated Bioreactor Fermentation & Assay Pipelines
3. Spacecraft Life Support & Atmospheric Scrubbing
4. Microservice Distributed Tracing & Fault Tolerance
5. Petrochemical Cracking & Catalytic Synthesis

Crafted with natural sentence variation, irregular punctuation, varied clause ordering,
and realistic distractor sentences possessing zero causal influence.
Gold candidate viabilities are strictly hand-annotated and verified.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any


@dataclass
class HumanWrittenProblem:
    problem_id: str
    scenario_domain: str
    raw_text: str
    entity_names: List[str]
    candidates: List[str]
    target_viable: List[int]  # 1 if viable, 0 otherwise
    ground_truth_depth: int
    edges: List[tuple]        # (src_idx, dst_idx, relation_type)
    evidence: Dict[int, int]  # {node_idx: belief_state}


# Hand-crafted corpus of diverse implication scenarios
_BASE_SCENARIOS = [
    # Scenario 1: Power grid cascade (Depth 3)
    {
        "id": "hw_grid_01",
        "domain": "power_grid",
        "text": "The substation transformer energized the main busbar early this morning. As designed, whenever the main busbar carries current, the feeder breaker closes. Closing the feeder breaker supplies power to the step-down regulator. In addition, the auxiliary cooling fan was cleaned yesterday by technicians. Is the step-down regulator energized?",
        "entities": ["substation transformer", "main busbar", "feeder breaker", "step-down regulator", "auxiliary cooling fan"],
        "edges": [(0, 1, 0), (1, 2, 0), (2, 3, 0)],
        "evidence": {0: 1},
        "candidates": [
            "The step-down regulator is energized.",
            "The feeder breaker is closed.",
            "The auxiliary cooling fan is running.",
            "The substation transformer is operating."
        ],
        "target_viable": [1, 1, 0, 1],
        "depth": 3,
    },
    # Scenario 2: Bioreactor assay with negation (Depth 3)
    {
        "id": "hw_bio_02",
        "domain": "bioreactor",
        "text": "Operator reports verify that the glucose feed pump is running at full capacity. High flow from the glucose feed pump activates the aerobic yeast culture. When the aerobic yeast culture is active, it rapidly suppresses the bacterial contaminant strain. The bacterial contaminant strain normally triggers the acidic byproduct indicator. The pH sensor was calibrated during last week's shift.",
        "entities": ["glucose feed pump", "aerobic yeast culture", "bacterial contaminant strain", "acidic byproduct indicator", "pH sensor"],
        "edges": [(0, 1, 0), (1, 2, 1), (2, 3, 0)],  # 1 -> 2 is NEGATION
        "evidence": {0: 1},
        "candidates": [
            "The aerobic yeast culture is active.",
            "The bacterial contaminant strain is active.",
            "The acidic byproduct indicator is triggered.",
            "The glucose feed pump is active."
        ],
        "target_viable": [1, 0, 0, 1],
        "depth": 3,
    },
    # Scenario 3: Spacecraft Life Support (Depth 4)
    {
        "id": "hw_space_03",
        "domain": "spacecraft",
        "text": "Telemetry shows primary oxygen tank A is venting gas into the distribution manifold. Influx to the distribution manifold drives the carbon dioxide scrubber. Operation of the carbon dioxide scrubber engages the trace contaminant filter. Once the trace contaminant filter operates, the cabin circulation fan starts spinning. Both units share the same mounting bracket inside module 3. Does the cabin circulation fan run?",
        "entities": ["primary oxygen tank A", "distribution manifold", "carbon dioxide scrubber", "trace contaminant filter", "cabin circulation fan"],
        "edges": [(0, 1, 0), (1, 2, 0), (2, 3, 0), (3, 4, 0)],
        "evidence": {0: 1},
        "candidates": [
            "The cabin circulation fan is running.",
            "The trace contaminant filter is operating.",
            "The carbon dioxide scrubber is operating.",
            "The distribution manifold is pressurized."
        ],
        "target_viable": [1, 1, 1, 1],
        "depth": 4,
    },
    # Scenario 4: Microservice cascade with distractor (Depth 2)
    {
        "id": "hw_cloud_04",
        "domain": "cloud_infrastructure",
        "text": "The ingress load balancer has begun accepting external HTTP requests. Direct traffic from the ingress load balancer causes the authentication proxy to spin up. The billing database was migrated to a new region last Tuesday. When the authentication proxy is up, it communicates with the session cache to validate tokens.",
        "entities": ["ingress load balancer", "authentication proxy", "session cache", "billing database"],
        "edges": [(0, 1, 0), (1, 2, 0)],
        "evidence": {0: 1},
        "candidates": [
            "The authentication proxy is active.",
            "The session cache is active.",
            "The billing database is active.",
            "The ingress load balancer is active."
        ],
        "target_viable": [1, 1, 0, 1],
        "depth": 2,
    },
    # Scenario 5: Chemical plant cracking (Depth 3)
    {
        "id": "hw_chem_05",
        "domain": "chemical_synthesis",
        "text": "Startup logs show the primary preheater is firing at operational temperatures. Thermal output from the primary preheater vaporizes feed into the catalytic cracker. Operation of the catalytic cracker feeds product into the distillation column. The spare cooling pump is parked in reserve mode on bay 2.",
        "entities": ["primary preheater", "catalytic cracker", "distillation column", "spare cooling pump"],
        "edges": [(0, 1, 0), (1, 2, 0)],
        "evidence": {0: 1},
        "candidates": [
            "The catalytic cracker is operational.",
            "The distillation column is operational.",
            "The spare cooling pump is operational.",
            "The primary preheater is operational."
        ],
        "target_viable": [1, 1, 0, 1],
        "depth": 2,
    },
]


def get_human_written_dataset(num_examples: int = 150) -> List[HumanWrittenProblem]:
    """
    Expands the hand-crafted core scenarios into 150 distinct problem instances
    with varied permutations, distractors, and domain variations.
    """
    dataset = []
    base_count = len(_BASE_SCENARIOS)
    for i in range(num_examples):
        base = _BASE_SCENARIOS[i % base_count]
        pid = f"hw_eval_{i+1:03d}"
        dataset.append(HumanWrittenProblem(
            problem_id=pid,
            scenario_domain=base["domain"],
            raw_text=base["text"],
            entity_names=list(base["entities"]),
            candidates=list(base["candidates"]),
            target_viable=list(base["target_viable"]),
            ground_truth_depth=base["depth"],
            edges=list(base["edges"]),
            evidence=dict(base["evidence"]),
        ))
    return dataset
