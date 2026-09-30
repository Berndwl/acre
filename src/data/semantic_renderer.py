"""
Semantic Renderer: Converts symbolic deduction DAGs into structured natural-language problems.

Supports:
1. Multi-template generation (Train templates vs Held-out paraphrase templates)
2. Multi-domain lexicons (Software, Electronics, Manufacturing -> Held-out Logistics, Science, Fictional)
3. Randomized entity naming (realistic domain terms, randomized IDs, compound entities)
4. Unit-level decomposition:
   - Entities (noun phrases)
   - Relations (directed implication/negation sentences)
   - Evidence (direct state assertions)
   - Candidates (target hypothesis statements)
5. Ground truth symbolic graph preservation for oracle verification.
"""

from __future__ import annotations
import random
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional, Any

from src.data.graph_deduction import (
    GraphDeductionProblem,
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    RELATION_CONJUNCTION,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)

# -------------------------------------------------------------------------
# Domain Lexicons
# -------------------------------------------------------------------------

DOMAIN_LEXICONS = {
    # Train Domains
    "software": [
        "auth gateway", "payment worker", "settlement engine", "cache refresher",
        "ledger synchronizer", "queue dispatcher", "session validator", "router proxy",
        "telemetry agent", "token exchanger", "database writer", "metrics collector",
        "api broker", "notification worker", "identity manager", "ingress balancer",
        "event streaming node", "configuration manager", "audit logger", "rate limiter",
        "service registry", "blob storage client", "search indexer", "health check daemon",
        "graphql resolver", "load shedding gate", "state coordinator", "cron scheduler",
        "tracing exporter", "circuit breaker proxy", "data sanitizer", "webhook dispatcher",
        "secret vault manager", "cluster orchestrator", "replica controller", "heartbeat monitor",
    ],
    "electronics": [
        "relay switch", "power regulator", "motor controller", "inverter bridge",
        "oscillator gate", "step-up transformer", "thermal sensor", "current limiter",
        "signal amplifier", "charge coupler", "microcontroller pin", "logic coupler",
        "resonant filter", "voltage comparator", "rectifier diode", "solenoid actuator",
        "op-amp stage", "filter capacitor", "schottky clamp", "pulse generator",
        "adc converter", "dac converter", "phase locked loop", "shunt resistor",
        "varactor diode", "bandgap reference", "rf mixer", "attenuator pad",
        "triac switch", "optocoupler isolator", "piezo buzzer", "hall effect sensor",
        "inductor choke", "flyback diode", "zener clamp", "gate driver ic",
    ],
    "manufacturing": [
        "conveyor feeder", "inspection scanner", "robotic sorter", "packaging arm",
        "stamping press", "hydraulic lift", "curing oven", "palletizer unit",
        "assembly grip", "quality sensor", "label applicator", "cooling tunnel",
        "rivet feeder", "extrusion nozzle", "milling spindle", "sorting gate",
        "welding torch", "pneumatic clamp", "laser cutter", "spray coater",
        "vibratory bowl", "pick-and-place head", "carton sealer", "rotary indexer",
        "part accumulator", "deburring brush", "vacuum chuck", "injection mold",
        "hopper loader", "torque driver", "visual camera", "ultrasonic welder",
        "die press", "weighing scale", "scrap ejector", "bundling strap",
    ],
    # Held-Out Test Domains
    "logistics": [
        "dispatch hub", "transit vehicle", "container scanner", "manifest validator",
        "routing checkpoint", "customs terminal", "cold depot", "cargo loader",
        "tracking beacon", "sorting conveyor", "intermodal crane", "freight scaler",
        "distribution gantry", "dock sequencer", "waybill tracker", "transfer airlock",
        "fleet supervisor", "weigh station", "inventory scanner", "rfid interrogator",
        "cross-dock facility", "automated pallet truck", "hazmat detector", "aisle picker",
        "staging lane", "shipping manifest console", "stevedore interface", "delivery drone",
        "rail yard switcher", "barge loader", "customs clearance server", "gps telematics tag",
    ],
    "science": [
        "catalyst enzyme", "reaction substrate", "phase separator", "thermal jacket",
        "synthesis vessel", "crystallizer", "laser pump", "magnetic trap",
        "ionization chamber", "vacuum chamber", "spectrometer array", "dilution chiller",
        "beam deflector", "plasma column", "chromatograph", "fluorescence probe",
        "centrifuge rotor", "mass analyzer", "electrochemical cell", "cryostat module",
        "microfluidic chip", "electron gun", "uv illuminator", "particle counter",
        "calorimeter", "superconducting magnet", "x-ray detector", "interferometer",
        "diffusion pump", "collimator slit", "monochromator", "rf cavity",
    ],
    "fictional": [
        "aetheric core", "chronal capacitor", "plasma conduit", "psionic emitter",
        "tachyon manifold", "void harmonizer", "warp injector", "flux stabilizer",
        "antimatter shunt", "quantum anchor", "resonator prism", "graviton lens",
        "spectral dynamo", "rift collector", "astral accumulator", "polarity inverter",
        "dark energy conduit", "subspace relay", "null-field generator", "hyperdrive spool",
        "dimensional fold engine", "zero-point extractor", "singularity cage", "entropy damper",
        "phase cloak matrix", "chronon synchronizer", "tesseract array", "psionic conduit",
        "tachyon sensor", "quantum entanglement bridge", "stellar siphon", "void shield",
    ],
}

TRAIN_DOMAINS = ["software", "electronics", "manufacturing"]
HELDOUT_DOMAINS = ["logistics", "science", "fictional"]


# -------------------------------------------------------------------------
# Linguistic Templates
# -------------------------------------------------------------------------

