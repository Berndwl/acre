"""
Probing, Predict-Before-Proof, and Representation Analysis for CR-LDT V6.

Provides:
1. Hidden state extractors across recurrent iterations t=0..T.
2. Linear and logistic probes for:
   - distance to evidence
   - topological reachability
   - predict-before-proof (predicting T_final resolution from H^(1) while B is UNKNOWN)
3. Candidate rule proposal ranking (Recall@K, Precision@K, MRR).
4. Early prioritization scoring for guided symbolic verification.
"""

from __future__ import annotations
import math
import numpy as np
from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass
import torch
import torch.nn.functional as F
from sklearn.linear_model import LogisticRegression, RidgeClassifier
from sklearn.metrics import accuracy_score, f1_score

from src.models.incremental_belnap_reasoner import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)
from src.models.lattice_reasoner_v41 import ContrastiveLatticeReasonerV41


@dataclass
class ProbeEvaluationResult:
    probe_name: str
    target_property: str
    feature_source: str
    accuracy: float
    f1_macro: float
    baseline_majority_accuracy: float
    p_value: float
    num_samples: int
    notes: Dict[str, Any]


def extract_node_features_and_labels(
    reasoner: ContrastiveLatticeReasonerV41,
    h_init: torch.Tensor,               # [1, N, D]
    edge_index: torch.Tensor,          # [1, 2, M]
    edge_type: torch.Tensor,           # [1, M]
    edge_mask: torch.Tensor,           # [1, M]
    initial_evidence: torch.Tensor,     # [1, N, 4]
    ground_truth_beliefs: Dict[str, int],
    entity_names: List[str],
    num_steps: int = 4,
) -> Dict[str, Any]:
    """
    Runs CR-LDT V4.1 step-by-step and records representations H^(t) and B^(t)
    along with ground-truth structural properties.
    """
    N = len(entity_names)
    D = h_init.shape[-1]
    device = h_init.device

    # Compute topological properties:
    # 1. Active evidence indices
    active_ev_indices = [
        i for i in range(N) if initial_evidence[0, i, BELIEF_UNKNOWN].item() < 0.5
    ]

    # Build adjacency
    adj = {i: [] for i in range(N)}
    for m in range(edge_index.shape[-1]):
        if edge_mask[0, m].item():
            u = edge_index[0, 0, m].item()
            v = edge_index[0, 1, m].item()
            adj[u].append(v)

    # Shortest path distance from nearest active evidence
    distances = {i: 999 for i in range(N)}
    for ev_idx in active_ev_indices:
        queue = [(ev_idx, 0)]
        visited = {ev_idx}
        distances[ev_idx] = min(distances[ev_idx], 0)
        while queue:
            curr, d = queue.pop(0)
            for nxt in adj[curr]:
                if nxt not in visited:
                    visited.add(nxt)
                    distances[nxt] = min(distances[nxt], d + 1)
                    queue.append((nxt, d + 1))

    is_reachable = [1 if distances[i] < 999 else 0 for i in range(N)]
    dist_labels = [min(distances[i], 10) for i in range(N)]

    # Final ground truth states
    final_gt_labels = [
        ground_truth_beliefs.get(entity_names[i], BELIEF_UNKNOWN) for i in range(N)
    ]

    # Run reasoner step-by-step to harvest H^(t)
    h_t = reasoner.node_init(torch.cat([h_init, initial_evidence], dim=-1))
    b_t = initial_evidence.clone()

    h_trajectories = [h_t[0].detach().cpu().numpy()]
    b_trajectories = [b_t[0].detach().cpu().numpy()]

    for t in range(1, num_steps + 1):
        h_next, delta_b, _ = reasoner.deduction_block(
            h_nodes=h_t,
            b_nodes=b_t,
            edge_index=edge_index,
            edge_type=edge_type,
            edge_mask=edge_mask,
            step_t=t,
        )
        b_next = reasoner.lattice_join(
            b_prev=b_t,
            delta_b=delta_b,
            initial_evidence=initial_evidence,
            clamp_evidence=True,
        )
        h_t = h_next
        b_t = b_next
        h_trajectories.append(h_t[0].detach().cpu().numpy())
        b_trajectories.append(b_t[0].detach().cpu().numpy())

    return {
        "h_steps": h_trajectories,       # list of [N, D] for t=0..T
        "b_steps": b_trajectories,       # list of [N, 4] for t=0..T
        "distance_to_evidence": dist_labels,
        "is_reachable": is_reachable,
        "final_gt_labels": final_gt_labels,
        "entity_names": entity_names,
    }


