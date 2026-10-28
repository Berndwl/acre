"""ACRE Research Playground: 2D Geometrie + EmbeddingGemma + DecisionModel.

Extracts structured fields from visually rendered layouts with bounding boxes.
Compares:
  - Text-Only / DOM-Order
  - Text + 2D Geometrie
  - With / Without EmbeddingGraph (Relational Contextualization)
Demonstrates ACRE Decision Model policy arbitration (EXECUTE / CLARIFY / ESCALATE).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class VisualElement:
    id: str
    text: str
    tag: str
    x: float
    y: float
    width: float
    height: float
    is_label: bool = False
    semantic_role: Optional[str] = None

    @property
    def center(self) -> Tuple[float, float]:
        return (self.x + self.width / 2.0, self.y + self.height / 2.0)

    @property
    def bbox(self) -> Tuple[float, float, float, float]:
        return (self.x, self.y, self.width, self.height)


@dataclass
class ExtractionScenario:
    name: str
    description: str
    target_field: str
    anchor_label: VisualElement
    candidates: List[VisualElement]
    ground_truth_id: str
    # Graph edges: (elem_id, neighbor_id, relation_type)
    graph_edges: List[Tuple[str, str, str]] = field(default_factory=list)


# =============================================================================
# 1. 2D GEOMETRIE SCORER
# =============================================================================

class Spatial2DScorer:
    """Computes spatial layout affinity between an anchor label and candidates using 2D geometry."""

    def __init__(self, inline_bonus: float = 0.35, stacked_bonus: float = 0.20):
        self.inline_bonus = inline_bonus
        self.stacked_bonus = stacked_bonus

    def score(self, anchor: VisualElement, candidate: VisualElement) -> Tuple[float, Dict[str, Any]]:
        # 1. Edge-to-edge distance (gap)
        # Horizontal gap
        if candidate.x >= (anchor.x + anchor.width):
            dx_gap = candidate.x - (anchor.x + anchor.width)
            is_right = True
            is_left = False
        elif (candidate.x + candidate.width) <= anchor.x:
            dx_gap = anchor.x - (candidate.x + candidate.width)
            is_right = False
            is_left = True
        else:
            dx_gap = 0.0
            is_right = False
            is_left = False

        # Vertical gap
        if candidate.y >= (anchor.y + anchor.height):
            dy_gap = candidate.y - (anchor.y + anchor.height)
            is_below = True
            is_above = False
        elif (candidate.y + candidate.height) <= anchor.y:
            dy_gap = anchor.y - (candidate.y + candidate.height)
            is_below = False
            is_above = True
        else:
            dy_gap = 0.0
            is_below = False
            is_above = False

        edge_dist = math.hypot(dx_gap, dy_gap)

        # 2. Reading order alignment
        # Inline to the right on the same line:
        anchor_mid_y = anchor.y + anchor.height / 2.0
        cand_mid_y = candidate.y + candidate.height / 2.0
        vert_overlap = abs(cand_mid_y - anchor_mid_y) <= max(16.0, anchor.height * 0.75)
        is_inline_right = is_right and vert_overlap and dx_gap <= 150.0

        # Stacked directly below:
        horiz_align = abs(candidate.x - anchor.x) <= 40.0
        is_stacked_below = is_below and horiz_align and dy_gap <= 80.0

        # Base proximity score decaying smoothly with distance
        base_proximity = math.exp(-edge_dist / 60.0)

        # Alignment bonuses
        bonus = 0.0
        if is_inline_right:
            bonus += self.inline_bonus
        elif is_stacked_below:
            bonus += self.stacked_bonus

        # Reading flow penalties: items strictly above or strictly to the left of the anchor
        penalty = 0.0
        if is_above:
            penalty += 0.45
        if is_left:
            penalty += 0.40

        spatial_score = float(max(0.01, min(1.0, base_proximity * 0.65 + bonus - penalty)))

        details = {
            "dx_gap": round(dx_gap, 1),
            "dy_gap": round(dy_gap, 1),
            "edge_dist": round(edge_dist, 1),
            "is_inline_right": is_inline_right,
            "is_stacked_below": is_stacked_below,
            "spatial_score": round(spatial_score, 4),
        }
        return spatial_score, details


# =============================================================================
# 2. EMBEDDINGS (EmbeddingGemma 2 with Fallback)
# =============================================================================

class GemmaEmbeddingEngine:
    """Role-aware embeddings using Google EmbeddingGemma 2 (256d) with local caching."""

    def __init__(self, dimensions: int = 256, device: str = "auto"):
        self.dimensions = dimensions
        self.provider = None
        self._cache: Dict[str, List[float]] = {}
        try:
            from src.acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self.provider = EmbeddingGemma2Embeddings(
                dimensions=dimensions,
                device=device,
                local_files_only=True,
            )
            self.model_name = "google/embeddinggemma-2:256d"
        except Exception:
            self.model_name = "feature-hasher-256d"

    def embed(self, texts: Sequence[str], role: str = "DOCUMENT") -> List[List[float]]:
        missing = [t for t in texts if t not in self._cache]
        if missing:
            if self.provider is not None:
                try:
                    from src.acre.developer_platform.embeddings import embed_with_role
                    vecs = embed_with_role(self.provider, missing, role)
                except Exception:
                    vecs = [self._fallback_hash(t) for t in missing]
            else:
                vecs = [self._fallback_hash(t) for t in missing]

            for t, v in zip(missing, vecs):
                self._cache[t] = list(v)

        return [self._cache[t] for t in texts]

    def _fallback_hash(self, text: str) -> List[float]:
        import hashlib
        vec = [0.0] * self.dimensions
        tokens = text.lower().split()
        for token in tokens:
            h = int(hashlib.sha256(token.encode()).hexdigest(), 16)
            vec[h % self.dimensions] += 1.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    @staticmethod
    def cosine_similarity(v1: Sequence[float], v2: Sequence[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        return float(max(0.0, min(1.0, (dot + 1.0) / 2.0)))


# =============================================================================
# 3. EMBEDDING GRAPH (Relational Graph Contextualization)
# =============================================================================

class RelationalEmbeddingGraph:
    """Optional graph module that contextualizes node embeddings with neighbor vectors.
    
    Demonstrates H2 SGC (Signed Graph Convolution) and H4 Schema Graph ideas:
    h_node = (1 - alpha) * h_node + alpha * mean(neighbor_embeddings)
    """

    def __init__(self, alpha: float = 0.25):
        self.alpha = alpha

    def propagate(
        self,
        node_embeddings: Dict[str, np.ndarray],
        edges: List[Tuple[str, str, str]],
    ) -> Dict[str, np.ndarray]:
        if not edges:
            return node_embeddings

        # Build adjacency
        neighbors: Dict[str, List[str]] = collections.defaultdict(list)
        for u, v, _ in edges:
            neighbors[u].append(v)
            neighbors[v].append(u)

        contextualized = {}
        for nid, vec in node_embeddings.items():
            adj = neighbors.get(nid, [])
            if not adj:
                contextualized[nid] = vec
                continue

            nbr_vecs = [node_embeddings[nbr] for nbr in adj if nbr in node_embeddings]
            if not nbr_vecs:
                contextualized[nid] = vec
                continue

            mean_nbr = np.mean(nbr_vecs, axis=0)
            # 1-hop smoothing
            smoothed = (1.0 - self.alpha) * vec + self.alpha * mean_nbr
            norm = np.linalg.norm(smoothed) or 1.0
            contextualized[nid] = smoothed / norm

        return contextualized


# =============================================================================
# 4. ACRE DECISION MODEL (Arbitration & Policy Guard)
# =============================================================================

class ACREDecisionArbiter:
    """ACRE Decision Model arbitrating between EXECUTE, CLARIFY, and ESCALATE."""

    def __init__(self, execute_threshold: float = 0.70, ambiguity_margin: float = 0.08):
        self.execute_threshold = execute_threshold
        self.ambiguity_margin = ambiguity_margin

    def decide(
        self,
        scores: Dict[str, float],
        candidates: List[VisualElement],
        target_field: str,
    ) -> Dict[str, Any]:
        sorted_cands = sorted(candidates, key=lambda c: -scores.get(c.id, 0.0))
        top_cand = sorted_cands[0]
        top_score = scores.get(top_cand.id, 0.0)
        runner_up = sorted_cands[1] if len(sorted_cands) > 1 else None
        runner_score = scores.get(runner_up.id, 0.0) if runner_up else 0.0

        margin = top_score - runner_score

        # Softmax normalized probabilities
        exp_w = {c.id: math.exp(scores[c.id] * 5.0) for c in candidates}
        total_exp = sum(exp_w.values()) or 1.0
        probs = {c.id: round(exp_w[c.id] / total_exp, 4) for c in candidates}

        # Policy decision
        if top_score >= self.execute_threshold and margin >= self.ambiguity_margin:
            policy_action = "EXECUTE"
            explanation = f"Confidence ({top_score:.2f}) and margin ({margin:.2f}) exceed safety thresholds. Auto-extracting '{top_cand.text}'."
        elif margin < self.ambiguity_margin and top_score >= 0.40:
            policy_action = "CLARIFY"
            explanation = f"Ambiguity detected between '{top_cand.text}' and '{runner_up.text}' (margin {margin:.2f} < {self.ambiguity_margin}). Triggering H10 Clarification Question."
        else:
            policy_action = "ESCALATE"
            explanation = f"Top confidence ({top_score:.2f}) below threshold ({self.execute_threshold}). Escalating to human review store (H2)."

        return {
            "selected_id": top_cand.id,
            "selected_text": top_cand.text,
            "confidence": round(top_score, 4),
            "probabilities": probs,
            "decision_margin": round(margin, 4),
            "policy_action": policy_action,
            "explanation": explanation,
        }


# =============================================================================
# SCENARIOS SETUP
# =============================================================================

def build_sample_scenarios() -> List[ExtractionScenario]:
    # Scenario 1: E-commerce Strikethrough Price (CSS / Flexbox displacement)
    s1_anchor = VisualElement("lbl_price", "Speciale actieprijs:", "label", x=50, y=120, width=140, height=28, is_label=True)
    s1_c1 = VisualElement("cand_old", "€ 299,99 (adviesprijs)", "span", x=50, y=165, width=170, height=24) # Below
    s1_c2 = VisualElement("cand_sale", "€ 249,99", "strong", x=200, y=120, width=85, height=28)             # Inline right
    s1_c3 = VisualElement("cand_ship", "€ 4,95 verzendkosten", "span", x=50, y=280, width=160, height=22)   # Distant
    s1 = ExtractionScenario(
        name="1. E-Commerce Actieprijs vs Doorgehaalde Adviesprijs",
        description="In de HTML staat de doorgehaalde adviesprijs eerst, maar visueel staat de actieprijs direct rechts.",
        target_field="price",
        anchor_label=s1_anchor,
        candidates=[s1_c1, s1_c2, s1_c3],
        ground_truth_id="cand_sale",
        graph_edges=[
            ("lbl_price", "cand_sale", "label_for"),
            ("cand_old", "cand_sale", "superseded_by"),
        ]
    )

    # Scenario 2: Factuur Totaalbedrag vs Subtotaal vs BTW
    s2_anchor = VisualElement("lbl_total", "Te betalen totaalbedrag:", "label", x=300, y=400, width=180, height=26, is_label=True)
    s2_c1 = VisualElement("cand_subtotal", "EUR 1.250,00", "td", x=490, y=360, width=110, height=24)
    s2_c2 = VisualElement("cand_vat", "EUR 262,50", "td", x=490, y=385, width=110, height=24)
    s2_c3 = VisualElement("cand_total", "EUR 1.512,50", "td", x=490, y=412, width=110, height=28)
    s2 = ExtractionScenario(
        name="2. B2B Factuur Totaalbedrag",
        description="Tabel met regels Subtotaal, BTW en Totaal. Bounding box uitlijning isoleert het juiste totaal.",
        target_field="total_amount",
        anchor_label=s2_anchor,
        candidates=[s2_c1, s2_c2, s2_c3],
        ground_truth_id="cand_total",
        graph_edges=[
            ("lbl_total", "cand_total", "specifies"),
            ("cand_subtotal", "cand_total", "component_of"),
            ("cand_vat", "cand_total", "tax_on"),
        ]
    )

    # Scenario 3: B2B SKU vs Ordernummer
    s3_anchor = VisualElement("lbl_sku", "Artikelnummer / SKU:", "label", x=80, y=100, width=150, height=24, is_label=True)
    s3_c1 = VisualElement("cand_sku", "NW-FR-240-BLK", "span", x=240, y=100, width=120, height=24)
    s3_c2 = VisualElement("cand_order", "ORDER-2026-98114", "span", x=80, y=140, width=140, height=24)
    s3 = ExtractionScenario(
        name="3. Artikelnummer (SKU) vs Ordernummer",
        description="Semantische embeddings onderscheiden SKU formaten van ordercodes; 2D geometrie bevestigt positie.",
        target_field="sku",
        anchor_label=s3_anchor,
        candidates=[s3_c1, s3_c2],
        ground_truth_id="cand_sku",
        graph_edges=[
            ("lbl_sku", "cand_sku", "identifies"),
        ]
    )

    return [s1, s2, s3]


# =============================================================================
# PLAYGROUND RUNNER
# =============================================================================

def run_playground(
    use_geometry: bool = True,
    use_graph: bool = False,
    use_embeddings: bool = True,
    scenario_idx: Optional[int] = None,
) -> None:
    print("=" * 80)
    print("  ACRE RESEARCH PLAYGROUND: 2D GEOMETRIE + GEMMA EMBEDDINGS + DECISION MODEL")
    print("=" * 80)
    print(f"Configuratie: [Geometrie: {'AAN' if use_geometry else 'UIT'}] | "
          f"[Gemma Embeddings: {'AAN' if use_embeddings else 'UIT'}] | "
          f"[EmbeddingGraph: {'AAN' if use_graph else 'UIT'}]\n")

    scenarios = build_sample_scenarios()
    if scenario_idx is not None and 0 <= scenario_idx < len(scenarios):
        scenarios = [scenarios[scenario_idx]]

    spatial_scorer = Spatial2DScorer()
    embedding_engine = GemmaEmbeddingEngine(dimensions=256)
    graph_module = RelationalEmbeddingGraph(alpha=0.30)
    decision_arbiter = ACREDecisionArbiter(execute_threshold=0.60, ambiguity_margin=0.08)

    for sc in scenarios:
        print(f"\n>>> Scenario: {sc.name}")
        print(f"    Beschrijving: {sc.description}")
        print(f"    Doelveld: '{sc.target_field}' | Anchor Label: '{sc.anchor_label.text}' op bbox {sc.anchor_label.bbox}")
        print(f"    Kandidaten op pagina: {len(sc.candidates)}")

        # 1. Compute Embeddings
        all_texts = [sc.anchor_label.text] + [c.text for c in sc.candidates]
        vectors = embedding_engine.embed(all_texts)
        raw_vec_map = {sc.anchor_label.id: np.array(vectors[0], dtype=np.float32)}
        for c, v in zip(sc.candidates, vectors[1:]):
            raw_vec_map[c.id] = np.array(v, dtype=np.float32)

        # 2. Graph Contextualization (optional)
        if use_graph and sc.graph_edges:
            vec_map = graph_module.propagate(raw_vec_map, sc.graph_edges)
            graph_note = f" (SGC graph propagation over {len(sc.graph_edges)} relaties)"
        else:
            vec_map = raw_vec_map
            graph_note = " (zonder graph relaties)"

        # 3. Compute Composite Scores
        anchor_vec = vec_map[sc.anchor_label.id]
        combined_scores = {}
        score_breakdowns = {}

        for c in sc.candidates:
            # A. Embedding similarity
            if use_embeddings:
                c_vec = vec_map[c.id]
                emb_sim = embedding_engine.cosine_similarity(anchor_vec, c_vec)
            else:
                emb_sim = 0.50  # Neutral prior

            # B. Spatial 2D score
            if use_geometry:
                spatial_score, spat_details = spatial_scorer.score(sc.anchor_label, c)
            else:
                # Naive DOM order score: earlier in HTML = higher
                order_idx = sc.candidates.index(c)
                spatial_score = 1.0 / (order_idx + 1.0)
                spat_details = {"order_idx": order_idx}

            # C. Weighted fusion
            if use_geometry and use_embeddings:
                total_score = 0.40 * emb_sim + 0.60 * spatial_score
            elif use_geometry:
                total_score = spatial_score
            else:
                total_score = emb_sim

            combined_scores[c.id] = total_score
            score_breakdowns[c.id] = {
                "text": c.text,
                "bbox": c.bbox,
                "emb_sim": round(emb_sim, 4),
                "spatial_score": round(spatial_score, 4),
                "total_score": round(total_score, 4),
                "details": spat_details,
            }

        # Print candidates score table
        print("\n    Kandidaten en Berekende Scores:")
        print(f"    {'Kandidaat ID':<16} | {'Tekst':<24} | {'BBox (x,y,w,h)':<18} | {'Sim(Emb)':<8} | {'Spat(2D)':<8} | {'Totaal':<6}")
        print("    " + "-" * 90)
        for c in sc.candidates:
            bd = score_breakdowns[c.id]
            bb_str = f"({c.x},{c.y},{c.width},{c.height})"
            print(f"    {c.id:<16} | {c.text:<24} | {bb_str:<18} | {bd['emb_sim']:<8.4f} | {bd['spatial_score']:<8.4f} | {bd['total_score']:<6.4f}")

        # 4. ACRE Decision Model
        decision = decision_arbiter.decide(combined_scores, sc.candidates, sc.target_field)
        is_correct = (decision["selected_id"] == sc.ground_truth_id)

        print("\n    --- ACRE Decision Model Uitkomst ---")
        print(f"    Geselecteerd:     '{decision['selected_text']}' (ID: {decision['selected_id']})")
        print(f"    Beleidsbesluit:   [{decision['policy_action']}]  (Correct volgens Ground Truth: {is_correct})")
        print(f"    Beslismarge:      {decision['decision_margin']:.4f}  (Marge naar nr 2)")
        print(f"    Toelichting:      {decision['explanation']}")
        print(f"    Graph Modus:     {graph_note}")
        print("    " + "." * 76)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-geometry", action="store_true", help="Schakel 2D geometrie uit (gebruik HTML volgorde)")
    parser.add_argument("--use-graph", action="store_true", help="Schakel EmbeddingGraph relationele context in")
    parser.add_argument("--no-embeddings", action="store_true", help="Schakel Gemma embeddings uit")
    parser.add_argument("--scenario", type=int, default=None, help="Draai specifiek scenario (0, 1 of 2)")
    args = parser.parse_args()

    run_playground(
        use_geometry=not args.no_geometry,
        use_graph=args.use_graph,
        use_embeddings=not args.no_embeddings,
        scenario_idx=args.scenario,
    )


if __name__ == "__main__":
    main()
