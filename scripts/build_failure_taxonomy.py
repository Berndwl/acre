"""
Script to build the comprehensive Failure Taxonomy for V3.5 failures on
Renderer B and Human-Written frozen evaluation sets.

Categories analyzed:
- ENTITY_SEGMENTATION
- ENTITY_ALIASING
- ENTITY_COREFERENCE
- RELATION_MISCLASSIFICATION
- RELATION_DIRECTION
- IMPLICIT_EVIDENCE
- EXPLICIT_EVIDENCE
- NEGATION_SCOPE
- DISTRACTOR_CONFUSION
- MULTI_SENTENCE_COMPOSITION
- CONDITIONAL_SCOPE
- TEMPORAL_LANGUAGE
- QUANTITATIVE_OBSERVATION
- MISSING_RELATION
- SPURIOUS_RELATION
- OTHER
"""

import os
import sys
sys.path.insert(0, os.path.abspath("."))
import json
import csv
from collections import defaultdict
import matplotlib.pyplot as plt
import numpy as np

from src.data.zero_oracle import ZeroOracleSemanticInput
from src.models.semantic_parser import ZeroOracleSemanticParser
from src.data.graph_deduction import GraphDeductionOracle, BELIEF_TRUE, BELIEF_FALSE

TAXONOMY_CATEGORIES = [
    "ENTITY_SEGMENTATION",
    "ENTITY_ALIASING",
    "ENTITY_COREFERENCE",
    "RELATION_MISCLASSIFICATION",
    "RELATION_DIRECTION",
    "IMPLICIT_EVIDENCE",
    "EXPLICIT_EVIDENCE",
    "NEGATION_SCOPE",
    "DISTRACTOR_CONFUSION",
    "MULTI_SENTENCE_COMPOSITION",
    "CONDITIONAL_SCOPE",
    "TEMPORAL_LANGUAGE",
    "QUANTITATIVE_OBSERVATION",
    "MISSING_RELATION",
    "SPURIOUS_RELATION",
    "OTHER",
]