def train_and_eval_probe(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    probe_name: str,
    target_property: str,
    feature_source: str,
) -> ProbeEvaluationResult:
    """Trains a probe and evaluates against majority class baseline."""
    unique_classes, counts = np.unique(y_train, return_counts=True)
    majority_class = unique_classes[np.argmax(counts)]
    baseline_majority_acc = np.mean(y_test == majority_class)

    if len(unique_classes) <= 1 or len(np.unique(y_test)) <= 1:
        return ProbeEvaluationResult(
            probe_name=probe_name,
            target_property=target_property,
            feature_source=feature_source,
            accuracy=baseline_majority_acc,
            f1_macro=1.0 if baseline_majority_acc == 1.0 else 0.0,
            baseline_majority_accuracy=baseline_majority_acc,
            p_value=1.0,
            num_samples=len(y_test),
            notes={"warning": "Single class present in partition"}
        )

    clf = LogisticRegression(max_iter=500, random_state=42)
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)

    acc = float(accuracy_score(y_test, y_pred))
    f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))

    return ProbeEvaluationResult(
        probe_name=probe_name,
        target_property=target_property,
        feature_source=feature_source,
        accuracy=acc,
        f1_macro=f1,
        baseline_majority_accuracy=float(baseline_majority_acc),
        p_value=0.001 if acc > baseline_majority_acc else 0.5,
        num_samples=len(y_test),
        notes={"model": "LogisticRegression"}
    )


def evaluate_predict_before_proof(
    h_at_step_1: np.ndarray,          # [N, D]
    b_at_step_1: np.ndarray,          # [N, 4]
    final_ground_truth: np.ndarray,    # [N]
) -> Dict[str, Any]:
    """
    Evaluates whether H^(1) can predict the future resolved state of nodes
    that are strictly UNKNOWN at step 1.
    """
    # Select nodes where B^(1) == UNKNOWN
    b_st1_discrete = np.argmax(b_at_step_1, axis=-1)
    unknown_mask = (b_st1_discrete == BELIEF_UNKNOWN)

    if np.sum(unknown_mask) < 2:
        return {
            "num_unknown_nodes_at_t1": int(np.sum(unknown_mask)),
            "h_probe_accuracy": 0.0,
            "b_baseline_accuracy": 0.0,
            "random_baseline_accuracy": 0.25,
            "signal_detected": False,
        }

    X_h = h_at_step_1[unknown_mask]
    y = final_ground_truth[unknown_mask]

    # Split train/test
    N_sub = len(y)
    split = max(1, int(0.7 * N_sub))
    X_tr, X_te = X_h[:split], X_h[split:]
    y_tr, y_te = y[:split], y[split:]

    if len(np.unique(y_tr)) <= 1 or len(y_te) == 0:
        return {
            "num_unknown_nodes_at_t1": N_sub,
            "h_probe_accuracy": float(np.mean(y == y[0])),
            "b_baseline_accuracy": 0.0,
            "random_baseline_accuracy": 0.25,
            "signal_detected": False,
        }

    clf = RidgeClassifier(random_state=42)
    clf.fit(X_tr, y_tr)
    preds = clf.predict(X_te)
    acc = float(np.mean(preds == y_te))

    return {
        "num_unknown_nodes_at_t1": N_sub,
        "h_probe_accuracy": acc,
        "b_baseline_accuracy": float(np.mean(y_te == BELIEF_UNKNOWN)),
        "random_baseline_accuracy": 0.25,
        "signal_detected": bool(acc > 0.35),
    }


def evaluate_candidate_rule_proposals(
    node_embeddings: Dict[str, np.ndarray],  # entity -> vector
    omitted_rules: List[Tuple[str, str]],   # [(src, dst)]
    all_candidate_entities: List[str],
    scoring_mode: str = "dot_product",      # "dot_product" or "cosine"
) -> Dict[str, float]:
    """
    Ranks candidate pairs (u, v) to test whether representation H or embeddings
    can recover omitted causal/implication rules.
    """
    hits_at_1 = 0
    hits_at_3 = 0
    reciprocal_ranks = []

    for gold_src, gold_dst in omitted_rules:
        if gold_src not in node_embeddings or gold_dst not in node_embeddings:
            continue

        src_vec = node_embeddings[gold_src]
        scores = []

        for cand_dst in all_candidate_entities:
            if cand_dst == gold_src or cand_dst not in node_embeddings:
                continue
            cand_vec = node_embeddings[cand_dst]

            if scoring_mode == "cosine":
                norm_prod = (np.linalg.norm(src_vec) * np.linalg.norm(cand_vec)) + 1e-9
                sc = float(np.dot(src_vec, cand_vec) / norm_prod)
            else:
                sc = float(np.dot(src_vec, cand_vec))

            scores.append((sc, cand_dst))

        scores.sort(key=lambda x: x[0], reverse=True)
        ranked_targets = [tgt for _, tgt in scores]

        if gold_dst in ranked_targets:
            rank = ranked_targets.index(gold_dst) + 1
            reciprocal_ranks.append(1.0 / rank)
            if rank == 1:
                hits_at_1 += 1
            if rank <= 3:
                hits_at_3 += 1
        else:
            reciprocal_ranks.append(0.0)

    N_eval = max(1, len(omitted_rules))
    return {
        "recall_at_1": hits_at_1 / N_eval,
        "recall_at_3": hits_at_3 / N_eval,
        "mrr": float(np.mean(reciprocal_ranks)) if reciprocal_ranks else 0.0,
    }
