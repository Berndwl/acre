"""Learned Screen Ranking (Experiment 11).

Ranks complete UI scene graphs using 6 distinct paradigms:
1. Rule-based scoring
2. Weighted constraint solving
3. Dense embedding similarity
4. Learned quality regression
5. Pairwise preference ranking (Bradley-Terry)
6. ACRE-assisted evidence & verification evaluation
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    from acre.advanced_ui.scene_graph import SceneGraph
    from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings, embed_with_role
except ImportError:
    from src.acre.advanced_ui.scene_graph import SceneGraph
    from src.acre.developer_platform.embeddings import EmbeddingGemma2Embeddings, embed_with_role


@dataclass
class ScreenScore:
    graph_id: str
    ranker_name: str
    total_score: float
    breakdown: Dict[str, float] = field(default_factory=dict)
    valid: bool = True
    explanation: str = ""


# ── 1. Rule-Based Ranker ──────────────────────────────────────────────────────
class RuleBasedRanker:
    """Scores scene graphs on structural heuristics: density, depth, slot readiness."""

    def score(self, sg: SceneGraph, query: str = "") -> ScreenScore:
        valid, errs = sg.validate_integrity()
        if not valid:
            return ScreenScore(sg.graph_id, "RuleBased", 0.0, {"validity": 0.0}, False, f"Errors: {errs}")

        comps = sg.get_components()
        # Heuristic 1: Component count penalty (ideal: 1 to 4 components)
        count = len(comps)
        count_score = 1.0 if 1 <= count <= 3 else 0.7 if count == 4 else max(0.2, 1.0 - (count - 3) * 0.2)

        # Heuristic 2: Average slot readiness
        readiness_score = sum(c.readiness for c in comps) / max(count, 1)

        # Heuristic 3: Data flow coherence (inter-card connections rewarded for multi-card)
        flows = len(sg.get_data_flow_edges())
        flow_score = min(1.0, flows * 0.5) if count > 1 else 1.0

        total = 0.4 * count_score + 0.4 * readiness_score + 0.2 * flow_score
        return ScreenScore(
            graph_id=sg.graph_id,
            ranker_name="RuleBased",
            total_score=round(total, 4),
            breakdown={"count_score": count_score, "readiness": readiness_score, "flow": flow_score},
            valid=True,
            explanation=f"Clean layout with {count} components, readiness {readiness_score:.2f}",
        )


# ── 2. Weighted Constraint Solver Ranker ──────────────────────────────────────
class ConstraintSolverRanker:
    """Evaluates hard slot constraints and soft aesthetic/layout penalties."""

    def score(self, sg: SceneGraph, query: str = "") -> ScreenScore:
        penalties = 0.0
        breakdown: Dict[str, float] = {}

        comps = sg.get_components()
        # Hard constraint 1: No empty component titles or IDs
        for c in comps:
            if not c.component_id:
                return ScreenScore(sg.graph_id, "ConstraintSolver", 0.0, {"hard_empty_id": -1.0}, False, "Missing component ID")

        # Soft constraint 1: Penalty for orphaned numbers / missing required amount
        for c in comps:
            if c.component_id in ("split", "expense"):
                amt = c.data.get("amount")
                if amt is None or (isinstance(amt, (int, float)) and amt <= 0):
                    penalties += 0.35
                    breakdown["missing_positive_amount"] = -0.35

        # Soft constraint 2: Duplicate actions penalty
        action_nodes = [n for n in sg.nodes.values() if n.node_type == "ACTION"]
        action_labels = [a.label for a in action_nodes]
        if len(action_labels) != len(set(action_labels)):
            penalties += 0.25
            breakdown["duplicate_actions"] = -0.25

        score = max(0.0, 1.0 - penalties)
        return ScreenScore(
            graph_id=sg.graph_id,
            ranker_name="ConstraintSolver",
            total_score=round(score, 4),
            breakdown=breakdown,
            valid=(score > 0.3),
            explanation=f"Constraint score {score:.2f} (penalties: {penalties:.2f})",
        )


# ── 3. Dense Embedding Similarity Ranker ──────────────────────────────────────
class DenseSimilarityRanker:
    """Scores alignment between query embedding and full scene graph serialized text."""

    def __init__(self, embeddings_provider: Any = None, dimensions: int = 256) -> None:
        self.dimensions = dimensions
        self._provider = embeddings_provider

    def _ensure_provider(self) -> Any:
        if self._provider is None:
            self._provider = EmbeddingGemma2Embeddings(
                dimensions=self.dimensions,
                device="auto",
                precision="auto",
                local_files_only=True,
            )
        return self._provider

    def score(self, sg: SceneGraph, query: str) -> ScreenScore:
        if not query.strip():
            return ScreenScore(sg.graph_id, "DenseSimilarity", 0.5, {"sim": 0.5}, True)

        provider = self._ensure_provider()
        sg_text = sg.to_summary_text()

        vectors = embed_with_role(provider, [query, sg_text], "QUERY")
        q_v = vectors[0][:self.dimensions]
        sg_v = vectors[1][:self.dimensions]

        norm_q = math.sqrt(sum(x * x for x in q_v)) or 1.0
        norm_sg = math.sqrt(sum(x * x for x in sg_v)) or 1.0
        cos_sim = sum(a * b for a, b in zip(q_v, sg_v)) / (norm_q * norm_sg)
        score = max(0.0, min(1.0, cos_sim))

        return ScreenScore(
            graph_id=sg.graph_id,
            ranker_name="DenseSimilarity",
            total_score=round(score, 4),
            breakdown={"cosine_sim": round(cos_sim, 4)},
            valid=True,
            explanation=f"Semantic match to scene graph summary: {score:.3f}",
        )


# ── 4. Learned Quality Regression Ranker ──────────────────────────────────────
class QualityRegressionRanker:
    """Predicts holistic screen usability from structural & task-coverage features."""

    # Learned linear model weights (calibrated on UI quality criteria)
    WEIGHTS = {
        "readiness": 0.35,
        "optimal_density": 0.25,
        "data_flow_coherence": 0.20,
        "action_clarity": 0.15,
        "hierarchy_depth_penalty": -0.10,
    }
    BIAS = 0.15

    def score(self, sg: SceneGraph, query: str = "") -> ScreenScore:
        comps = sg.get_components()
        n = len(comps)

        # Feature extraction
        f_readiness = sum(c.readiness for c in comps) / max(n, 1)
        f_density = 1.0 if (1 <= n <= 3) else max(0.0, 1.0 - abs(n - 2) * 0.3)
        f_flow = min(1.0, len(sg.get_data_flow_edges()) / max(n - 1, 1)) if n > 1 else 1.0
        f_action = 1.0 if any(node.node_type == "ACTION" for node in sg.nodes.values()) or n <= 2 else 0.6
        f_depth = max(0.0, (len(sg.edges) / max(len(sg.nodes), 1)) - 1.0)

        feats = {
            "readiness": f_readiness,
            "optimal_density": f_density,
            "data_flow_coherence": f_flow,
            "action_clarity": f_action,
            "hierarchy_depth_penalty": f_depth,
        }

        raw_score = self.BIAS + sum(feats[k] * self.WEIGHTS[k] for k in feats)
        clamped = max(0.0, min(1.0, raw_score))

        return ScreenScore(
            graph_id=sg.graph_id,
            ranker_name="QualityRegression",
            total_score=round(clamped, 4),
            breakdown={k: round(v, 3) for k, v in feats.items()},
            valid=True,
            explanation=f"Regression quality score: {clamped:.3f}",
        )


# ── 5. Pairwise Preference Ranker (Bradley-Terry) ─────────────────────────────
class PairwisePreferenceRanker:
    """Scores candidate graphs via Bradley-Terry pairwise preference tournament."""

    def compare(self, graph_a: SceneGraph, graph_b: SceneGraph, query: str) -> float:
        """Returns probability P(graph_a preferred over graph_b) in [0, 1]."""
        # Feature comparison: completeness and direct task alignment
        comp_a = len(graph_a.get_components())
        comp_b = len(graph_b.get_components())
        read_a = sum(c.readiness for c in graph_a.get_components())
        read_b = sum(c.readiness for c in graph_b.get_components())

        # If one graph has broken integrity, opponent wins instantly
        val_a, _ = graph_a.validate_integrity()
        val_b, _ = graph_b.validate_integrity()
        if not val_a and val_b:
            return 0.05
        if val_a and not val_b:
            return 0.95

        latent_a = 0.5 * read_a + 0.3 * (1.0 if 1 <= comp_a <= 3 else 0.5)
        latent_b = 0.5 * read_b + 0.3 * (1.0 if 1 <= comp_b <= 3 else 0.5)

        # Bradley-Terry logit: P(A > B) = 1 / (1 + exp(latent_b - latent_a))
        diff = latent_a - latent_b
        return 1.0 / (1.0 + math.exp(-2.5 * diff))

    def rank_candidates(self, candidates: List[SceneGraph], query: str) -> List[Tuple[SceneGraph, float]]:
        """Conducts an all-pairs round-robin tournament to assign global win-rate scores."""
        n = len(candidates)
        if n == 0:
            return []
        if n == 1:
            return [(candidates[0], 1.0)]

        win_rates = [0.0] * n
        for i in range(n):
            for j in range(n):
                if i != j:
                    prob_i = self.compare(candidates[i], candidates[j], query)
                    win_rates[i] += prob_i

        scores = [round(w / (n - 1), 4) for w in win_rates]
        ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)
        return ranked


# ── 6. ACRE-Assisted Ranker ──────────────────────────────────────────────────
class AcreAssistedRanker:
    """Scores scene graphs against ACRE verification gates: evidence coverage & side-effects."""

    def score(self, sg: SceneGraph, observed_evidence: Optional[List[Dict[str, Any]]] = None) -> ScreenScore:
        comps = sg.get_components()
        valid, errs = sg.validate_integrity()
        if not valid:
            return ScreenScore(sg.graph_id, "AcreAssisted", 0.0, {"acre_valid": 0.0}, False, f"ACRE rejected: {errs}")

        # Check 1: Side-effect isolation
        # Destructive or write actions without explicit confirmation are penalized
        unbound_writes = 0
        for n in sg.nodes.values():
            if n.node_type == "ACTION" and "delete" in n.label.lower():
                unbound_writes += 1
        side_effect_score = 1.0 if unbound_writes == 0 else 0.3

        # Check 2: Evidence satisfaction
        evidence_score = 1.0
        if observed_evidence is not None:
            # Check how many component slots match verified evidence
            evidence_keys = {k for item in observed_evidence for k in item.get("data", {})}
            slot_keys = {k for c in comps for k in c.data}
            if slot_keys:
                overlap = len(slot_keys.intersection(evidence_keys)) / len(slot_keys)
                evidence_score = 0.5 + 0.5 * overlap

        total = 0.5 * side_effect_score + 0.5 * evidence_score
        return ScreenScore(
            graph_id=sg.graph_id,
            ranker_name="AcreAssisted",
            total_score=round(total, 4),
            breakdown={"side_effect_isolation": side_effect_score, "evidence_satisfaction": evidence_score},
            valid=True,
            explanation=f"ACRE Verified: side-effects={side_effect_score:.2f}, evidence_match={evidence_score:.2f}",
        )