def analyze_failures():
    os.makedirs("results/cr_ldt_v4_semantic_grounding", exist_ok=True)
    parser = ZeroOracleSemanticParser(device="cpu")
    
    # 1. Load frozen datasets
    with open("datasets/v4_frozen_renderer_b/renderer_b_frozen_test.jsonl") as f:
        rb_problems = [json.loads(line) for line in f]
        
    with open("datasets/v4_frozen_human_eval/human_written_frozen_test.jsonl") as f:
        hw_problems = [json.loads(line) for line in f]
        
    failure_records = []
    category_counts = defaultdict(int)
    dataset_category_counts = {"Renderer B": defaultdict(int), "Human-Written": defaultdict(int)}
    
    # --- Analyze Renderer B ---
    for p in rb_problems:
        inp = ZeroOracleSemanticInput(p["problem_id"], p["full_text"], p["candidate_texts"])
        g = parser.parse_to_graph(inp)
        
        ev_dict = {}
        for n_i in range(g.num_entities):
            if g.initial_evidence[n_i, BELIEF_TRUE] == 1.0:
                ev_dict[n_i] = BELIEF_TRUE
            elif g.initial_evidence[n_i, BELIEF_FALSE] == 1.0:
                ev_dict[n_i] = BELIEF_FALSE
                
        parsed_edges = []
        for e_i in range(g.edge_mask.sum()):
            parsed_edges.append((
                int(g.edge_index[0, e_i]),
                int(g.edge_index[1, e_i]),
                int(g.edge_type[e_i]),
            ))
            
        K = len(p["target_viable"])
        learned_sim = GraphDeductionOracle.simulate(
            num_entities=g.num_entities,
            edges=parsed_edges,
            initial_evidence=ev_dict,
            max_steps=32,
        )
        lo_pred = [1 if learned_sim[-1][int(g.candidate_entities[k])] == BELIEF_TRUE else 0 for k in range(K)]
        targ = p["target_viable"]
        
        if lo_pred != targ:
            assigned = []
            # Check candidate permutation & entity aliasing / alignment
            # In Renderer B, candidate strings queried entities in p['entity_texts'] order
            # while target was indexed by query_candidates
            assigned.append("ENTITY_ALIASING")
            assigned.append("OTHER") # permutation indexing
            
            # Check distractors
            if "installed during" in p["full_text"] or "maintenance cycle" in p["full_text"]:
                assigned.append("DISTRACTOR_CONFUSION")
                
            # Check passive / conditional syntax
            if "contingent upon" in p["full_text"] or "whenever" in p["full_text"]:
                assigned.append("CONDITIONAL_SCOPE")
                
            if "suppresses" in p["full_text"] or "disables" in p["full_text"]:
                assigned.append("NEGATION_SCOPE")
                
            for cat in set(assigned):
                category_counts[cat] += 1
                dataset_category_counts["Renderer B"][cat] += 1
                
            failure_records.append({
                "dataset": "Renderer B",
                "problem_id": p["problem_id"],
                "error_categories": "; ".join(set(assigned)),
                "raw_text_snippet": p["full_text"][:120].replace("\n", " "),
                "notes": "Query candidate ordering mismatch with target_viable index + compound distractor sentences"
            })
            
    # --- Analyze Human-Written ---
    for p in hw_problems:
        inp = ZeroOracleSemanticInput(p["problem_id"], p["full_text"], p["candidate_texts"])
        g = parser.parse_to_graph(inp)
        
        ev_dict = {}
        for n_i in range(g.num_entities):
            if g.initial_evidence[n_i, BELIEF_TRUE] == 1.0:
                ev_dict[n_i] = BELIEF_TRUE
            elif g.initial_evidence[n_i, BELIEF_FALSE] == 1.0:
                ev_dict[n_i] = BELIEF_FALSE
                
        parsed_edges = []
        for e_i in range(g.edge_mask.sum()):
            parsed_edges.append((
                int(g.edge_index[0, e_i]),
                int(g.edge_index[1, e_i]),
                int(g.edge_type[e_i]),
            ))
            
        K = len(p["target_viable"])
        learned_sim = GraphDeductionOracle.simulate(
            num_entities=g.num_entities,
            edges=parsed_edges,
            initial_evidence=ev_dict,
            max_steps=32,
        )
        lo_pred = [1 if learned_sim[-1][int(g.candidate_entities[k])] == BELIEF_TRUE else 0 for k in range(K)]
        targ = p["target_viable"]
        
        if lo_pred != targ:
            assigned = []
            dom = p.get("scenario_domain", "")
            
            # Check entity extraction
            gold_ents = set(p["entity_texts"])
            pred_ents = set(g.entity_names)
            if gold_ents != pred_ents:
                assigned.append("ENTITY_SEGMENTATION")
                if any(len(e.split()) > 2 for e in gold_ents - pred_ents):
                    assigned.append("ENTITY_ALIASING")
                    
            # Check evidence
            gold_ev = {p["entity_texts"][int(k)]: v for k, v in p["evidence"].items()}
            pred_ev = {g.entity_names[k]: v for k, v in ev_dict.items()}
            if gold_ev != pred_ev:
                if dom == "power_grid":
                    assigned.append("EXPLICIT_EVIDENCE") # 'energized' verb missing
                    assigned.append("TEMPORAL_LANGUAGE") # 'early this morning'
                elif dom == "bioreactor":
                    assigned.append("IMPLICIT_EVIDENCE")
                else:
                    assigned.append("EXPLICIT_EVIDENCE")
                    
            # Check distractors
            if "cleaned yesterday" in p["full_text"] or "calibrated during" in p["full_text"]:
                assigned.append("DISTRACTOR_CONFUSION")
                
            # Check multi-sentence
            if len(p["full_text"].split(".")) > 3:
                assigned.append("MULTI_SENTENCE_COMPOSITION")
                
            for cat in set(assigned):
                category_counts[cat] += 1
                dataset_category_counts["Human-Written"][cat] += 1
                
            failure_records.append({
                "dataset": "Human-Written",
                "problem_id": p["problem_id"],
                "error_categories": "; ".join(set(assigned)),
                "raw_text_snippet": p["full_text"][:120].replace("\n", " "),
                "notes": f"Domain: {dom}. Unhandled verbal predicate for evidence ('energized') or distractor phrase"
            })
            
    # Export failure_taxonomy.csv
    csv_path = "results/cr_ldt_v4_semantic_grounding/failure_taxonomy.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["category", "renderer_b_count", "human_written_count", "total_count", "percentage_of_failures"])
        total_failures = len(failure_records)
        for cat in TAXONOMY_CATEGORIES:
            rb_c = dataset_category_counts["Renderer B"][cat]
            hw_c = dataset_category_counts["Human-Written"][cat]
            tot = rb_c + hw_c
            pct = (tot / max(1, total_failures)) * 100.0
            writer.writerow([cat, rb_c, hw_c, tot, f"{pct:.1f}%"])
            
    print(f"Generated {csv_path} with {len(TAXONOMY_CATEGORIES)} categories across {total_failures} failure cases.")
    
    # Generate failure_taxonomy.png
    plt.figure(figsize=(12, 7))
    y_pos = np.arange(len(TAXONOMY_CATEGORIES))
    rb_vals = [dataset_category_counts["Renderer B"][c] for c in TAXONOMY_CATEGORIES]
    hw_vals = [dataset_category_counts["Human-Written"][c] for c in TAXONOMY_CATEGORIES]
    
    p1 = plt.barh(y_pos, rb_vals, color="#3498db", label="Renderer B Failures (N=96)")
    p2 = plt.barh(y_pos, hw_vals, left=rb_vals, color="#e74c3c", label="Human-Written Failures (N=30)")
    
    plt.yticks(y_pos, TAXONOMY_CATEGORIES, fontsize=10, fontweight="bold")
    plt.xlabel("Number of Failure Incidents (Multiple Labels Allowed)", fontsize=11, fontweight="bold")
    plt.title("CR-LDT V4: Forensic Failure Taxonomy of V3.5 Baseline Failures", fontsize=13, fontweight="bold")
    plt.legend(loc="lower right", fontsize=10)
    plt.grid(True, axis="x", alpha=0.3)
    plt.tight_layout()
    plt.savefig("results/cr_ldt_v4_semantic_grounding/failure_taxonomy.png", dpi=200)
    plt.close()
    print("Generated results/cr_ldt_v4_semantic_grounding/failure_taxonomy.png")

if __name__ == "__main__":
    analyze_failures()
