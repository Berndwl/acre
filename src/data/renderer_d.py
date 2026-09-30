"""
Renderer D: Quantitative Observations, Metric Telemetry, and Explicit Textual Rules.

Domains:
- Cloud microservices & distributed systems
- High-performance server clusters & databases
- Thermal & power engineering

Features:
1. Quantitative observation statements with values and units (e.g., 'latency = 820 ms', 'pressure = 4.2 bar').
2. Explicit textual rules governing threshold evaluation (e.g., 'latency > 600 ms indicates degraded mode').
3. Multi-hop causal cascades initiated by derived quantitative evidence.
4. Distractor statements with sub-threshold metrics (e.g., 'CPU utilization is 35%').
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

RENDERER_D_LEXICONS = {
    "cloud_infrastructure": [
        "ingress gateway", "token auth proxy", "session redis cache",
        "billing database worker", "search indexer node", "blob storage replicator",
        "dns resolver pod", "api rate limiter", "event stream processor", "kafka partition broker",
        "metrics aggregator agent", "circuit breaker switch", "webhook dispatcher service",
        "audit logger daemon", "ssl termination proxy", "load balancer node",
    ],
    "thermal_power": [
        "primary coolant pump", "heat exchanger bypass", "steam turbine governor",
        "condenser cooling tower", "boiler feed valve", "superheater tube manifold",
        "generator exciter circuit", "step-up substation transformer", "cooling seachest pump",
        "emergency purge valve", "condensate return line", "degasifier column",
    ]
}

QUANTITATIVE_PROPERTIES = {
    "cloud_infrastructure": [
        {"property": "latency", "unit": "ms", "norm_val": 120, "high_val": 850, "threshold": 500, "op": ">", "predicate": "degraded"},
        {"property": "error_rate", "unit": "percent", "norm_val": 1.2, "high_val": 34.5, "threshold": 10.0, "op": ">", "predicate": "unhealthy"},
        {"property": "active_connections", "unit": "threads", "norm_val": 450, "high_val": 4800, "threshold": 2000, "op": ">", "predicate": "overloaded"},
    ],
    "thermal_power": [
        {"property": "pressure", "unit": "bar", "norm_val": 1.8, "high_val": 5.4, "threshold": 3.0, "op": ">", "predicate": "overpressurized"},
        {"property": "temperature", "unit": "C", "norm_val": 65, "high_val": 142, "threshold": 95, "op": ">", "predicate": "overheating"},
    ]
}

RENDERER_D_IMPLIES_TEMPLATES = [
    "When the {src} enters {pred} status, it triggers the {dst}.",
    "The {dst} is automatically activated whenever the {src} becomes {pred}.",
    "An alert from the {src} directly engages the {dst}.",
    "The {dst} operates in response to the activation of the {src}.",
    "If the {src} is active, downstream propagation engages the {dst}.",
]

RENDERER_D_NOT_IMPLIES_TEMPLATES = [
    "Activation of the {src} disables and suppresses the {dst}.",
    "The {src} prevents the {dst} from entering operational mode.",
    "Whenever the {src} is functioning, the {dst} is forced offline.",
]


def render_symbolic_with_renderer_d(
    rng: random.Random,
    symbolic_prob: GraphDeductionProblem,
    domain: Optional[str] = None,
    include_distractors: bool = True,
) -> SemanticDeductionProblem:
    """
    Renders a problem with quantitative observations and explicit textual rules.
    """
    if domain is None or domain not in RENDERER_D_LEXICONS:
        domain = rng.choice(list(RENDERER_D_LEXICONS.keys()))
        
    lexicon = list(RENDERER_D_LEXICONS[domain])
    rng.shuffle(lexicon)
    
    num_nodes = symbolic_prob.num_entities
    entity_texts = lexicon[:num_nodes]
    
    sentences = []
    sentence_provenances = []
    prop_list = QUANTITATIVE_PROPERTIES[domain]
    
    # 1. Evidence with quantitative observations + explicit textual rules
    for node_idx, st in symbolic_prob.evidence.items():
        node_name = entity_texts[node_idx]
        cfg = rng.choice(prop_list)
        prop_name = cfg["property"]
        unit = cfg["unit"]
        threshold = cfg["threshold"]
        pred = cfg["predicate"]
        
        if st == BELIEF_TRUE:
            meas_val = cfg["high_val"]
            obs_sent = f"Telemetry monitoring records {prop_name} on the {node_name} at {meas_val} {unit}."
            rule_sent = f"Under system policy, any {prop_name} measured above {threshold} {unit} indicates the {node_name} is active."
            sentences.append(obs_sent)
            sentences.append(rule_sent)
            sentence_provenances.append({"type": "OBSERVATION", "node": node_idx, "val": meas_val, "unit": unit})
            sentence_provenances.append({"type": "RULE", "node": node_idx, "threshold": threshold, "pred": pred})
        else:
            meas_val = cfg["norm_val"]
            obs_sent = f"Telemetry reports {prop_name} on the {node_name} at {meas_val} {unit}, which remains dormant and offline."
            sentences.append(obs_sent)
            sentence_provenances.append({"type": "OBSERVATION", "node": node_idx, "val": meas_val, "unit": unit})
            
    # 2. Relation edges
    for u, v, r in symbolic_prob.edges:
        src_name = entity_texts[u]
        dst_name = entity_texts[v]
        cfg = rng.choice(prop_list)
        pred = cfg["predicate"]
        if r == RELATION_IMPLIES:
            tmpl = rng.choice(RENDERER_D_IMPLIES_TEMPLATES)
        else:
            tmpl = rng.choice(RENDERER_D_NOT_IMPLIES_TEMPLATES)
        sent = tmpl.format(src=src_name, dst=dst_name, pred=pred)
        sentences.append(sent)
        sentence_provenances.append({"type": "RELATION", "src": u, "dst": v, "rel": r})
        
    # 3. Sub-threshold distractor statements
    if include_distractors and len(entity_texts) >= 2:
        num_dist = rng.randint(1, 3)
        for _ in range(num_dist):
            u_d = rng.choice(range(num_nodes))
            cfg = rng.choice(prop_list)
            dist_sent = f"Nominal baseline check on the {entity_texts[u_d]} shows ambient {cfg['property']} within safe operational margin ({cfg['norm_val']} {cfg['unit']})."
            sentences.append(dist_sent)
            sentence_provenances.append({"type": "DISTRACTOR", "node": u_d})
            
    combined = list(zip(sentences, sentence_provenances))
    rng.shuffle(combined)
    sentences, sentence_provenances = zip(*combined)
    
    full_text = " ".join(sentences)
    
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
            "renderer": "Renderer_D",
            "sentence_provenances": list(sentence_provenances),
        }
    )
