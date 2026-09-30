"""
Renderer B: Independent Second Semantic Renderer for Cross-Generator Generalization.

Features:
1. Distinct sentence templates and syntactic constructions.
2. Distinct domain vocabulary (Industrial infrastructure, Maritime logistics, Aerospace telematics).
3. Negative relations (disables, suppresses, inhibits, forces offline).
4. Distractor statements (co-location, chronological inspection, maintenance records).
5. Lexical adversaries (distractor sentences sharing vocabulary with candidates).
6. Complete sentence order shuffling.
"""

from __future__ import annotations
import random
import copy
from typing import List, Dict, Tuple, Optional, Any

from src.data.graph_deduction import (
    GraphDeductionProblem,
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_UNKNOWN,
    BELIEF_CONFLICT,
)
from src.data.semantic_renderer import SemanticDeductionProblem


RENDERER_B_LEXICONS = {
    "aerospace": [
        "attitude thruster", "inertial gyro", "telemetry downlink", "star tracker",
        "transponder unit", "solar array gimbal", "propellant valve", "avionics bus",
        "docking latch", "reaction wheel", "rcs manifold", "payload sequencer",
        "thermal radiator", "cryogenic pump", "beacon transmitter", "optics heater",
        "s-band antenna", "guidance computer", "pyro actuator", "battery balancer",
    ],
    "maritime": [
        "rudder servo", "ballast pump", "sonar transceiving array", "diesel generator",
        "bilge sensor", "radar scanner", "depth fathometer", "steering console",
        "anchor windlass", "engine governor", "auxiliary boiler", "propulsion clutch",
        "cooling seachest", "emergency firepump", "shaft alternator", "fuel centrifuge",
        "gyrocompass", "navigational lidar", "storm valve", "watertight door",
    ],
    "industrial": [
        "blast damper", "cyclone scrubber", "slurry agitator", "rotary kiln",
        "baghouse filter", "pneumatic conveyor", "crusher jaws", "hopper vibrator",
        "dust collector", "screw feeder", "centrifugal blower", "rotary airlock",
        "electrostatic precipitator", "exhaust stack fan", "sampling probe", "ash conveyor",
        "cooler grate", "burner nozzle", "vibrating screen", "belt weigher",
    ],
}

RENDERER_B_TEMPLATES = {
    RELATION_IMPLIES: [
        "The activation of the {src} results in the engagement of the {dst}.",
        "The {dst} comes online whenever the {src} is operational.",
        "Once the {src} has initialized, the {dst} is automatically triggered.",
        "The {dst} is contingent upon the operational status of the {src}.",
        "Availability of the {src} is sufficient to activate the {dst}.",
        "Operation of the {src} directly cascades into the {dst}.",
    ],
    RELATION_NOT_IMPLIES: [
        "The {src} disables the {dst}.",
        "If the {src} is active, the {dst} cannot be active.",
        "Operation of the {src} actively suppresses the {dst}.",
        "The {src} forces the {dst} into an offline state.",
    ],
    "evidence_true": [
        "Operational logs verify that the {node} is active.",
        "The {node} has successfully powered on and is currently running.",
        "Sensor telemetry confirms the {node} is engaged.",
    ],
    "evidence_false": [
        "Operational logs confirm that the {node} is offline.",
        "The {node} failed power-up and remains dormant.",
    ],
    "candidate": [
        "The {node} is engaged and operating.",
        "The {node} achieves active status.",
    ],
    "distractors": [
        "The {src} and the {dst} were installed during the same maintenance cycle.",
        "The operator inspected the {src} prior to reviewing the {dst}.",
        "Both the {src} and the {dst} are housed inside cabinet section 4.",
        "Routine diagnostic logs record normal temperature across the {src} and the {dst}.",
        "The schematic lists the {src} adjacent to the {dst} on the diagram.",
    ],
}


def render_symbolic_with_renderer_b(
    rng: random.Random,
    symbolic_prob: GraphDeductionProblem,
    domain: Optional[str] = None,
    include_distractors: bool = True,
) -> SemanticDeductionProblem:
    """
    Renders an underlying symbolic graph problem into natural language text
    using Renderer B's completely independent phrasing and vocabulary.
    """
    if domain is None or domain not in RENDERER_B_LEXICONS:
        domain = rng.choice(list(RENDERER_B_LEXICONS.keys()))

    lexicon = RENDERER_B_LEXICONS[domain]
    N = symbolic_prob.num_entities

    if len(lexicon) >= N:
        sampled_words = rng.sample(lexicon, N)
    else:
        sampled_words = [f"{lexicon[i % len(lexicon)]} {i // len(lexicon) + 1}" for i in range(N)]
        rng.shuffle(sampled_words)

    entity_names = sampled_words

    # 1. Render Relations
    relation_texts = []
    for u, v, r_type in symbolic_prob.edges:
        src_name = entity_names[u]
        dst_name = entity_names[v]
        templ = rng.choice(RENDERER_B_TEMPLATES[r_type])
        relation_texts.append(templ.format(src=src_name, dst=dst_name))

    # 2. Render Evidence
    evidence_texts = []
    for node, belief_state in symbolic_prob.evidence.items():
        node_name = entity_names[node]
        if belief_state == BELIEF_TRUE:
            templ = rng.choice(RENDERER_B_TEMPLATES["evidence_true"])
        elif belief_state == BELIEF_FALSE:
            templ = rng.choice(RENDERER_B_TEMPLATES["evidence_false"])
        else:
            templ = rng.choice(RENDERER_B_TEMPLATES["evidence_true"])
        evidence_texts.append(templ.format(node=node_name))

    # 3. Optional Distractor sentences (mentioning entities without causal link)
    distractor_texts = []
    if include_distractors and len(entity_names) >= 2:
        num_dist = rng.randint(1, 2)
        for _ in range(num_dist):
            u, v = rng.sample(range(N), 2)
            # Ensure (u, v) is not an existing edge
            is_edge = any((u == e[0] and v == e[1]) or (v == e[0] and u == e[1]) for e in symbolic_prob.edges)
            if not is_edge:
                d_templ = rng.choice(RENDERER_B_TEMPLATES["distractors"])
                distractor_texts.append(d_templ.format(src=entity_names[u], dst=entity_names[v]))

    # 4. Render Candidates
    candidate_texts = []
    for cand_idx in symbolic_prob.query_candidates:
        cand_name = entity_names[cand_idx]
        templ = rng.choice(RENDERER_B_TEMPLATES["candidate"])
        candidate_texts.append(templ.format(node=cand_name))

    # 5. Build full passage with completely shuffled sentence order
    all_sentences = []
    all_sentences.extend(relation_texts)
    all_sentences.extend(evidence_texts)
    all_sentences.extend(distractor_texts)
    rng.shuffle(all_sentences)
    full_text = " ".join(all_sentences)

    return SemanticDeductionProblem(
        problem_id=symbolic_prob.problem_id,
        domain=domain,
        template_type="renderer_b",
        symbolic_problem=symbolic_prob,
        full_text=full_text,
        entity_texts=entity_names,
        relation_texts=relation_texts,
        evidence_texts=evidence_texts,
        candidate_texts=candidate_texts,
        target_viable=symbolic_prob.target_viable,
    )