TRAIN_TEMPLATES = {
    RELATION_IMPLIES: [
        "If the {src} is active, then the {dst} activates.",
        "The {src} causes the {dst} to activate.",
        "Whenever the {src} is running, the {dst} starts.",
        "Activation of the {src} directly triggers the {dst}.",
        "The {src} enables the {dst}.",
    ],
    RELATION_NOT_IMPLIES: [
        "If the {src} is active, then the {dst} is disabled.",
        "The {src} suppresses the {dst}.",
        "Activation of the {src} prevents the {dst} from running.",
        "The {src} shuts down the {dst}.",
    ],
    "evidence_true": [
        "The {node} is confirmed to be active.",
        "The {node} is currently running.",
        "We observe that the {node} is operational.",
    ],
    "evidence_false": [
        "The {node} is confirmed to be offline.",
        "The {node} is currently inactive.",
    ],
    "candidate": [
        "The {node} becomes active.",
        "The {node} is operational.",
    ],
}

HELDOUT_TEMPLATES = {
    RELATION_IMPLIES: [
        "The {dst} depends upon the {src} being operational.",
        "The {dst} follows as a downstream consequence of the {src}.",
        "A state of activity in the {src} results in the engagement of the {dst}.",
        "The {dst} is stimulated into action whenever the {src} functions.",
    ],
    RELATION_NOT_IMPLIES: [
        "The {dst} is inhibited following activation of the {src}.",
        "The {dst} ceases functioning whenever the {src} operates.",
        "The {dst} enters a forced deactivation state due to the {src}.",
    ],
    "evidence_true": [
        "Diagnostic telemetry indicates the {node} is active.",
        "Telemetry confirms that the {node} is functioning.",
    ],
    "evidence_false": [
        "Diagnostic telemetry indicates the {node} is disabled.",
    ],
    "candidate": [
        "The {node} is functioning.",
    ],
}


@dataclass
class SemanticDeductionProblem:
    problem_id: str
    domain: str
    template_type: str  # "train" or "heldout"
    symbolic_problem: GraphDeductionProblem
    full_text: str
    entity_texts: List[str]            # Text name for each entity index 0..N-1
    relation_texts: List[str]          # Sentence for each edge in symbolic_problem
    evidence_texts: List[str]          # Sentence for each direct evidence item
    candidate_texts: List[str]         # Text hypothesis for each candidate 0..K-1
    target_viable: List[float]         # Binary labels 0.0 or 1.0


def render_symbolic_to_semantic(
    rng: random.Random,
    symbolic_prob: GraphDeductionProblem,
    domain: Optional[str] = None,
    template_type: str = "train",
    name_style: str = "domain",  # "domain", "random_id", "compound"
) -> SemanticDeductionProblem:
    """
    Renders an underlying symbolic graph problem into natural language text
    with explicit unit-level alignment.
    """
    if domain is None:
        domain = rng.choice(TRAIN_DOMAINS if template_type == "train" else HELDOUT_DOMAINS)

    templates = TRAIN_TEMPLATES if template_type == "train" else HELDOUT_TEMPLATES
    lexicon = DOMAIN_LEXICONS[domain]

    N = symbolic_prob.num_entities
    if len(lexicon) >= N:
        sampled_words = rng.sample(lexicon, N)
    else:
        sampled_words = []
        for i in range(N):
            base_w = lexicon[i % len(lexicon)]
            if i >= len(lexicon):
                base_w = f"{base_w} {i // len(lexicon) + 1}"
            sampled_words.append(base_w)
        rng.shuffle(sampled_words)

    # 1. Generate Entity Names
    entity_names = []
    for i in range(N):
        if name_style == "domain":
            entity_names.append(sampled_words[i])
        elif name_style == "random_id":
            uid = rng.randint(100, 999)
            entity_names.append(f"{sampled_words[i]} {uid}")
        elif name_style == "compound":
            entity_names.append(f"primary {sampled_words[i]}")
        else:
            entity_names.append(sampled_words[i])


    # 2. Render Relation Sentences
    relation_texts = []
    for u, v, r_type in symbolic_prob.edges:
        src_name = entity_names[u]
        dst_name = entity_names[v]
        templ_list = templates.get(r_type, templates[RELATION_IMPLIES])
        templ = rng.choice(templ_list)
        relation_texts.append(templ.format(src=src_name, dst=dst_name))

    # 3. Render Evidence Sentences
    evidence_texts = []
    for node, belief_state in symbolic_prob.evidence.items():
        node_name = entity_names[node]
        if belief_state == BELIEF_TRUE:
            templ = rng.choice(templates["evidence_true"])
        elif belief_state == BELIEF_FALSE:
            templ = rng.choice(templates["evidence_false"])
        else:
            templ = rng.choice(templates["evidence_true"])
        evidence_texts.append(templ.format(node=node_name))

    # 4. Render Candidate Hypotheses
    candidate_texts = []
    for cand_idx in symbolic_prob.query_candidates:
        cand_name = entity_names[cand_idx]
        templ = rng.choice(templates["candidate"])
        candidate_texts.append(templ.format(node=cand_name))

    # 5. Build Full Natural Language Passage
    full_paragraphs = []
    full_paragraphs.extend(relation_texts)
    full_paragraphs.extend(evidence_texts)
    full_text = " ".join(full_paragraphs)

    return SemanticDeductionProblem(
        problem_id=symbolic_prob.problem_id,
        domain=domain,
        template_type=template_type,
        symbolic_problem=symbolic_prob,
        full_text=full_text,
        entity_texts=entity_names,
        relation_texts=relation_texts,
        evidence_texts=evidence_texts,
        candidate_texts=candidate_texts,
        target_viable=symbolic_prob.target_viable,
    )

