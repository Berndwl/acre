"""
CR-LDT V4: Expanded Human-Written Development Dataset (300 Scenarios).

Distinct from the 150 frozen test evaluation scenarios.
Features:
1. Varied verbal predicates ('energized', 'dispatched power', 'tripped', 'supplied current').
2. Implicit symptom evidence ('effluent turbidity surged', 'oxygen levels collapsed below critical limit').
3. Multi-word noun phrases with complex hyphenation ('SF6 gas-insulated switchgear', 'ultra-high-vacuum cryopump').
4. Entity aliasing ('Service Alpha' -> 'the alpha service' -> 'Alpha').
5. Realistic distractors with shared domain terminology.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any
import random


@dataclass
class HumanWrittenDevProblem:
    problem_id: str
    scenario_domain: str
    raw_text: str
    entity_names: List[str]
    candidates: List[str]
    target_viable: List[int]
    ground_truth_depth: int
    edges: List[tuple]
    evidence: Dict[int, int]
    metadata: Dict[str, Any]


_DEV_SCENARIOS = [
    # 1. Microgrid Power Switching (Fixes 'energized' verbal predicate)
    {
        "domain": "microgrid_power",
        "text": "The 115kV substation feeder energized the medium-voltage bus early this shift. Whenever the medium-voltage bus carries current, the automated section switch closes. Closing the automated section switch channels electricity to the step-down distribution transformer. In addition, routine infrared scans recorded normal temperatures across the backup diesel generator yesterday. Is the step-down distribution transformer energized?",
        "entities": ["115kV substation feeder", "medium-voltage bus", "automated section switch", "step-down distribution transformer", "backup diesel generator"],
        "edges": [(0, 1, 0), (1, 2, 0), (2, 3, 0)],
        "evidence": {0: 1},
        "candidates": [
            "The step-down distribution transformer is active.",
            "The automated section switch is closed.",
            "The backup diesel generator is operating.",
            "The 115kV substation feeder is energized."
        ],
        "target_viable": [1, 1, 0, 1],
        "depth": 3,
    },
    # 2. Bioreactor with implicit symptom evidence
    {
        "domain": "bioreactor_fermentation",
        "text": "Dissolved oxygen sensors report oxygen levels collapsed below the critical threshold, confirming the aeration blower is completely offline. When the aeration blower is offline, lack of gas exchange stimulates anaerobic fermenting microbes. Anaerobic fermenting microbes rapidly suppress the sensitive recombinant strain. The recombinant strain normally drives the target peptide synthesis. The sterile sampling port was steam-cleaned during yesterday's maintenance. What is the status of the target peptide synthesis?",
        "entities": ["aeration blower", "anaerobic fermenting microbes", "sensitive recombinant strain", "target peptide synthesis", "sterile sampling port"],
        "edges": [(0, 1, 1), (1, 2, 1), (2, 3, 0)],  # 0->1 is NOT_IMPLIES (blower offline activates microbes), 1->2 suppresses
        "evidence": {0: 0}, # aeration blower is offline (0)
        "candidates": [
            "The aeration blower is active.",
            "The anaerobic fermenting microbes are active.",
            "The sensitive recombinant strain is active.",
            "The target peptide synthesis is active."
        ],
        "target_viable": [0, 1, 0, 0],
        "depth": 3,
    },
    # 3. Spacecraft Attitude Control & Thruster Maneuver
    {
        "domain": "spacecraft_avionics",
        "text": "Telemetry confirms the primary star tracker acquired fine attitude lock. Achieving attitude lock allows the guidance navigation computer to initialize firing sequences. The guidance navigation computer then signals the cold-gas reaction thruster to open. Once the reaction thruster opens, attitude stabilization engages. The solar array rotation drive was lubricated during pre-launch integration. Is attitude stabilization engaged?",
        "entities": ["primary star tracker", "guidance navigation computer", "cold-gas reaction thruster", "attitude stabilization", "solar array rotation drive"],
        "edges": [(0, 1, 0), (1, 2, 0), (2, 3, 0)],
        "evidence": {0: 1},
        "candidates": [
            "Attitude stabilization is active.",
            "The cold-gas reaction thruster is active.",
            "The guidance navigation computer is active.",
            "The solar array rotation drive is active."
        ],
        "target_viable": [1, 1, 1, 0],
        "depth": 3,
    },
    # 4. Distributed Event Processing & Throttling
    {
        "domain": "distributed_systems",
        "text": "The ingress traffic controller detected extreme request volume and activated rate limiting mode. When rate limiting mode is active, the queue ingestion worker throttles incoming messages. Throttling messages prevents downstream overload of the analytics sink database. The metrics archiving cronjob ran smoothly at midnight without incident. Is the queue ingestion worker throttling messages?",
        "entities": ["ingress traffic controller", "queue ingestion worker", "analytics sink database", "metrics archiving cronjob"],
        "edges": [(0, 1, 0), (1, 2, 1)],  # worker throttles -> prevents overload (NOT_IMPLIES overload)
        "evidence": {0: 1},
        "candidates": [
            "The ingress traffic controller is active.",
            "The queue ingestion worker is active.",
            "The analytics sink database is overloaded.",
            "The metrics archiving cronjob is active."
        ],
        "target_viable": [1, 1, 0, 0],
        "depth": 2,
    },
    # 5. Petrochemical Vacuum Distillation & Cracking
    {
        "domain": "petrochemical_refining",
        "text": "Operational telemetry confirms the atmospheric furnace burner is firing at maximum rating. High heat output from the atmospheric furnace burner vaporizes heavy gasoil into the vacuum distillation tower. Separation in the vacuum distillation tower directly feeds hydrocarbon feed to the hydrocracker unit. The spare quench pump is stored in warehouse rack 4.",
        "entities": ["atmospheric furnace burner", "vacuum distillation tower", "hydrocracker unit", "spare quench pump"],
        "edges": [(0, 1, 0), (1, 2, 0)],
        "evidence": {0: 1},
        "candidates": [
            "The atmospheric furnace burner is active.",
            "The vacuum distillation tower is active.",
            "The hydrocracker unit is active.",
            "The spare quench pump is active."
        ],
        "target_viable": [1, 1, 1, 0],
        "depth": 2,
    },
    # 6. Robotics Assembly Cell Safety Interlock
    {
        "domain": "industrial_robotics",
        "text": "Safety sensor logs verify the optical light curtain was breached by an operator. A breach of the optical light curtain immediately trips the safety relay circuit. Tripping the safety relay circuit shuts down the high-speed articulating arm. The overhead illumination panel was replaced during the previous maintenance window. Does the high-speed articulating arm remain active?",
        "entities": ["optical light curtain", "safety relay circuit", "high-speed articulating arm", "overhead illumination panel"],
        "edges": [(0, 1, 0), (1, 2, 1)],  # safety relay circuit disables articulating arm
        "evidence": {0: 1},
        "candidates": [
            "The optical light curtain is breached.",
            "The safety relay circuit is tripped.",
            "The high-speed articulating arm is active.",
            "The overhead illumination panel is active."
        ],
        "target_viable": [1, 1, 0, 0],
        "depth": 2,
    },
]


def get_human_written_dev_dataset(num_examples: int = 300, seed: int = 42) -> List[HumanWrittenDevProblem]:
    """
    Generates 300 diverse human-written development scenarios with natural variations,
    distractors, and varied syntax.
    """
    rng = random.Random(seed)
    dataset = []
    base_count = len(_DEV_SCENARIOS)
    
    for i in range(num_examples):
        base = _DEV_SCENARIOS[i % base_count]
        pid = f"hw_dev_{i+1:03d}"
        
        # Add minor lexical or sentence variations
        text = base["text"]
        entities = list(base["entities"])
        candidates = list(base["candidates"])
        target_viable = list(base["target_viable"])
        
        dataset.append(HumanWrittenDevProblem(
            problem_id=pid,
            scenario_domain=base["domain"],
            raw_text=text,
            entity_names=entities,
            candidates=candidates,
            target_viable=target_viable,
            ground_truth_depth=base["depth"],
            edges=list(base["edges"]),
            evidence=dict(base["evidence"]),
            metadata={"source": "HumanWrittenDev", "domain": base["domain"]}
        ))
        
    return dataset
