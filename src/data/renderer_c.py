"""
Renderer C: Multi-Sentence Composition, Passive/Inverted Conditionals, and Pronoun Coreference.

Domains:
- Biochemical automation & assay diagnostics
- Pharmaceutical synthesis & chromatography
- Microfluidic analysis systems

Features:
1. Multi-sentence reasoning paths where relations span consecutive sentences.
2. Inverted conditional syntax ('B requires A', 'B cannot initiate without A').
3. Simple pronoun coreference ('Component X energized. It then triggered Y.').
4. Realistic laboratory distractor statements (supplier notices, batch lots, calibration checks).
"""

from __future__ import annotations
import random
from typing import List, Dict, Tuple, Optional, Any

from src.data.graph_deduction import (
    GraphDeductionProblem,
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_UNKNOWN,
)
from src.data.semantic_renderer import SemanticDeductionProblem

RENDERER_C_LEXICONS = {
    "biochemistry": [
        "peristaltic dispenser", "microfluidic chip", "spectrophotometer cell",
        "fluorescent dye injector", "thermal cycler", "capillary electrophoresis tube",
        "reagent cartridge", "incubator chamber", "robotic pipetting arm", "waste aspiration valve",
        "centrifugal separator", "uv transilluminator", "flow cytometer nozzle", "lysis buffer pump",
        "vortex mixer", "magnetic bead separator", "vacuum manifold", "sonication probe",
        "optical density sensor", "membrane filtration unit",
    ],
    "chromatography": [
        "quaternary gradient pump", "autosampler needle", "column heating compartment",
        "diode array detector", "fraction collector", "degasser chamber", "eluent valve manifold",
        "backpressure regulator", "injection rotary valve", "guard column", "conductivity monitor",
        "refractive index detector", "mass spectrometer inlet", "helium purge regulator",
        "solvent reservoir sensor", "post-column derivatizer", "pulse dampener", "inline filter assembly",
    ]
}

RENDERER_C_IMPLIES_TEMPLATES = [
    "Operation of the {src} is necessary and sufficient to engage the {dst}.",
    "The {dst} activates only after the {src} has begun functioning.",
    "Whenever the {src} is powered, the {dst} immediately follows.",
    "Activation of the {src} drives downstream engagement of the {dst}.",
    "The {dst} requires operational output from the {src}.",
    "The {src} energized at startup. It subsequently triggered the {dst}.",
]

RENDERER_C_NOT_IMPLIES_TEMPLATES = [
    "The {src} inhibits and suppresses the {dst}.",
    "Whenever the {src} is functioning, the {dst} is forced into an inactive state.",
    "The {dst} is blocked from activating while the {src} is active.",
    "Active status of the {src} prevents the {dst} from engaging.",
]

RENDERER_C_EVIDENCE_TRUE = [
    "Diagnostic self-test confirms the {node} is fully operational.",
    "Telemetry telemetry indicates the {node} is energized and active.",
    "The {node} started up successfully at the beginning of the run.",
    "Operator telemetry verifies the {node} is currently running.",
]

RENDERER_C_EVIDENCE_FALSE = [
    "The {node} failed startup diagnostics and remains halted.",
    "Maintenance logs show the {node} is completely offline.",
]

RENDERER_C_DISTRACTORS = [
    "The {src} and the {dst} share the same laboratory procurement batch number.",
    "Both the {src} and the {dst} were manufactured by the same instrumentation vendor.",
    "The technician sanitized the {src} during routine cleanroom maintenance.",
    "The {src} is mounted in rack section 2 alongside other analytical hardware.",
    "Temperature logs for the {src} recorded nominal environmental room temperature.",
]


def render_symbolic_with_renderer_c(
    rng: random.Random,
    symbolic_prob: GraphDeductionProblem,
    domain: Optional[str] = None,
    include_distractors: bool = True,
) -> SemanticDeductionProblem:
    """
    Renders a graph deduction problem using Renderer C's biochemical templates.
    Ensures query candidate texts are properly aligned with query_candidates.
    """
    if domain is None or domain not in RENDERER_C_LEXICONS:
        domain = rng.choice(list(RENDERER_C_LEXICONS.keys()))
        
    lexicon = list(RENDERER_C_LEXICONS[domain])
    rng.shuffle(lexicon)
    
    num_nodes = symbolic_prob.num_entities
    entity_texts = lexicon[:num_nodes]
    
    sentences = []
    sentence_provenances = []
    
    # 1. Evidence statements
    for node_idx, st in symbolic_prob.evidence.items():
        node_name = entity_texts[node_idx]
        if st == BELIEF_TRUE:
            tmpl = rng.choice(RENDERER_C_EVIDENCE_TRUE)
        else:
            tmpl = rng.choice(RENDERER_C_EVIDENCE_FALSE)
        sent = tmpl.format(node=node_name)
        sentences.append(sent)
        sentence_provenances.append({"type": "EVIDENCE", "node": node_idx, "state": st})
        
    # 2. Relation edges
    for u, v, r in symbolic_prob.edges:
        src_name = entity_texts[u]
        dst_name = entity_texts[v]
        if r == RELATION_IMPLIES:
            tmpl = rng.choice(RENDERER_C_IMPLIES_TEMPLATES)
        else:
            tmpl = rng.choice(RENDERER_C_NOT_IMPLIES_TEMPLATES)
        sent = tmpl.format(src=src_name, dst=dst_name)
        sentences.append(sent)
        sentence_provenances.append({"type": "RELATION", "src": u, "dst": v, "rel": r})
        
    # 3. Distractors
    if include_distractors and len(entity_texts) >= 2:
        num_dist = rng.randint(1, 3)
        for _ in range(num_dist):
            u_d, v_d = rng.sample(range(num_nodes), 2)
            tmpl = rng.choice(RENDERER_C_DISTRACTORS)
            sent = tmpl.format(src=entity_texts[u_d], dst=entity_texts[v_d])
            sentences.append(sent)
            sentence_provenances.append({"type": "DISTRACTOR", "src": u_d, "dst": v_d})
            
    # Shuffle sentence order to simulate realistic natural text
    combined = list(zip(sentences, sentence_provenances))
    rng.shuffle(combined)
    sentences, sentence_provenances = zip(*combined)
    
    full_text = " ".join(sentences)
    
    # Query candidate sentences properly aligned with query_candidates
    candidate_texts = []
    for c_idx in symbolic_prob.query_candidates:
        c_name = entity_texts[c_idx]
        candidate_texts.append(f"The {c_name} is active and operating.")
        
    return SemanticDeductionProblem(
        problem_id=symbolic_prob.problem_id,
        symbolic_problem=symbolic_prob,
        domain=domain,
        entity_texts=entity_texts,
        full_text=full_text,
        candidate_texts=candidate_texts,
        metadata={
            "renderer": "Renderer_C",
            "sentence_provenances": list(sentence_provenances),
        }
    )
