"""
Renderer E: Multi-Source Local AI Hub Format, Heterogeneous Sources, and Contradictory Feeds.

Features:
1. Multi-source headers: [SYSTEM_LOG], [USER_CHAT], [TOOL_OUTPUT], [NOTIFICATION], [CALENDAR].
2. Heterogeneous formatting representing realistic local AI hub streams.
3. Source reliability metadata (0.60 to 0.99).
4. Optional contradictory evidence generation triggering formal BELIEF_CONFLICT states.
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
    BELIEF_CONFLICT,
)
from src.data.semantic_renderer import SemanticDeductionProblem

RENDERER_E_LEXICONS = {
    "local_ai_hub": [
        "smart thermostat controller", "living room occupancy sensor", "mesh wifi router",
        "hvac circulation damper", "security camera feed", "smart door lock gateway",
        "backup battery inverter", "nas media server", "home assistant core", "zigbee coordinator",
        "ambient light sensor", "ev charger wallbox", "smart power plug", "irrigation valve",
    ]
}

SOURCE_TAGS = [
    "[SYSTEM_LOG]",
    "[USER_CHAT]",
    "[TOOL_OUTPUT]",
    "[NOTIFICATION]",
    "[CALENDAR_EVENT]",
]

SOURCE_RELIABILITIES = {
    "[SYSTEM_LOG]": 0.99,
    "[TOOL_OUTPUT]": 0.95,
    "[NOTIFICATION]": 0.85,
    "[CALENDAR_EVENT]": 0.80,
    "[USER_CHAT]": 0.70,
}


def render_symbolic_with_renderer_e(
    rng: random.Random,
    symbolic_prob: GraphDeductionProblem,
    domain: Optional[str] = None,
    include_contradictions: bool = False,
    include_distractors: bool = True,
) -> SemanticDeductionProblem:
    """
    Renders a multi-source scenario inspired by Local AI Hub workflows.
    """
    domain = "local_ai_hub"
    lexicon = list(RENDERER_E_LEXICONS[domain])
    rng.shuffle(lexicon)
    
    num_nodes = symbolic_prob.num_entities
    entity_texts = lexicon[:num_nodes]
    
    entries = []
    provenances = []
    
    # 1. Evidence feeds
    for node_idx, st in symbolic_prob.evidence.items():
        node_name = entity_texts[node_idx]
        tag = rng.choice(["[SYSTEM_LOG]", "[TOOL_OUTPUT]"])
        rel = SOURCE_RELIABILITIES[tag]
        if st == BELIEF_TRUE:
            txt = f"{tag} Service status ping confirmed {node_name} is active and responding."
        else:
            txt = f"{tag} Diagnostics show {node_name} is halted and offline."
        entries.append(txt)
        provenances.append({"source": tag, "reliability": rel, "node": node_idx, "state": st})
        
        # Optional contradictory feed
        if include_contradictions:
            opp_tag = "[USER_CHAT]"
            opp_txt = f"{opp_tag} User remarks: 'The {node_name} appears to be completely unresponsive.'"
            entries.append(opp_txt)
            provenances.append({"source": opp_tag, "reliability": 0.70, "node": node_idx, "state": BELIEF_CONFLICT})
            
    # 2. Relation rules from tool configurations or system files
    for u, v, r in symbolic_prob.edges:
        src_name = entity_texts[u]
        dst_name = entity_texts[v]
        tag = rng.choice(["[SYSTEM_LOG]", "[NOTIFICATION]"])
        rel = SOURCE_RELIABILITIES[tag]
        if r == RELATION_IMPLIES:
            txt = f"{tag} Automation rule triggered: when {src_name} is online, engage {dst_name} immediately."
        else:
            txt = f"{tag} Safety rule triggered: operation of {src_name} automatically suppresses {dst_name}."
        entries.append(txt)
        provenances.append({"source": tag, "reliability": rel, "src": u, "dst": v, "rel": r})
        
    # 3. Distractor events
    if include_distractors and len(entity_texts) >= 2:
        num_dist = rng.randint(1, 2)
        for _ in range(num_dist):
            u_d = rng.choice(range(num_nodes))
            tag = rng.choice(["[CALENDAR_EVENT]", "[NOTIFICATION]"])
            rel = SOURCE_RELIABILITIES[tag]
            dist_txt = f"{tag} Scheduled reminder: quarterly firmware checkup for {entity_texts[u_d]}."
            entries.append(dist_txt)
            provenances.append({"source": tag, "reliability": rel, "type": "DISTRACTOR", "node": u_d})
            
    combined = list(zip(entries, provenances))
    rng.shuffle(combined)
    entries, provenances = zip(*combined)
    
    full_text = "\n".join(entries)
    
    candidate_texts = []
    for c_idx in symbolic_prob.query_candidates:
        c_name = entity_texts[c_idx]
        candidate_texts.append(f"The {c_name} is active.")
        
    return SemanticDeductionProblem(
        problem_id=symbolic_prob.problem_id,
        symbolic_problem=symbolic_prob,
        domain=domain,
        entity_texts=entity_texts,
        full_text=full_text,
        candidate_texts=candidate_texts,
        metadata={
            "renderer": "Renderer_E",
            "provenances": list(provenances),
        }
    )
